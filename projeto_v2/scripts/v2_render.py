#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v2_render.py — pipeline 3D em CPU (numpy): G-buffer rasterizado + sombreamento
PBR (GGX + IBL) + reflexo screen-space + volumetria integrada por raio + pós.

CPU-ONLY explícito: nenhum backend GPU (CUDA/HIP/OPTIX/METAL/GL) é usado; não há
sequer contexto GL no ambiente (libGL/libEGL ausentes). Tudo numpy float32.
"""
import os, sys, math, time, json, subprocess, argparse
os.environ["CUDA_VISIBLE_DEVICES"] = ""; os.environ["HIP_VISIBLE_DEVICES"] = ""
os.environ["GPU_DEVICE_ORDINAL"] = ""
import numpy as np
import os as _os
from PIL import Image as _I
from PIL import Image, ImageDraw, ImageFont, ImageFilter

import v2_geom as g
import v2_scene as S

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SHOTS = [(0.00, 2.00, "P1"), (2.00, 4.00, "P2"), (4.00, 6.20, "P3"),
         (6.20, 8.20, "P4"), (8.20, 10.00, "P5")]

# ------------------------------------------------------------------ util
def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

def sstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)

def ease(t, a, b):
    u = min(1.0, max(0.0, (t - a) / (b - a + 1e-9)))
    return u * u * (3 - 2 * u)

def lerp(a, b, u):
    return np.asarray(a, float) * (1 - u) + np.asarray(b, float) * u

def hash2(x, y):
    n = np.sin(x * 127.1 + y * 311.7) * 43758.5453
    return n - np.floor(n)

def vnoise(x, y):
    fx, fy = np.floor(x), np.floor(y)
    tx, ty = x - fx, y - fy
    tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty)
    a = hash2(fx, fy); b = hash2(fx + 1, fy)
    c = hash2(fx, fy + 1); d = hash2(fx + 1, fy + 1)
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty

# ------------------------------------------------------------------ camera
class Cam:
    def __init__(self, pos, target, fov, roll_deg, W, H):
        self.pos = np.asarray(pos, float)
        fwd = np.asarray(target, float) - self.pos
        fwd /= (np.linalg.norm(fwd) + 1e-9)
        up0 = np.array([0.0, 1.0, 0.0])
        right = np.cross(fwd, up0)
        if np.linalg.norm(right) < 1e-6:
            right = np.array([1.0, 0.0, 0.0])
        right /= np.linalg.norm(right) + 1e-9
        up = np.cross(right, fwd)
        r = math.radians(roll_deg)
        self.right = right * math.cos(r) + up * math.sin(r)
        self.up = up * math.cos(r) - right * math.sin(r)
        self.fwd = fwd
        self.f = (H * 0.5) / math.tan(math.radians(fov) * 0.5)
        self.W, self.H = W, H

    def to_cam(self, P):
        Q = P - self.pos
        return np.stack([Q @ self.right, Q @ self.up, Q @ self.fwd], -1)

# ------------------------------------------------------------------ ambiente
def build_env(w=384, h=192):
    """mapa de ambiente procedural: céu + glow urbano + neon + janelas distantes."""
    u = (np.arange(w) + 0.5) / w * 2 * np.pi - np.pi
    v = (np.arange(h) + 0.5) / h * np.pi - np.pi / 2
    U, V = np.meshgrid(u, v)
    zen = np.array([0.008, 0.012, 0.032]); hor = np.array([0.062, 0.044, 0.058])
    t = np.clip((V + 0.15) / 0.9, 0, 1)[..., None]
    env = zen * t + hor * (1 - t)
    glow = np.exp(-np.abs(V) * 9.0)[..., None] * np.array([0.105, 0.058, 0.038])
    env = env + glow
    # janelas distantes: gaussianas pequenas (sem blocos)
    rs = np.random.RandomState(3)
    yy, xx = np.mgrid[0:h, 0:w]
    for _ in range(150):
        cu = rs.uniform(-np.pi, np.pi); cv = rs.uniform(-0.06, 0.42)
        iu = (cu + np.pi) / (2 * np.pi) * w; iv = (cv + np.pi / 2) / np.pi * h
        dx = np.abs(xx - iu); dx = np.minimum(dx, w - dx)
        dy = yy - iv
        g = np.exp(-(dx ** 2) / (2 * 1.1 ** 2) - (dy ** 2) / (2 * 0.9 ** 2)) * rs.uniform(0.15, 0.75)
        col = np.array([1.0, 0.68, 0.34]) if rs.rand() < 0.68 else np.array([0.45, 0.68, 1.0])
        env += g[..., None] * col
    # letreiros de neon (faixas verticais suaves)
    for uc, cc, wd in ((0.72, (0.85, 0.10, 0.42), 0.012), (0.20, (0.10, 0.62, 0.95), 0.010),
                       (0.46, (1.0, 0.35, 0.12), 0.008)):
        d = np.abs(U / (2 * np.pi) + 0.5 - uc)
        env += (np.exp(-(d ** 2) / (2 * wd ** 2)) * np.exp(-np.abs(V) * 3.0))[..., None] * np.array(cc) * 0.75
    levels = [env]
    for _ in range(4):
        prev = levels[-1]
        k = (prev * 4 + np.roll(prev, 1, 0) * 2 + np.roll(prev, -1, 0) * 2 + np.roll(prev, 1, 1) * 2
             + np.roll(prev, -1, 1) * 2 + np.roll(np.roll(prev, 1, 0), 1, 1) + np.roll(np.roll(prev, 1, 0), -1, 1)
             + np.roll(np.roll(prev, -1, 0), 1, 1) + np.roll(np.roll(prev, -1, 0), -1, 1)) / 16.0
        levels.append(k)
    return levels

def sample_env(levels, dirs, rough):
    """amostragem bilinear do environment map com mip por rugosidade."""
    h, w = levels[0].shape[:2]
    d = dirs / (np.linalg.norm(dirs, axis=-1, keepdims=True) + 1e-9)
    u = (np.arctan2(d[..., 0], d[..., 2]) + np.pi) / (2 * np.pi) * w - 0.5
    v = (np.arcsin(np.clip(d[..., 1], -1, 1)) + np.pi / 2) / np.pi * h - 0.5
    u0 = np.floor(u); v0 = np.floor(v)
    fu = (u - u0).astype(np.float32); fv = (v - v0).astype(np.float32)
    iu0 = np.mod(u0.astype(np.int32), w); iu1 = np.mod(iu0 + 1, w)
    iv0 = np.clip(v0.astype(np.int32), 0, h - 1); iv1 = np.clip(iv0 + 1, 0, h - 1)
    lv = np.clip((rough * 4.0).astype(np.int32), 0, len(levels) - 1)
    out = np.zeros(dirs.shape[:2] + (3,), np.float32)
    fu3 = fu[..., None]; fv3 = fv[..., None]
    for i in range(len(levels)):
        m = lv == i
        if not m.any():
            continue
        L = levels[i]
        a = L[iv0[m], iu0[m]]; b = L[iv0[m], iu1[m]]
        c = L[iv1[m], iu0[m]]; e = L[iv1[m], iu1[m]]
        out[m] = ((a * (1 - fu3[m]) + b * fu3[m]) * (1 - fv3[m]) +
                  (c * (1 - fu3[m]) + e * fu3[m]) * fv3[m])
    return out

# ------------------------------------------------------------------ raster
class Raster:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.zero()

    def zero(self):
        self.iz = np.zeros((self.H, self.W), np.float32)      # 1/z (maior = perto)
        self.nb = np.zeros((self.H, self.W, 3), np.float32)   # normal*iz acumulada
        self.mb = np.zeros((self.H, self.W), np.float32)      # material
        self.zb = np.full((self.H, self.W), -1.0, np.float32)  # depth normalizada p/ partículas

    def draw(self, mesh, R, t, cam, mat_override=None):
        V = mesh.V @ R.T + t
        N = mesh.N @ R.T
        C = cam.to_cam(V)
        z = C[:, 2]
        okv = z > 0.06
        iz = np.where(okv, 1.0 / np.maximum(z, 1e-6), 0.0)
        sx = np.where(okv, self.W * 0.5 + cam.f * C[:, 0] / np.maximum(z, 1e-6), -1e5)
        sy = np.where(okv, self.H * 0.5 - cam.f * C[:, 1] / np.maximum(z, 1e-6), -1e5)
        T = mesh.T
        i0, i1, i2 = T[:, 0], T[:, 1], T[:, 2]
        # culling vetorizado: fora da tela + backface
        inside = okv[i0] & okv[i1] & okv[i2]
        if not inside.any():
            return
        x0, x1, x2 = sx[i0], sx[i1], sx[i2]
        y0, y1, y2 = sy[i0], sy[i1], sy[i2]
        W, H = self.W, self.H
        bbox_ok = (np.minimum(np.minimum(x0, x1), x2) < W) & (np.maximum(np.maximum(x0, x1), x2) > 0) & \
                  (np.minimum(np.minimum(y0, y1), y2) < H) & (np.maximum(np.maximum(y0, y1), y2) > 0)
        area2 = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        area_ok = np.abs(area2) > 1e-6
        keep = inside & bbox_ok & area_ok
        if not keep.any():
            return
        idx = np.nonzero(keep)[0]
        iz0, iz1, iz2 = iz[i0], iz[i1], iz[i2]
        n0, n1, n2 = N[i0], N[i1], N[i2]
        M = mesh.M
        for k in idx:
            p0x, p1x, p2x = x0[k], x1[k], x2[k]
            p0y, p1y, p2y = y0[k], y1[k], y2[k]
            px0 = max(0, int(min(p0x, p1x, p2x))); px1 = min(W, int(max(p0x, p1x, p2x)) + 1)
            py0 = max(0, int(min(p0y, p1y, p2y))); py1 = min(H, int(max(p0y, p1y, p2y)) + 1)
            if px1 <= px0 or py1 <= py0:
                continue
            GX = np.arange(px0, px1, dtype=np.float32)[None, :] + 0.5
            GY = np.arange(py0, py1, dtype=np.float32)[:, None] + 0.5
            d = (p1y - p2y) * (p0x - p2x) + (p2x - p1x) * (p0y - p2y)
            if abs(d) < 1e-9:
                continue
            w0 = ((p1y - p2y) * (GX - p2x) + (p2x - p1x) * (GY - p2y)) / d
            w1 = ((p2y - p0y) * (GX - p2x) + (p0x - p2x) * (GY - p2y)) / d
            w2 = 1.0 - w0 - w1
            ins = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not ins.any():
                continue
            a0, a1, a2 = iz0[k], iz1[k], iz2[k]
            den = w0 * a0 + w1 * a1 + w2 * a2
            good = ins & (den > 1e-9)
            if not good.any():
                continue
            izc = np.where(good, den, 0.0)
            sub_iz = self.iz[py0:py1, px0:px1]
            front = good & (izc > sub_iz)
            if not front.any():
                continue
            inv = 1.0 / np.where(den > 1e-9, den, 1.0)
            nx = (w0 * a0 * n0[k, 0] + w1 * a1 * n1[k, 0] + w2 * a2 * n2[k, 0]) * inv
            ny = (w0 * a0 * n0[k, 1] + w1 * a1 * n1[k, 1] + w2 * a2 * n2[k, 1]) * inv
            nz = (w0 * a0 * n0[k, 2] + w1 * a1 * n1[k, 2] + w2 * a2 * n2[k, 2]) * inv
            sub_iz[front] = izc[front]
            sn = self.nb[py0:py1, px0:px1]
            sn[..., 0][front] = nx[front]
            sn[..., 1][front] = ny[front]
            sn[..., 2][front] = nz[front]
            self.mb[py0:py1, px0:px1][front] = (mat_override if mat_override is not None else M[k])

# ------------------------------------------------------------------ cena
class V2:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.scene = S.build_all()
        self.alb, self.ro, self.me, self.em, self.kind = S.lut()
        self.env = build_env()
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.px = xx + 0.5; self.py = yy + 0.5
        rs = np.random.RandomState(2024)
        self.grain = [rs.normal(0, 1, (H // 3 + 2, W // 3 + 2)).astype(np.float32) for _ in range(6)]
        # chuva: 3D, periódica em 10 s (quedas inteiras)
        NR = 420
        self.NR = NR
        self.rx = rs.uniform(-9, 9, NR); self.ry = rs.uniform(0, 14, NR)
        self.rz = rs.uniform(-4, 26, NR); self.rk = rs.randint(2, 5, NR).astype(np.float64)
        # faíscas
        NS = 260
        self.NS = NS
        self.sv = np.stack([rs.uniform(-4.2, 4.2, NS), rs.uniform(0.4, 3.4, NS),
                            rs.uniform(-3.2, 3.6, NS)], 1)
        self.slife = rs.uniform(0.16, 0.55, NS)
        self.sborn = rs.uniform(0.0, 0.85, NS)
        self.rng = rs

    # -------------------------------------------------- estado cinematográfico
    def state(self, t):
        shot = "P1"
        for (a, b, nm) in SHOTS:
            if a <= t < b:
                shot = nm
        lean = 0.0; by = 0.0; bz = 0.0; roll = 0.0
        if shot == "P1":
            lean = 0.0
        elif shot == "P2":
            lean = 38.0 * ease(t, 2.15, 3.95); by = -0.02 * ease(t, 2.0, 4.0)
        elif shot == "P3":
            lean = 38.0 + 24.0 * ease(t, 4.0, 5.2); by = -0.055 * ease(t, 4.1, 4.9)
        elif shot == "P4":
            lean = 62.0; by = -0.055
        else:
            lean = 62.0 * (1.0 - ease(t, 8.35, 9.75)); by = -0.055 * (1.0 - ease(t, 8.35, 9.6))

        Rb = g.rotz(np.radians(lean))
        bp = np.array([0.0, by, bz])
        FW = Rb @ np.array([0.0, 0.323, 0.720]) + bp      # eixo da roda dianteira
        RW = Rb @ np.array([0.0, 0.323, -0.730]) + bp     # eixo da traseira
        HM = Rb @ np.array([0.0, 1.585, 0.105]) + bp      # centro do capacete
        CT = Rb @ np.array([0.0, 0.760, 0.000]) + bp      # centro do chassi
        FOV = 40.0

        if shot == "P1":
            u = ease(t, 0.0, 2.0)
            campos = FW + np.array([0.86 - 0.10 * u, -0.055 + 0.02 * u, 1.08 - 0.12 * u])
            camtgt = FW + np.array([0.02, 0.055, 0.02]) + np.array([0.0, 0.10 * u, 0.06 * u])
            FOV = 41.0; roll = -1.6 + 1.2 * u
        elif shot == "P2":
            u = ease(t, 2.0, 4.0)
            campos = CT + np.array([2.62 - 0.30 * u, 0.10 + 0.02 * u, 0.58 - 1.05 * u])
            camtgt = CT + np.array([0.06, -0.02, 0.10 - 0.40 * u])
            FOV = 56.0; roll = -2.0 - 3.2 * u
        elif shot == "P3":
            u = ease(t, 4.0, 6.2)
            campos = RW + np.array([1.52 - 0.16 * u, -0.165 + 0.01 * u, -0.60 - 0.30 * u])
            camtgt = RW + np.array([-0.02, 0.10, 0.44 - 0.08 * u])
            FOV = 52.0; roll = 4.0 + 5.0 * u
        elif shot == "P4":
            u = ease(t, 6.2, 8.2)
            campos = HM + Rb @ np.array([0.62 - 0.06 * u, 0.33 + 0.02 * u, 0.86 - 0.05 * u])
            camtgt = HM + Rb @ np.array([0.0, -0.02, 0.02])
            FOV = 40.0 + 3.0 * u; roll = -3.0 + 5.0 * u
        else:
            # termina EXATAMENTE no estado inicial de P1 (emenda de loop frame-exata)
            u = ease(t, 8.2, 9.86)
            p1c = (g.rotz(np.radians(0.0)) @ np.array([0.0, 0.323, 0.720])) + \
                  np.array([0.86, -0.055, 1.08])
            p1t = (g.rotz(np.radians(0.0)) @ np.array([0.0, 0.323, 0.720])) + \
                  np.array([0.02, 0.055, 0.02])
            c0 = HM + np.array([1.55, 0.25, 1.85]); t0 = HM + np.array([0.0, -0.05, 0.0])
            campos = lerp(c0, p1c, u); camtgt = lerp(t0, p1t, u)
            FOV = 60.0 + (41.0 - 60.0) * u
            roll = -1.6 + 7.0 * (1 - u)

        spin = 2 * np.pi * 3.0 * (t / 10.0)
        shk = 0.0
        if 6.20 <= t < 7.4:
            shk = math.exp(-(t - 6.20) * 5.2)
        if 8.20 <= t < 9.0:
            shk = 0.45 * (1 - ease(t, 8.2, 9.0))
        ph = t * 47.0
        jitter = np.array([math.sin(ph * 1.7), math.sin(ph * 2.4 + 1.1), math.sin(ph * 1.3 + 2.0)]) * 0.045 * shk
        roll += math.sin(ph * 2.2) * 2.2 * shk
        campos = np.asarray(campos, float) + jitter
        return dict(shot=shot, lean=lean, by=by, bz=bz, spin=spin,
                    campos=campos, camtgt=np.asarray(camtgt, float), fov=FOV, roll=roll, shake=shk)

    # -------------------------------------------------- luzes
    def lamps(self):
        return [((3.25, 4.93, 5.0), (1.0, 0.62, 0.28), 7.5),
                ((3.25, 4.93, 15.0), (1.0, 0.62, 0.28), 6.5),
                ((3.25, 4.93, 26.0), (1.0, 0.62, 0.28), 5.5),
                ((3.25, 4.93, 38.0), (1.0, 0.62, 0.28), 5.0)]

    def neon(self):
        return [((5.2, 3.4, 9.0), (1.0, 0.15, 0.55), 3.5),
                ((-6.0, 4.1, 17.0), (0.15, 0.8, 1.0), 3.0),
                ((4.6, 2.8, 33.0), (0.15, 0.8, 1.0), 2.5)]

    # -------------------------------------------------- render de um quadro
    def render(self, t, fi):
        W, H = self.W, self.H
        st = self.state(t)
        cam = Cam(st["campos"], st["camtgt"], st["fov"], st["roll"], W, H)
        rb = Raster(W, H)

        # ---- transformações
        bike_pos = np.array([0.0, st["by"], st["bz"]], float)
        Rb = g.rotz(np.radians(st["lean"]))
        sc = self.scene
        rb.draw(sc["body"], Rb, bike_pos, cam)
        rb.draw(sc["city"], np.eye(3), np.zeros(3), cam)
        # rodas giram no próprio eixo (x) e depois herdam a inclinação
        for key, wz in (("wheel_f", 0.720), ("wheel_r", -0.730)):
            Rw = g.rotx(-st["spin"])            # gira no eixo x local
            off = np.array([0.0, 0.323, wz])
            V = sc[key].V @ Rw.T + off
            M = g.Mesh(V, sc[key].N @ Rw.T, sc[key].T, 0, sc[key].A)
            M.M = sc[key].M.copy()
            rb.draw(M, Rb, bike_pos, cam)

        # ---- chão analítico (plano y=0) com normal por pixel
        Dx = (cam.right[0] * ((self.px - W * 0.5) / cam.f)
              + cam.up[0] * (-(self.py - H * 0.5) / cam.f) + cam.fwd[0]).astype(np.float32)
        Dy = (cam.right[1] * ((self.px - W * 0.5) / cam.f)
              + cam.up[1] * (-(self.py - H * 0.5) / cam.f) + cam.fwd[1]).astype(np.float32)
        Dz = (cam.right[2] * ((self.px - W * 0.5) / cam.f)
              + cam.up[2] * (-(self.py - H * 0.5) / cam.f) + cam.fwd[2]).astype(np.float32)
        gmask = Dy < -0.008
        tpar = np.where(gmask, (-cam.pos[1]) / np.where(gmask, Dy, -1.0), 1e9).astype(np.float32)
        tpar = np.clip(tpar, 0.0, 400.0)
        gx = (cam.pos[0] + Dx * tpar).astype(np.float32)
        gz = (cam.pos[2] + Dz * tpar).astype(np.float32)
        giz = np.where(gmask, (tpar * np.sqrt(Dx * Dx + Dy * Dy + Dz * Dz)) ** -1, 0.0).astype(np.float32)

        use_ground = gmask & (giz > rb.iz)
        # normal do chão com ondulação (poças)
        rip = vnoise(gx * 0.9, gz * 0.9)
        rip2 = vnoise(gx * 3.4 + 5, gz * 3.4)
        pud = smoothstep(0.50, 0.86, vnoise(gx * 0.35 + 3.0, gz * 0.30))
        amp = (0.12 + 0.30 * rip) * (1.0 - pud) * 0.030 + pud * 0.008
        gnx = (vnoise(gx * 0.7 + 0.5, gz * 0.7) - 0.5) * amp * 2.0
        gnz = (vnoise(gx * 0.7, gz * 0.7 + 0.5) - 0.5) * amp * 2.0
        gloss = np.sqrt(np.maximum(0.0, 1 - gnx * gnx - gnz * gnz))
        rb.iz[use_ground] = giz[use_ground]
        rb.nb[..., 0][use_ground] = gnx[use_ground]
        rb.nb[..., 1][use_ground] = gloss[use_ground]
        rb.nb[..., 2][use_ground] = gnz[use_ground]
        rb.mb[use_ground] = S.M_GROUND

        self.last_rb = rb
        # ---- G-buffer -> sombreamento
        iz = rb.iz
        hit = iz > 1e-6
        z = np.where(hit, 1.0 / np.maximum(iz, 1e-9), 0.0).astype(np.float32)
        dirs = np.stack([Dx, Dy, Dz], -1)
        pos = cam.pos[None, None, :].astype(np.float32) + dirs * np.where(hit, z, 0.0)[..., None]
        nrm = rb.nb
        nl = np.linalg.norm(nrm, axis=-1, keepdims=True)
        nrm = np.where(nl > 1e-6, nrm / np.maximum(nl, 1e-6), np.array([0, 1, 0], np.float32))
        # face frontal
        viewv = -dirs / (np.linalg.norm(dirs, axis=-1, keepdims=True) + 1e-9)
        flip = np.einsum('ijk,ijk->ij', nrm, viewv) < 0
        nrm = np.where(flip[..., None], -nrm, nrm)
        mid = np.clip(rb.mb.astype(np.int32), 0, len(self.alb) - 1)

        alb = self.alb[mid]; rough = self.ro[mid]; metal = self.me[mid]
        emis = self.em[mid]; kind = self.kind[mid]
        # ---- chão: material procedural (asfalto/faixa/poça)
        gm = use_ground
        wear = 0.75 + 0.25 * vnoise(gx * 1.6, gz * 1.6)
        g_alb = (0.0135 + 0.006 * rip2) * wear
        # marcas de pista (finas, ao longo de z) + zebra distante
        lane = ((np.abs(np.mod(gx + 0.775, 1.55) - 0.775) < 0.055) &
                (np.abs(gx) < 4.55) & (np.mod(gz, 4.6) < 3.1)).astype(np.float32)
        zebra = ((gz > 10.4) & (gz < 12.6) & (np.abs(gx) < 4.45) &
                 (np.mod(gz, 0.92) < 0.46)).astype(np.float32)
        faixa = np.clip(lane * 0.9 + zebra, 0, 1) * (0.55 + 0.45 * rip2)
        g_alb = g_alb + faixa * 0.020
        alb = np.where(gm[..., None], np.stack([g_alb * 0.86, g_alb * 0.98, g_alb * 1.40], -1), alb)
        rough = np.where(gm, 0.40 * (1 - pud) + 0.028 * pud, rough)
        metal = np.where(gm, 0.0, metal)
        emis = np.where(gm[..., None], 0.0, emis)

        # ---- fachadas procedurais (janelas irregulares, sacadas)
        fac = (kind == 2) & hit & (~gm)
        if fac.any():
            cw, ch = 1.15, 1.75
            fx = np.mod(pos[..., 0], cw) / cw
            fy = np.mod(pos[..., 1], ch) / ch
            wx = np.floor(pos[..., 0] / cw); wy = np.floor(pos[..., 1] / ch)
            h1 = hash2(wx * 1.73 + 3.1, wy * 0.91)
            h2v = hash2(wx * 0.57 - 5.2, wy * 2.31 + 1.7)
            inw = smoothstep(0.12, 0.24, fx) * smoothstep(0.88, 0.76, fx) * \
                  smoothstep(0.18, 0.30, fy) * smoothstep(0.86, 0.74, fy)
            lit = (h1 > 0.52).astype(np.float32) * (0.35 + 0.65 * h2v)
            warmth = h2v
            wcol = (np.array([1.0, 0.68, 0.34], np.float32)[None, None, :] * (1 - warmth[..., None]) +
                    np.array([0.42, 0.62, 1.0], np.float32)[None, None, :] * warmth[..., None])
            glow = (inw * lit * (0.55 + 0.9 * h2v))[..., None] * wcol
            balc = (np.mod(pos[..., 1], ch * 3.5) < 0.16)
            alb = np.where(fac[..., None], np.array([0.030, 0.033, 0.042], np.float32), alb)
            alb = np.where((fac & (inw > 0.5))[..., None], np.array([0.012, 0.018, 0.030], np.float32), alb)
            emis = np.where(fac[..., None], glow, emis)
            rough = np.where(fac, 0.55 - 0.25 * (inw > 0.5), rough)
            alb = np.where((fac & balc)[..., None], np.array([0.020, 0.021, 0.026], np.float32), alb)

        # ---- BRDF
        col = np.zeros((H, W, 3), np.float32)
        Vd = viewv
        # hemisférica fria (céu)
        sky = np.array([0.048, 0.082, 0.165], np.float32)
        gnd = np.array([0.020, 0.018, 0.020], np.float32)
        hemi = gnd + (sky - gnd) * np.clip(nrm[..., 1:2] * 0.5 + 0.5, 0, 1)
        col += alb * hemi * 1.35
        # IBL especular
        refl = dirs - 2.0 * np.einsum('ijk,ijk->ij', dirs, nrm)[..., None] * nrm
        envc = sample_env(self.env, refl, rough.astype(np.float32))
        F0 = 0.04 * (1 - metal[..., None]) + alb * metal[..., None]
        fres = F0 + (1 - F0) * (1 - np.clip(np.einsum('ijk,ijk->ij', nrm, Vd), 0, 1)[..., None]) ** 5
        col += (0.0 if _os.environ.get('V2_NO_IBL') else envc * fres * (0.55 + 0.45 * (1 - rough[..., None])))

        def light(Lpos, Lcol, power, kind_str="point", spotdir=None, cone=0.9):
            nonlocal col
            Lv = np.asarray(Lpos, float)[None, None, :] - pos
            d2 = np.einsum('ijk,ijk->ij', Lv, Lv)
            L = Lv / np.sqrt(d2 + 1e-9)[..., None]
            ndl = np.clip(np.einsum('ijk,ijk->ij', nrm, L), 0, 1)
            if spotdir is not None:
                sd = np.asarray(spotdir, float)
                cosang = -np.einsum('ijk,k->ij', L, sd)
                ndl = ndl * smoothstep(cone - 0.16, cone, cosang)
            att = power / (1.0 + d2 * 0.85)
            Hh = (L + Vd); Hh /= (np.linalg.norm(Hh, axis=-1, keepdims=True) + 1e-9)
            ndh = np.clip(np.einsum('ijk,ijk->ij', nrm, Hh), 0, 1)
            ndv = np.clip(np.einsum('ijk,ijk->ij', nrm, Vd), 0, 1)
            a = np.maximum(rough * rough, 0.002)
            a2 = a * a
            D = a2 / (np.pi * ((ndh * ndh * (a2 - 1) + 1) ** 2) + 1e-9)
            k = (rough + 1) ** 2 / 8.0
            G = (ndv / (ndv * (1 - k) + k)) * (ndl / (ndl * (1 - k) + k))
            vdh = np.clip(np.einsum('ijk,ijk->ij', Vd, Hh), 0, 1)
            Fr = F0 + (1 - F0) * (1 - vdh[..., None]) ** 5
            spec = D[..., None] * G[..., None] * Fr / (4 * ndv[..., None] * ndl[..., None] + 1e-3)
            spec = np.minimum(spec, 2.2)
            diff = alb * (1 - metal[..., None]) / np.pi
            col += ((diff + spec) * (ndl * att)[..., None]) * np.asarray(Lcol, np.float32)

        # luzes fixas
        for (lp, lc, pw) in self.lamps():
            light(lp, lc, pw)
        for (lp, lc, pw) in self.neon():
            light(lp, lc, pw)
        # rim light quente (recorte) + fill frio direcional
        rimdir = np.array([0.55, 0.42, -0.72]); rimdir /= np.linalg.norm(rimdir)
        ndl = np.clip(nrm @ rimdir, 0, 1)
        col += alb * np.array([1.0, 0.50, 0.18], np.float32) * (ndl * 1.05)[..., None]
        filldir = np.array([-0.45, 0.55, 0.70]); filldir /= np.linalg.norm(filldir)
        col += alb * np.array([0.32, 0.56, 0.95], np.float32) * (np.clip(nrm @ filldir, 0, 1) * 0.95)[..., None]

        # farol (spot) — posição segue a moto inclinada
        head_local = np.array([0, 0.930, 0.760])
        head_pos = Rb @ head_local + bike_pos
        head_dir = Rb @ np.array([0, -0.10, 1.0]); head_dir /= np.linalg.norm(head_dir)
        light(head_pos, (1.0, 0.93, 0.80), 16.0, spotdir=head_dir, cone=0.86)
        # farol dobra no chão (poça de luz visível)
        col += emis * (kind == 1)[..., None]

        # ---- sombra de contato sob a moto (elipse suave)
        rel = pos[..., [0, 2]] - np.array([bike_pos[0], bike_pos[2]])
        dsh = np.sqrt((rel[..., 0] / 0.95) ** 2 + (rel[..., 1] / 1.75) ** 2)
        shadow = 1.0 - 0.72 * smoothstep(1.15, 0.25, dsh)
        col = col * np.where(gm, 1.0 if _os.environ.get('V2_NO_SHADOW') else shadow, 1.0)[..., None]

        # ---- SSR no asfalto: espelho alongado, amostragem direta (sem resize)
        if not _os.environ.get('V2_NO_SSR'):
            m = int(H * 0.66)
            rows = np.arange(H, dtype=np.float32)
            sy = np.clip((m - 1 - rows * 0.92).astype(np.int32), 0, m - 1)
            base = col[sy]                                     # (H,W,3) gather de linhas
            sh = (np.sin(rows * 0.075 + t * 2.1) * 3.0 + np.sin(rows * 0.021 - t * 1.1) * 6.0
                  + gnx[:, 0] * 90.0)                          # deslocamento horizontal por linha
            cx = np.mod(np.arange(W, dtype=np.int32)[None, :] + sh.astype(np.int32)[:, None], W)
            refl = base[np.arange(H)[:, None], cx]              # (H,W,3)
            sm = (refl * 0.30 + np.roll(refl, 3, 0) * 0.24 + np.roll(refl, 9, 0) * 0.18
                  + np.roll(refl, 19, 0) * 0.16 + np.roll(refl, 38, 0) * 0.12)
            refl = (sm * 0.5 + np.roll(sm, -3, 1) * 0.25 + np.roll(sm, 3, 1) * 0.25)
            relh = (rows / H)[:, None]
            ndv_g = np.clip(np.einsum('ijk,ijk->ij', nrm, Vd), 0, 1)
            fres_g = (0.05 + 0.95 * (1 - ndv_g) ** 5)[..., None]
            wgt = (np.clip(1.0 - (relh - 0.26) / 0.74, 0, 1) ** 1.6) * (0.045 + 0.60 * pud)
            col = col + refl * (wgt[..., None] * fres_g * 0.55)

        # ---- volumetria (farol + postes), 1/4 res
        q = 4
        dq = dirs[::q, ::q]
        Hq, Wq = dq.shape[:2]
        acc = np.zeros((Hq, Wq, 3), np.float32)
        lights_v = [(head_pos, head_dir, (1.0, 0.86, 0.62), 0.22, 0.55, 0.86)]
        for (lp, lc, pw) in self.lamps():
            lights_v.append((np.array(lp), np.array([0.2, -1.0, 0.0]) / 1.02, lc, 0.42, 0.055 * pw / 12.0, -1))
        for (org, dv, colr, cone_r, gain, cone_cos) in lights_v:
            for s_ in range(3):
                tt = 1.4 + s_ * 4.2
                Pp = cam.pos[None, None, :].astype(np.float32) + dq * tt
                rp = Pp - org[None, None, :].astype(np.float32)
                along = np.einsum('ijk,k->ij', rp, dv)
                perp2 = np.maximum(0.0, np.einsum('ijk,ijk->ij', rp, rp) - along ** 2)
                rad = cone_r * (1.0 + np.maximum(along, 0) * 0.09)
                gv = np.exp(-perp2 / (rad * rad * 3.2)) * (along > -0.4)
                if cone_cos > 0:
                    ang = along / np.sqrt(np.einsum('ijk,ijk->ij', rp, rp) + 1e-6)
                    gv = gv * smoothstep(cone_cos - 0.25, cone_cos, ang)
                acc += (gv * (gain / (1.0 + s_ * 0.55)))[..., None] * np.asarray(colr, np.float32)
        vol = np.stack([np.asarray(_I.fromarray(np.ascontiguousarray(acc[..., c]), mode="F")
                                   .resize((W, H), _I.BILINEAR)) for c in range(3)], -1)
        col = col + (0.0 if _os.environ.get('V2_NO_VOL') else vol)

        # ---- partículas (com integração de cor pelo farol e fog)
        col = self.draw_particles(col, cam, st, t, rb, head_pos, head_dir)

        # ---- fundo (céu) por direção de raio, só onde não houve hit
        skyc = sample_env(self.env, dirs, np.full((H, W), 0.75, np.float32))
        horiz = np.exp(-np.abs(dirs[..., 1] / (np.linalg.norm(dirs, axis=-1) + 1e-9)) * 7.0)[..., None]
        skyc = skyc * 1.0 + horiz * np.array([0.055, 0.040, 0.048], np.float32)
        col = np.where(hit[..., None], col, skyc)

        # ---- pós: bloom contido + tonemap + grade
        if _os.environ.get("V2_NOPOST"):
            return np.clip(np.power(np.clip(col, 0, 1), 1 / 2.2), 0, 1), st, (gx, gz, use_ground, z)
        lum = col @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        bright = np.clip(lum - 0.85, 0, 8)
        small = _I.fromarray(np.clip(bright * 60, 0, 255).astype(np.uint8)).resize((max(2, W // 4), max(2, H // 4)), _I.BILINEAR)
        small = small.filter(ImageFilter.GaussianBlur(radius=max(1.0, W / 260.0)))
        bl = np.asarray(small.resize((W, H), _I.BILINEAR)).astype(np.float32) / 60.0
        col = col + bl[..., None] * np.array([1.0, 0.80, 0.62], np.float32) * 0.22
        # ACES-ish
        x = col * 0.62
        out = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
        out = np.clip(out, 0, 1)
        out = np.power(out, 1 / 2.2)
        # vinheta + grain
        yy = (np.arange(H, dtype=np.float32)[:, None] / H - 0.5) * 2
        xx = (np.arange(W, dtype=np.float32)[None, :] / W - 0.5) * 2
        vig = np.clip(1.0 - 0.24 * (xx * xx * 0.6 + yy * yy * 0.9), 0, 1)
        out = out * vig[..., None]
        gr = self.grain[fi % len(self.grain)]
        gi = np.asarray(_I.fromarray(((gr * 0.5 + 0.5) * 255).astype(np.uint8)).resize((W, H), _I.BILINEAR)).astype(np.float32) / 255.0 - 0.5
        out = np.clip(out + gi[..., None] * 0.020, 0, 1)
        return out, st, (gx, gz, use_ground, z)

    # -------------------------------------------------- partículas
    def draw_particles(self, col, cam, st, t, rb, head_pos, head_dir):
        W, H = self.W, self.H
        lay = np.zeros((H, W, 3), np.float32)
        alp = np.zeros((H, W), np.float32)
        # chuva (3D, periódica)
        fall = (self.ry - (t / 10.0) * 14.0 * self.rk) % 14.0
        import v2_geom as _gg
        P = np.stack([self.rx, fall - 1.5, self.rz], 1)
        C = cam.to_cam(P)
        zz = C[:, 2]; ok = zz > 0.35
        sx = W * 0.5 + cam.f * C[:, 0] / np.maximum(zz, 1e-3)
        sy = H * 0.5 - cam.f * C[:, 1] / np.maximum(zz, 1e-3)
        # atenuação pelo farol (integração de cor)
        rel = P - head_pos
        dist = np.linalg.norm(rel, axis=1)
        cosang = (rel @ head_dir) / (dist + 1e-9)
        lit = 0.25 + 0.75 * np.clip(smoothstep(0.80, 0.97, cosang) * 8.0 / (1 + dist * dist * 0.25), 0, 1)
        for i in range(self.NR):
            if not ok[i]:
                continue
            L = max(1.2, cam.f * 0.22 / zz[i])
            x, y = sx[i], sy[i]
            r = max(1, int(0.5 + L * 0.06))
            x0 = max(0, int(x - r)); x1 = min(W, int(x + r) + 1)
            y0 = max(0, int(y - L)); y1 = min(H, int(y + L * 0.3) + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            yy = np.arange(y0, y1, dtype=np.float32)[:, None]
            prof = np.exp(-((yy - y) / max(2.0, L * 0.55)) ** 2)
            c = np.array([0.62, 0.70, 0.90]) * (0.35 + 1.5 * lit[i])
            a = prof * 0.20
            lay[y0:y1, x0:x1] += c[None, None, :] * a[..., None]
            alp[y0:y1, x0:x1] = np.maximum(alp[y0:y1, x0:x1], np.repeat(a, x1 - x0, 1))
        # faíscas (P3/P4) — físicas, com gravidade e rastro
        t0, t1 = 4.10, 7.20
        if t0 <= t < t1:
            age = np.clip(t - 4.10 - self.sborn, 0, None)
            alive = (age > 0) & (age < self.slife)
            org = np.array([-0.30, 0.16, -0.45])
            Px = org[0] + self.sv[:, 0] * age
            Py = org[1] + self.sv[:, 1] * age - 9.0 * age ** 2
            Pz = org[2] + self.sv[:, 2] * age
            keep = alive & (Py > 0.005)
            if keep.any():
                Pp = np.stack([Px[keep], Py[keep], Pz[keep]], 1)
                Cc = cam.to_cam(Pp)
                zc = Cc[:, 2]; okc = zc > 0.3
                sxs = W * 0.5 + cam.f * Cc[:, 0] / np.maximum(zc, 1e-3)
                sys = H * 0.5 - cam.f * Cc[:, 1] / np.maximum(zc, 1e-3)
                ag = age[keep]
                for i in range(len(sxs)):
                    if not okc[i]:
                        continue
                    a = min(1.0, ag[i] / 0.10) * max(0.0, 1 - ag[i] / 0.55)
                    if a <= 0.02:
                        continue
                    rad = max(0.85, cam.f * 0.0026 / zc[i])
                    x, y = sxs[i], sys[i]
                    r = int(2.2 * rad) + 2
                    x0 = max(0, int(x - r)); x1 = min(W, int(x + r) + 1)
                    y0 = max(0, int(y - r)); y1 = min(H, int(y + r) + 1)
                    if x1 <= x0 or y1 <= y0:
                        continue
                    gy = (np.arange(y0, y1)[:, None] - y) / (2.2 * rad)
                    gx2 = (np.arange(x0, x1)[None, :] - x) / (2.2 * rad)
                    d2 = gx2 * gx2 + gy * gy
                    w = np.exp(-d2 * 2.2) * a
                    c = np.array([1.0, 0.62 + 0.30 * a, 0.20 + 0.55 * a])
                    lay[y0:y1, x0:x1] += c[None, None, :] * (w * 1.5)[..., None]
                    # rastro: 3 pontos menores atrás, na direção da velocidade projetada
                    for kk in (1, 2, 3):
                        xk = x - self.sv[keep][i, 0] * age[keep][i] * cam.f * 0.02 * kk / max(zc[i], 0.4)
                        yk = y + (9.0 * age[keep][i] ** 2) * cam.f * 0.012 * kk / max(zc[i], 0.4)
                        if not (0 <= xk < W and 0 <= yk < H):
                            break
                        rr = max(1, int(1.4 * rad))
                        xa = max(0, int(xk - rr)); xb = min(W, int(xk + rr) + 1)
                        ya = max(0, int(yk - rr)); yb = min(H, int(yk + rr) + 1)
                        if xb <= xa or yb <= ya:
                            continue
                        ww = np.exp(-(((np.arange(xa, xb)[None, :] - xk) / (1.6 * rad)) ** 2 +
                                      ((np.arange(ya, yb)[:, None] - yk) / (1.6 * rad)) ** 2) * 2.0) * a * 0.5
                        lay[ya:yb, xa:xb] += c[None, None, :] * (ww * 1.1)[..., None]
                    alp[y0:y1, x0:x1] = np.maximum(alp[y0:y1, x0:x1], w)
        return col + lay

    # -------------------------------------------------- saída
    def to_frame(self, arr, ow, oh, t, captions=True):
        img = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))
        if (ow, oh) != img.size:
            img = img.resize((ow, oh), Image.LANCZOS)
            img = img.filter(ImageFilter.UnsharpMask(radius=1.3, percent=45, threshold=3))
        if captions:
            self.draw_captions(img, t)
        return np.asarray(img)

    def draw_captions(self, img, t):
        W, H = img.size
        txt = None; a = 0.0
        for (t0, t1, s) in CAPS:
            if t0 <= t < t1:
                txt = s
                a = float(np.clip(min(1.0, (t - t0) / 0.10, (t1 - t) / 0.10), 0, 1))
                break
        if not txt or a <= 0.02:
            return
        dr = ImageDraw.Draw(img)
        sx0, sx1 = int(W * 0.08), int(W * 0.92)
        sy0, sy1 = int(H * 0.15), int(H * 0.72)
        size = int(W * 0.082)
        lines = []
        while size > 14:
            font = ImageFont.truetype(FONT, size)
            stroke = max(5, size // 10)
            words = txt.split(); lines = []; cur = ""
            for w in words:
                test = (cur + " " + w).strip()
                bb = dr.textbbox((0, 0), test, font=font, stroke_width=stroke)
                if bb[2] - bb[0] > (sx1 - sx0) * 0.92 and cur:
                    lines.append(cur); cur = w
                else:
                    cur = test
            if cur:
                lines.append(cur)
            bw = max(dr.textbbox((0, 0), l, font=font, stroke_width=stroke)[2] for l in lines)
            if bw <= (sx1 - sx0) and size * 1.2 * len(lines) <= (sy1 - sy0):
                break
            size = int(size * 0.92)
        font = ImageFont.truetype(FONT, size)
        stroke = max(5, size // 10)
        lh = int(size * 1.18)
        tot = lh * len(lines)
        cy = int(H * 0.63)
        cy = min(max(cy, sy0 + tot // 2), sy1 - tot // 2)
        # sombra
        sh = Image.new("L", img.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle(
            [sx0, cy - tot // 2 - stroke, sx1, cy + tot // 2 + stroke],
            radius=int(H * 0.016), fill=int(70 * a))
        img.paste(Image.new("RGB", img.size, (0, 0, 0)), (0, 0),
                  sh.filter(ImageFilter.GaussianBlur(radius=max(2, int(H * 0.009)))))
        dr = ImageDraw.Draw(img)
        for i, l in enumerate(lines):
            bb = dr.textbbox((0, 0), l, font=font, stroke_width=stroke)
            x = (W - (bb[2] - bb[0])) // 2 - bb[0]
            y = cy - tot // 2 + i * lh + lh // 2 - (bb[3] - bb[1]) // 2 - bb[1]
            dr.text((x + 3, y + 4), l, font=font, fill=(0, 0, 0), stroke_width=stroke, stroke_fill=(0, 0, 0))
            dr.text((x, y), l, font=font, fill=(255, 255, 255), stroke_width=stroke, stroke_fill=(4, 4, 6))

CAPS = [
    (0.10, 1.30, "ISSO COMEÇA NA RODA"),
    (1.45, 1.98, "FAROL NA CHUVA"),
    (2.10, 3.10, "ASFALTO MOLHADO"),
    (3.20, 3.95, "CURVA ERRADA"),
    (4.10, 5.00, "CARENAGEM RASPA"),
    (5.05, 5.95, "FAÍSCA NO CHÃO"),
    (6.25, 7.20, "IMPACTO NO CAPACETE"),
    (7.30, 8.10, "ELE SEGUROU"),
    (8.30, 9.10, "DE VOLTA AO INÍCIO"),
    (9.15, 9.92, "MESMA CURVA"),
]

def encode(W, H, path, frames, fps=24):
    ff = os.path.join(ROOT, "bin", "ffmpeg")
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-colorspace", "bt709", "-movflags", "+faststart", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close(); p.wait()
    return p.returncode

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", type=int, default=0, help="n quadros de teste")
    ap.add_argument("--full", nargs=2, type=int)
    ap.add_argument("--iw", type=int, default=540); ap.add_argument("--ih", type=int, default=960)
    ap.add_argument("--w", type=int, default=1080); ap.add_argument("--h", type=int, default=1920)
    ap.add_argument("--out", default=None)
    ap.add_argument("--keys", default="")
    args = ap.parse_args()
    os.makedirs(os.path.join(ROOT, "entrega"), exist_ok=True)
    t0 = time.time()
    R = V2(args.iw, args.ih)
    print(f"[build] {time.time()-t0:.2f}s  tris=" +
          ",".join(f"{k}:{len(v.T)}" for k, v in R.scene.items()), flush=True)

    if args.test:
        times = []
        step = max(1, 240 // max(1, args.test))
        for i in range(args.test):
            i = i * step
            t = i / 24.0
            a = time.time()
            arr, st, dbg = R.render(t, i)
            fr = R.to_frame(arr, args.w, args.h, t)
            dt = time.time() - a
            times.append(dt)
            print(f"  q{i:02d} {st['shot']} {dt*1000:.0f} ms", flush=True)
        ms = 1000 * float(np.mean(times))
        print(f"TEST_MS_PER_FRAME={ms:.1f}  240F_PROJECTED={ms*240/1000:.1f}s")
        json.dump(dict(frames=args.test, internal=[args.iw, args.ih], out=[args.w, args.h],
                       ms_per_frame=round(ms, 1), projected_240=round(ms * 240 / 1000, 1),
                       per_frame_ms=[round(x * 1000, 1) for x in times]),
                  open(os.path.join(ROOT, "render_metrics.json"), "w"), indent=1)
        return

    if args.full:
        a, b = args.full
        out = args.out or os.path.join(ROOT, "trabalho", "v2_silent.mp4")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        keys = set(int(x) for x in args.keys.split(",") if x.strip())
        kdir = os.path.join(ROOT, "trabalho", "keys")
        if keys:
            os.makedirs(kdir, exist_ok=True)
        t_start = time.time()
        def gen():
            for i in range(a, b):
                t = i / 24.0
                arr, st, _ = R.render(t, i)
                fr = R.to_frame(arr, args.w, args.h, t)
                if i in keys:
                    Image.fromarray(fr).save(os.path.join(kdir, f"k{i:03d}.png"))
                if (i - a) % 12 == 0:
                    el = time.time() - t_start
                    print(f"  q{i:03d}/{b} {st['shot']} {(el/max(1,i-a+1)):.2f}s/q", flush=True)
                yield fr
        rc = encode(args.w, args.h, out, gen())
        print("ENCODE", rc, out, f"total={time.time()-t_start:.1f}s")

if __name__ == "__main__":
    main()
