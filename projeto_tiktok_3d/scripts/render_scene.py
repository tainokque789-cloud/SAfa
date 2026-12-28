#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_scene.py — renderizador 3D procedural 100% CPU (numpy/Pillow).
Backend CPU EXPLICITO: nenhuma chamada a CUDA/HIP/OPTIX/METAL, nenhum import de
torch/cupy/pyopencl/OpenGL. Apenas numpy (float32, single-thread) + Pillow.

Recursos 3D:
 - camera pinhole com basis forward/right/up + roll (view matrix explicita)
 - malha solida (boxes, prismas de roda 16-gonos, esfera/capacete) com
   backface culling, painter's algorithm, sombreamento N.L e fog por profundidade
 - chao por interseccao raio-plano pixel a pixel (projecao inversa)
 - asfalto molhado: value-noise, pocas, faixas de pista, poças de luz fisicas
 - iluminacao volumetrica simulada: 5 amostras/raio contra o eixo do cone do
   farol + lampadas -> scattering exponencial (god rays) em CPU
 - reflexo especular screen-space do cenario no asfalto (espelho + ripple)
 - particulas 3D: chuva periodica (loop-safe) e faiscas balisticas
 - bloom gaussiano, tonemap filmico, vinheta, grao

Uso:
  python render_scene.py --sample
  python render_scene.py --full 0 240 [--out ...] [--w 1080 --h 1920]
"""
import os, sys, math, time, subprocess, argparse
# ---------------------------------------------------------------- CPU-ONLY
# Renderizador explicitamente configurado para CPU: desliga qualquer backend
# de aceleracao por GPU (CUDA / HIP / OPTIX / METAL) antes de importar numpy.
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["HIP_VISIBLE_DEVICES"] = ""
os.environ["GPU_DEVICE_ORDINAL"] = ""
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ------------------------------------------------------------------ utilidades
def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

def sstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)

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

def resize_f(arr, size):
    """resize bilinear de float32 (2D ou HxWx3) via modo F do Pillow."""
    arr = np.asarray(arr, np.float32)
    if arr.ndim == 2:
        return np.asarray(Image.fromarray(arr, mode="F").resize(size, Image.BILINEAR))
    ch = [np.asarray(Image.fromarray(np.ascontiguousarray(arr[..., c]), mode="F").resize(size, Image.BILINEAR))
          for c in range(arr.shape[2])]
    return np.stack(ch, -1)

def kf(t, times, vals):
    if t <= times[0]:
        return float(np.asarray(vals[0], np.float64))
    if t >= times[-1]:
        return float(np.asarray(vals[-1], np.float64))
    for i in range(len(times) - 1):
        if times[i] <= t <= times[i + 1]:
            u = (t - times[i]) / (times[i + 1] - times[i])
            u = 0.5 - 0.5 * math.cos(math.pi * u)
            a = float(vals[i]); b = float(vals[i + 1])
            return a + (b - a) * u
    return float(vals[-1])

def kfv(t, times, rows):
    return np.array([kf(t, times, [r[i] for r in rows]) for i in range(len(rows[0]))], np.float64)

def rotm(yaw=0.0, pitch=0.0, roll=0.0):
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float64)
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]], np.float64)
    Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]], np.float64)
    return Ry @ Rx @ Rz

# ------------------------------------------------------------------ storyboard
T_IMPACT = 4.20
T_FREEZE = 6.70
T_WHIP = 8.55

KEYS_T    = [0.00, 1.60, 2.40, 3.30, 4.20, 4.55, 5.60, 6.70, 7.60, 8.55, 9.40, 10.00]
KEYS_Z    = [0.00, 7.20, 11.00, 16.40, 21.00, 21.60, 22.00, 22.20, 20.00, 12.00, 3.00, 0.00]
KEYS_LEAN = [0.00, 0.00, -5.00, -26.0, -48.0, -63.0, -70.0, -64.0, -30.0, -8.00, 0.00, 0.00]
KEYS_SLIDE= [0.00, 0.00, -0.05, -0.30, -0.72, -0.95, -1.12, -1.18, -0.70, -0.20, 0.00, 0.00]
KEYS_Y    = [0.00, 0.00, 0.00, 0.00, 0.02, 0.13, 0.04, 0.00, 0.00, 0.00, 0.00, 0.00]
KEYS_YAW  = [0.00, 0.00, -2.00, -7.00, -12.0, -16.0, -20.0, -22.0, -12.0, -4.00, 0.00, 0.00]

CAM_T  = [0.00, 2.40, 4.20, 4.55, 5.60, 6.70, 7.60, 8.10, 8.55, 9.40, 10.00]
CAM_TH = [0.0, -8.0, -12.0, -30.0, 35.0, 105.0, 140.0, 230.0, 325.0, -6.0, 0.0]   # graus
CAM_R  = [6.90, 6.30, 5.60, 6.70, 6.20, 6.00, 5.60, 6.00, 6.20, 6.20, 6.90]
CAM_Y  = [1.45, 1.32, 1.14, 1.70, 0.95, 0.95, 0.80, 1.10, 1.30, 1.36, 1.45]
CAM_FOV = [46.0, 44.0, 43.0, 47.0, 50.0, 40.0, 36.0, 44.0, 46.0, 45.0, 46.0]
CAM_ROL = [0.0, -1.0, -4.0, 6.0, -10.0, -14.0, -8.0, -4.0, -2.0, -1.0, 0.0]
CAM_LTY = [0.00, 0.00, -0.10, -0.05, 0.20, 0.40, 0.35, 0.05, 0.00, 0.00, 0.00]  # alvo sobe p/ capacete

CAPS = [(0.15, 1.45, "3 SEGUNDOS"),
        (1.55, 2.95, "CURVA ERRADA"),
        (3.10, 4.10, "ASFALTO MOLHADO"),
        (4.45, 6.90, "O CAPACETE SEGUROU"),
        (7.20, 9.55, "O QUADRO EXATO")]

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def state(t):
    lean_d = kf(t, KEYS_T, KEYS_LEAN)
    lift = 0.16 * sstep(45.0, 72.0, abs(lean_d))
    bp = np.array([-0.55 + kf(t, KEYS_T, KEYS_SLIDE),
                   kf(t, KEYS_T, KEYS_Y) + lift,
                   kf(t, KEYS_T, KEYS_Z)], np.float64)
    lean = math.radians(kf(t, KEYS_T, KEYS_LEAN))
    yaw = math.radians(kf(t, KEYS_T, KEYS_YAW))
    th = math.radians(kf(t, CAM_T, CAM_TH)); rr = kf(t, CAM_T, CAM_R); cy_ = kf(t, CAM_T, CAM_Y)
    cpos = np.array([rr * math.sin(th), cy_, -rr * math.cos(th)], np.float64)
    ctgt = np.array([0.0, 0.55 + kf(t, CAM_T, CAM_LTY), 0.30], np.float64)
    fov = kf(t, CAM_T, CAM_FOV)
    roll = kf(t, CAM_T, CAM_ROL)
    sh = math.exp(-max(0.0, t - T_IMPACT) * 3.4) * sstep(T_IMPACT - 0.30, T_IMPACT, t)
    sh += sstep(8.10, 8.55, t) * (1 - sstep(9.10, 9.75, t)) * 0.45
    ph = t * 41.0
    shake = np.array([math.sin(ph * 1.7) * 0.06, math.sin(ph * 2.3 + 1.1) * 0.05,
                      math.sin(ph * 1.3 + 2.0) * 0.04]) * sh * 1.8
    roll += math.sin(ph * 2.1) * 2.6 * sh
    return bp, lean, yaw, cpos + bp + shake, ctgt + bp + shake * 0.5, fov, roll

class Cam:
    def __init__(self, pos, target, fov, roll_deg, W, H):
        self.pos = np.asarray(pos, np.float64)
        fwd = np.asarray(target, np.float64) - self.pos
        fwd = fwd / (np.linalg.norm(fwd) + 1e-9)
        up0 = np.array([0.0, 1.0, 0.0])
        right = np.cross(fwd, up0)
        if np.linalg.norm(right) < 1e-6:
            right = np.array([1.0, 0, 0])
        right /= (np.linalg.norm(right) + 1e-9)
        up = np.cross(right, fwd)
        r = math.radians(roll_deg)
        self.fwd = fwd
        self.right = right * math.cos(r) + up * math.sin(r)
        self.up = up * math.cos(r) - right * math.sin(r)
        self.f = (H * 0.5) / math.tan(math.radians(fov) * 0.5)
        self.W, self.H = W, H

    def project(self, P):
        P = np.atleast_2d(np.asarray(P, np.float64))
        Q = P - self.pos
        qx = Q @ self.right; qy = Q @ self.up; qz = Q @ self.fwd
        ok = qz > 0.10
        zz = np.where(ok, qz, 1.0)
        sx = np.where(ok, self.W * 0.5 + self.f * qx / zz, -1e4)
        sy = np.where(ok, self.H * 0.5 - self.f * qy / zz, -1e4)
        return sx, sy, qz, ok

# ------------------------------------------------------------------ geometria
def box(cx, cy, cz, sx, sy, sz):
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    v = np.array([[cx - hx, cy - hy, cz - hz], [cx + hx, cy - hy, cz - hz],
                  [cx + hx, cy + hy, cz - hz], [cx - hx, cy + hy, cz - hz],
                  [cx - hx, cy - hy, cz + hz], [cx + hx, cy - hy, cz + hz],
                  [cx + hx, cy + hy, cz + hz], [cx - hx, cy + hy, cz + hz]], np.float64)
    f = [[0, 1, 2, 3], [5, 4, 7, 6], [4, 0, 3, 7], [1, 5, 6, 2], [4, 5, 1, 0], [3, 2, 6, 7]]
    n = np.array([[0, 0, -1], [0, 0, 1], [-1, 0, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0]], np.float64)
    return v, f, n

def wheel(cz, radius, halfw, seg=14):
    """prisma de roda (eixo x): 2 tampas + seg quads laterais."""
    V = []; F = []; N = []
    ringA = []; ringB = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        cy, czz = 0.34 + radius * math.cos(a), cz + radius * math.sin(a)
        ringA.append([-halfw, cy, czz]); ringB.append([halfw, cy, czz])
    V = np.array(ringA + ringB + [[-halfw, 0.34, cz], [halfw, 0.34, cz] + ringA[:0]], np.float64)
    cA = len(ringA) + len(ringB)          # centro capa A
    cB = cA + 1                           # centro capa B
    V = np.vstack([np.array(ringA + ringB, np.float64),
                   np.array([[-halfw, 0.34, cz], [halfw, 0.34, cz]], np.float64)])
    for i in range(seg):
        j = (i + 1) % seg
        F.append([i, j, cA]); N.append([-1, 0, 0])
        F.append([seg + j, seg + i, cB]); N.append([1, 0, 0])
        ang = 2 * math.pi * (i + 0.5) / seg
        F.append([i, seg + i, seg + j, j]); N.append([0, math.cos(ang), math.sin(ang)])
    return V, F, N

class Renderer:
    def __init__(self, W, H):
        self.W, self.H = W, H
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.px = xx + 0.5
        self.py = yy + 0.5
        self.pano = self._build_pano(8192, 640)
        self.micro = np.random.RandomState(555).rand(H, W).astype(np.float32)
        rs = np.random.RandomState(1234)
        self.grain = [rs.normal(0, 1, (H // 4 + 2, W // 4 + 2)).astype(np.float32) for _ in range(8)]
        # chuva: parametros fixos (periodicos)
        Rg = np.random.RandomState(4242)
        self.NR = 320
        self.rx0 = Rg.uniform(-16, 16, self.NR)
        self.rz0 = Rg.uniform(1.2, 30, self.NR)
        self.ry0 = Rg.uniform(0, 16, self.NR)
        self.rk = Rg.randint(1, 3, self.NR).astype(np.float64)   # ciclos inteiros em 10 s
        self.spk_rng = np.random.RandomState(99)
        NS = 260
        self.NS = NS
        self.sv = np.stack([self.spk_rng.uniform(-4.6, 4.6, NS),
                            self.spk_rng.uniform(0.6, 3.8, NS),
                            self.spk_rng.uniform(-3.0, 4.2, NS)], 1)
        self.slife = self.spk_rng.uniform(0.18, 0.62, NS)
        self.sborn = self.spk_rng.uniform(0.0, 0.45, NS)

    # -------------------------------------------------------------- panorama
    def _build_pano(self, Wp, Hp):
        rs = np.random.RandomState(7)
        img = np.zeros((Hp, Wp, 3), np.float32)
        img[..., 0] = 0.020; img[..., 1] = 0.026; img[..., 2] = 0.048
        x = 0
        while x < Wp:
            bw = int(rs.randint(60, 190))
            bh = int(rs.randint(60, Hp - 20))
            top = Hp - bh
            shade = 0.030 + rs.rand() * 0.045
            img[top:, x:x + bw, 0] += shade * 0.8
            img[top:, x:x + bw, 1] += shade * 0.88
            img[top:, x:x + bw, 2] += shade * 1.25
            ncol = max(2, bw // 11); nrow = max(3, bh // 14)
            for c in range(ncol):
                for r in range(nrow):
                    if rs.rand() < 0.40:
                        wy = top + 6 + int(r * (bh - 10) / nrow)
                        wx = x + 4 + int(c * (bw - 6) / ncol)
                        if 0 <= wy < Hp - 4 and wx + 3 < Wp:
                            warm = rs.rand() < 0.74
                            col = (1.0, 0.74, 0.42) if warm else (0.55, 0.78, 1.0)
                            k = 0.08 + rs.rand() * 0.55
                            img[wy:wy + 4, wx:wx + 3, 0] += col[0] * k
                            img[wy:wy + 4, wx:wx + 3, 1] += col[1] * k
                            img[wy:wy + 4, wx:wx + 3, 2] += col[2] * k
            x += bw + int(rs.randint(2, 14))
        for _ in range(90):
            ax = rs.randint(0, Wp - 1); ah = rs.randint(0, 10)
            img[0:ah, ax] = (0.55, 0.06, 0.06)
        return img

    # -------------------------------------------------------------- primitivas
    def add_glow(self, buf, cx, cy, r, color, inten, elong=1.0):
        if r < 0.6 or inten <= 0.001:
            return
        rx, ry = r * elong, r
        x0 = max(0, int(cx - rx)); x1 = min(buf.shape[1], int(cx + rx) + 1)
        y0 = max(0, int(cy - ry)); y1 = min(buf.shape[0], int(cy + ry) + 1)
        if x1 <= x0 or y1 <= y0:
            return
        yy = (np.arange(y0, y1) - cy)[:, None] / max(ry, 1e-6)
        xx = (np.arange(x0, x1) - cx)[None, :] / max(rx, 1e-6)
        d = np.sqrt(xx * xx + yy * yy)
        w = np.exp(-d * d * 3.0) * inten
        for c in range(3):
            buf[y0:y1, x0:x1, c] += w * color[c]

    def add_streak(self, buf, x0, y0, x1, y1, color, inten, width=1.4):
        if inten <= 0.0005:
            return
        hb, wb = buf.shape[:2]
        pad = width + 1.5
        bx0 = max(0, int(min(x0, x1) - pad)); bx1 = min(wb, int(max(x0, x1) + pad) + 1)
        by0 = max(0, int(min(y0, y1) - pad)); by1 = min(hb, int(max(y0, y1) + pad) + 1)
        if bx1 <= bx0 or by1 <= by0:
            return
        gy = np.arange(by0, by1, dtype=np.float32)[:, None]
        gx = np.arange(bx0, bx1, dtype=np.float32)[None, :]
        vx, vy = float(x1 - x0), float(y1 - y0)
        L2 = vx * vx + vy * vy + 1e-6
        tt = np.clip(((gx - x0) * vx + (gy - y0) * vy) / L2, 0, 1)
        dx = gx - (x0 + tt * vx); dy = gy - (y0 + tt * vy)
        d2 = dx * dx + dy * dy
        w = np.exp(-d2 / (width * width * 1.6)) * inten * (0.45 + 0.55 * (1.0 - tt))
        for c in range(3):
            buf[by0:by1, bx0:bx1, c] += w * color[c]

    def fill_poly(self, buf, pts, color, sub=2, mask=None):
        xs = pts[:, 0]; ys = pts[:, 1]
        x0 = max(0, int(np.floor(xs.min()))); x1 = min(self.W, int(np.ceil(xs.max())) + 1)
        y0 = max(0, int(np.floor(ys.min()))); y1 = min(self.H, int(np.ceil(ys.max())) + 1)
        if x1 <= x0 or y1 <= y0:
            return
        h, w = y1 - y0, x1 - x0
        if h * w > 250000:
            return
        if h * w > 40000:
            sub = 1
        gh, gw = h * sub, w * sub
        gx = (x0 + (np.arange(gw) + 0.5) / sub)[None, :]
        gy = (y0 + (np.arange(gh) + 0.5) / sub)[:, None]
        for flip in (0, 1):
            inside = np.ones((gh, gw), bool)
            sign = 1.0 if flip == 0 else -1.0
            for i in range(len(pts)):
                ax, ay = pts[i]; bx, by = pts[(i + 1) % len(pts)]
                inside &= (((bx - ax) * (gy - ay) - (by - ay) * (gx - ax)) * sign >= 0)
            if inside.any():
                break
        else:
            return
        if sub > 1:
            cov = inside.reshape(h, sub, w, sub).mean(axis=(1, 3)).astype(np.float32)
        else:
            cov = inside.astype(np.float32)
        for c in range(3):
            buf[y0:y1, x0:x1, c] = buf[y0:y1, x0:x1, c] * (1 - cov) + color[c] * cov
        if mask is not None:
            mask[y0:y1, x0:x1] = np.maximum(mask[y0:y1, x0:x1], cov)

    # -------------------------------------------------------------- moto
    def mesh_parts(self):
        parts = []
        def add(V, F, N, col, em=0.0):
            parts.append((np.asarray(V, np.float64), F, np.asarray(N, np.float64), col, em))
        add(*box(0, 0.63, 0.02, 0.30, 0.36, 1.05), col=(0.050, 0.055, 0.080))
        add(*box(0, 0.88, 0.16, 0.34, 0.24, 0.52), col=(0.46, 0.055, 0.045))
        add(*box(0, 0.80, -0.52, 0.30, 0.17, 0.52), col=(0.36, 0.045, 0.040))
        add(*box(0, 1.00, -0.74, 0.13, 0.12, 0.09), col=(0.60, 0.03, 0.03), em=3.4)
        add(*box(0.085, 0.70, 0.62, 0.055, 0.60, 0.07), col=(0.17, 0.18, 0.20))
        add(*box(-0.085, 0.70, 0.62, 0.055, 0.60, 0.07), col=(0.17, 0.18, 0.20))
        add(*box(0, 1.04, 0.55, 0.64, 0.06, 0.08), col=(0.11, 0.12, 0.14))
        add(*box(0.30, 1.10, 0.52, 0.10, 0.05, 0.05), col=(0.14, 0.15, 0.17))   # retrovisor
        add(*box(-0.30, 1.10, 0.52, 0.10, 0.05, 0.05), col=(0.14, 0.15, 0.17))
        add(*box(0, 0.98, 0.66, 0.30, 0.30, 0.16), col=(0.44, 0.055, 0.045))    # carenagem
        add(*box(0, 0.94, 0.70, 0.24, 0.19, 0.09), col=(1.0, 0.95, 0.82), em=9.0)
        add(*box(0.17, 0.55, -0.30, 0.085, 0.09, 0.75), col=(0.30, 0.31, 0.33))
        add(*box(0, 1.36, 0.00, 0.50, 0.20, 0.26), col=(0.085, 0.095, 0.130))   # ombros
        add(*box(0, 1.24, 0.02, 0.40, 0.46, 0.26), col=(0.080, 0.090, 0.120))
        add(*box(0.20, 1.20, 0.30, 0.11, 0.11, 0.52), col=(0.075, 0.083, 0.110))
        add(*box(-0.20, 1.20, 0.30, 0.11, 0.11, 0.52), col=(0.075, 0.083, 0.110))
        add(*box(0.20, 0.92, -0.10, 0.13, 0.44, 0.20), col=(0.065, 0.072, 0.098))
        add(*box(-0.20, 0.92, -0.10, 0.13, 0.44, 0.20), col=(0.065, 0.072, 0.098))
        add(*box(0, 1.50, 0.06, 0.11, 0.12, 0.11), col=(0.09, 0.09, 0.11))
        add(*box(0, 0.62, 0.66, 0.20, 0.10, 0.60), col=(0.40, 0.050, 0.042))   # para-lama dianteiro
        add(*box(0, 0.66, -0.66, 0.18, 0.09, 0.44), col=(0.38, 0.045, 0.038))  # para-lama traseiro
        add(*box(0, 1.44, 0.02, 0.30, 0.10, 0.28), col=(0.10, 0.11, 0.14))     # colarinho
        for cz in (0.66, -0.66):
            V, F, N = wheel(cz, 0.340, 0.075)
            add(V, F, N, col=(0.026, 0.026, 0.033))
            V2, F2, N2 = wheel(cz, 0.205, 0.082)
            add(V2, F2, N2, col=(0.14, 0.145, 0.16))
        return parts

    def signs(self):
        return [((5.6, 2.7, 8.5), (1.00, 0.12, 0.42), 1.00),
                ((-6.2, 3.1, 19.0), (0.12, 0.55, 1.00), 0.85),
                ((6.4, 2.1, 29.0), (1.00, 0.50, 0.08), 0.80)]

    def draw_bike(self, out_rgb, out_a, glow, cam, bp, lean, yaw, t=0.0):
        R = rotm(yaw=yaw, roll=lean)
        lamps = list(self.lamp_positions())
        hero = sstep(6.15, 6.95, t) * (1.0 - sstep(8.60, 9.50, t))
        if hero > 0.01:
            lamps.append(((cam.pos[0], cam.pos[1] + 0.5, cam.pos[2]), 0.55 * hero))
        faces = []
        for V, F, N, col, em in self.mesh_parts():
            Vt = (R @ V.T).T + bp[None, :]
            Nw = (R @ N.T).T
            sx, sy, qz, ok = cam.project(Vt)
            for i, f in enumerate(F):
                c = Vt[f].mean(0)
                if float(Nw[i] @ (cam.pos - c)) <= 0:
                    continue
                faces.append((qz[f].mean(), sx[f], sy[f], Nw[i], col, em, c, ok[f]))
        faces.sort(key=lambda x: -x[0])
        for d, sxf, syf, nrm, col, em, cW, okf in faces:
            if not okf.all():
                continue
            sh = 0.16 + 0.10 * max(0.0, float(nrm[1]))
            for lp, lint in lamps:
                Ld = np.array(lp) - cW
                dist = np.linalg.norm(Ld); Ld = Ld / (dist + 1e-6)
                sh += min(lint, 1.2) * 5.0 / (1.0 + dist * dist * 0.10) * max(0.0, float(nrm @ Ld))
            # rim light frio (leitura de silhueta noturna)
            vd = (cam.pos - cW); vd = vd / (np.linalg.norm(vd) + 1e-9)
            sh += 0.34 * max(0.0, float(nrm @ vd)) ** 2
            fog = 1.0 - math.exp(-d * 0.032)
            c = np.array(col, np.float64) * sh + np.array(col, np.float64) * em * 0.55
            for sp, scol, sint in self.signs():
                Ld = np.array(sp) - cW
                dist = np.linalg.norm(Ld); Ld = Ld / (dist + 1e-6)
                ndl = max(0.0, float(nrm @ Ld))
                c = c + np.array(scol, np.float64) * (sint * ndl * 0.55 / (1.0 + dist * dist * 0.10))
            c = c * (1 - 0.55 * fog) + np.array([0.030, 0.040, 0.070]) * fog
            self.fill_poly(out_rgb, np.stack([sxf, syf], 1), np.clip(c, 0, 5.0), mask=out_a)
        # capacete: esfera sombreada + visor + specular
        hc = bp + R @ np.array([0, 1.63, 0.10])
        sx, sy, qz, ok = cam.project(hc)
        if ok[0]:
            rpix = cam.f * 0.175 / max(qz[0], 0.25)
            x0 = max(0, int(sx[0] - rpix - 2)); x1 = min(self.W, int(sx[0] + rpix + 3))
            y0 = max(0, int(sy[0] - rpix - 2)); y1 = min(self.H, int(sy[0] + rpix + 3))
            if x1 > x0 and y1 > y0:
                gy = (np.arange(y0, y1) - sy[0])[:, None]
                gx = (np.arange(x0, x1) - sx[0])[None, :]
                d2 = (gx * gx + gy * gy) / max(rpix * rpix, 1e-6)
                ins = (d2 <= 1.0).astype(np.float32)
                nz = np.sqrt(np.clip(1 - d2, 0, 1))
                nx = gx / max(rpix, 1e-6); ny = -gy / max(rpix, 1e-6)
                Lv = np.array([0.45, 0.85, -0.30]); Lv /= np.linalg.norm(Lv)
                ndl = np.clip(nx * Lv[0] + ny * Lv[1] + nz * Lv[2], 0, 1)
                # base clara do casco + neon refletido na esquerda
                col = np.array([0.62, 0.64, 0.68], np.float32)[None, None, :] * (0.22 + 0.95 * ndl[..., None])
                col = col + np.clip(-nx, 0, 1)[..., None] * np.array([0.35, 0.10, 0.30], np.float32) * 0.55
                visor = smoothstep(0.20, -0.32, ny) * (d2 < 0.80)
                col = col * (1 - 0.88 * visor[..., None]) + np.array([0.03, 0.06, 0.13], np.float32) * (0.88 * visor[..., None])
                spec = np.clip(ndl, 0, 1) ** 24 * 2.2
                col = col + spec[..., None] * np.array([1.0, 0.97, 0.90], np.float32)
                for c in range(3):
                    out_rgb[y0:y1, x0:x1, c] = out_rgb[y0:y1, x0:x1, c] * (1 - ins) + col[..., c] * ins
                out_a[y0:y1, x0:x1] = np.maximum(out_a[y0:y1, x0:x1], ins)
        # halos aditivos
        head_pos = bp + R @ np.array([0, 0.94, 0.72])
        head_dir = R @ np.array([0, -0.12, 1.0]); head_dir /= np.linalg.norm(head_dir)
        sx, sy, qz, ok = cam.project(head_pos)
        if ok[0]:
            r = cam.f * 0.17 / max(qz[0], 0.25)
            near = min(1.0, 3.0 / max(qz[0], 0.4))
            self.add_glow(glow, sx[0], sy[0], r * 3.0, (1.0, 0.93, 0.78), 0.33 * near)
            self.add_glow(glow, sx[0], sy[0], r * 1.0, (1.0, 0.98, 0.93), 0.95 * near)
        tp = bp + R @ np.array([0, 1.00, -0.74])
        sx, sy, qz, ok = cam.project(tp)
        if ok[0]:
            self.add_glow(glow, sx[0], sy[0], cam.f * 0.11 / max(qz[0], 0.25) * 2.8, (1.0, 0.12, 0.07), 0.70)
        return head_pos, head_dir

    def signs_col(self, c):
        return c

    def lamp_positions(self):
        return [((3.6, 4.6, 6.0), 1.00), ((-3.9, 4.4, 15.5), 0.90),
                ((3.7, 4.7, 26.0), 0.85), ((-4.0, 4.3, 36.0), 0.70)]

    # -------------------------------------------------------------- frame
    def render(self, t, frame_idx):
        W, H = self.W, self.H
        bp, lean, yaw, cpos, ctgt, fov, roll = state(t)
        cam = Cam(cpos, ctgt, fov, roll, W, H)
        R = rotm(yaw=yaw, roll=lean)
        glow = np.zeros((H, W, 3), np.float32)

        # ---------- raios ----------
        dx = ((self.px - W * 0.5) / cam.f).astype(np.float32)
        dy = (-(self.py - H * 0.5) / cam.f).astype(np.float32)
        Dx = (cam.right[0] * dx + cam.up[0] * dy + cam.fwd[0]).astype(np.float32)
        Dy = (cam.right[1] * dx + cam.up[1] * dy + cam.fwd[1]).astype(np.float32)
        Dz = (cam.right[2] * dx + cam.up[2] * dy + cam.fwd[2]).astype(np.float32)
        del dx, dy
        ground = Dy < -0.004
        tpar = np.where(ground, (-cpos[1]) / np.where(ground, Dy, -1.0), 1e6).astype(np.float32)
        tpar = np.clip(tpar, 0.0, 500.0)
        gx = (cpos[0] + Dx * tpar).astype(np.float32)
        gz = (cpos[2] + Dz * tpar).astype(np.float32)
        depth = tpar * np.sqrt(Dx * Dx + Dz * Dz + 1e-9)

        # ---------- ceu ----------
        inv = 1.0 / (np.sqrt(Dx * Dx + Dy * Dy + Dz * Dz) + 1e-6)
        el = Dy * inv
        k = np.clip((el + 0.03) / 0.65, 0, 1)
        sky_top = np.array([0.008, 0.011, 0.028], np.float32)
        sky_hor = np.array([0.075, 0.055, 0.082], np.float32)
        img = sky_top + (sky_hor - sky_top) * ((1 - k) ** 1.8)[..., None]
        img = img + np.array([0.085, 0.042, 0.026], np.float32) * np.exp(-np.clip(el, 0, 1) * 17)[..., None]

        # ---------- panorama ----------
        pano = self.pano
        ph, pw = pano.shape[:2]
        yaw_cam = math.atan2(cam.fwd[0], cam.fwd[2])
        az = yaw_cam + np.arctan2((self.px - W * 0.5), cam.f)
        colidx = np.mod((az / (2 * math.pi) * pw).astype(np.int32), pw)
        EL_TOP, EL_BOT = 0.62, -0.03
        ridx = np.clip((ph * (EL_TOP - el) / (EL_TOP - EL_BOT)).astype(np.int32), 0, ph - 1)
        sample = pano[ridx, colidx] * 0.72
        mask = (el > -0.006) & (ridx < ph - 1)
        img = np.where(mask[..., None], img + sample, img)
        img = img + np.array([0.070, 0.052, 0.058], np.float32) * np.exp(-np.abs(el) * 20)[..., None]

        # ---------- postes + letreiros neon ----------
        for lp, lint in self.lamp_positions():
            base = np.array([lp[0] * 0.90, 0.0, lp[2]])
            s0 = cam.project(base); s1 = cam.project(np.array(lp))
            if s0[3][0] and s1[3][0]:
                self.add_streak(img, s0[0][0], s0[1][0], s1[0][0], s1[1][0], (0.09, 0.10, 0.13), 1.0, width=1.2)
                r = cam.f * 0.42 / max(s1[2][0], 0.5)
                self.add_glow(glow, s1[0][0], s1[1][0], r * 1.7, (1.0, 0.68, 0.34), 0.55 * lint)
        for sp, scol, sint in self.signs():
            s = cam.project(np.array(sp))
            if s[3][0]:
                r = cam.f * 0.55 / max(s[2][0], 0.5)
                self.add_glow(glow, s[0][0], s[1][0], r * 1.1, scol, 0.30 * sint)
                self.add_glow(img, s[0][0], s[1][0], r * 0.55, scol, 0.55 * sint)
                self.add_glow(img, s[0][0], s[1][0], r * 1.0, scol, 0.18 * sint)

        # ---------- moto (camada com cobertura) ----------
        bike_rgb = np.zeros((H, W, 3), np.float32)
        bike_a = np.zeros((H, W), np.float32)
        head_pos, head_dir = self.draw_bike(bike_rgb, bike_a, glow, cam, bp, lean, yaw, t)

        # ---------- chuva ----------
        fall = (self.ry0 - (t / 10.0) * 16.0 * self.rk) % 16.0
        Pr = np.stack([self.rx0 + cpos[0], fall + cpos[1] - 6.0, self.rz0 + cpos[2]], 1)
        sxr, syr, qzr, okr = cam.project(Pr)
        for i in range(self.NR):
            if not okr[i] or qzr[i] < 0.8:
                continue
            L = max(1.6, cam.f * 0.26 / qzr[i])
            it = 0.055 + 0.065 * (1.0 - min(1.0, qzr[i] / 26.0))
            self.add_streak(glow, sxr[i], syr[i], sxr[i] + L * 0.20, syr[i] + L,
                            (0.55, 0.64, 0.82), it, width=1.0)

        # ---------- faiscas ----------
        org = bp + R @ np.array([0.0, 0.34, -0.40])
        if T_IMPACT - 0.05 < t < T_IMPACT + 1.75:
            dt = t - T_IMPACT
            age = np.clip(dt - self.sborn, 0, None)
            alive = (age > 0) & (age < self.slife)
            Px_ = org[0] + self.sv[:, 0] * age
            Py_ = org[1] + self.sv[:, 1] * age - 8.5 * age * age
            Pz_ = org[2] + self.sv[:, 2] * age
            Px_ = Px_ + 0.35 * np.sin(age * 9.0)
            keep = alive & (Py_ > 0.02)
            if keep.any():
                sxs, sys_, qzs, oks = cam.project(np.stack([Px_[keep], Py_[keep], Pz_[keep]], 1))
                ag = age[keep]
                for i in range(len(sxs)):
                    if not oks[i] or qzs[i] < 0.4:
                        continue
                    a = min(1.0, ag[i] / 0.22) * max(0.0, 1.0 - ag[i] / 1.25)
                    if a <= 0.02:
                        continue
                    r = max(1.0, cam.f * 0.020 / qzs[i])
                    # rastro (streak) + nucleo
                    self.add_streak(glow, sxs[i], sys_[i], sxs[i] - self.sv[keep][i, 0] * 0.045,
                                    sys_[i] + self.sv[keep][i, 1] * 0.045,
                                    (1.0, 0.55, 0.16), 0.55 * a, width=r)
                    self.add_glow(glow, sxs[i], sys_[i], r * 2.6, (1.0, 0.50 + 0.3 * a, 0.12 + 0.45 * a), 0.30 * a)
                    self.add_glow(glow, sxs[i], sys_[i], r * 0.9, (1.0, 0.94, 0.86), 0.55 * a)
        if T_IMPACT <= t < T_IMPACT + 0.5:
            fa = math.exp(-(t - T_IMPACT) * 7.5)
            s = cam.project(org)
            if s[3][0]:
                self.add_glow(glow, s[0][0], s[1][0], cam.f * 0.85 / max(s[2][0], 0.4), (1.0, 0.70, 0.40), 0.55 * fa)

        # cenario completo (para o reflexo no asfalto)
        # linhas de velocidade (cena 1) — reforço de rastreio
        spd = sstep(0.10, 0.9, t) * (1.0 - sstep(2.6, 3.3, t))
        if spd > 0.02:
            Rs_ = np.random.RandomState(777)
            for _ in range(26):
                yy_ = Rs_.uniform(0.30, 0.92) * H
                ln = Rs_.uniform(0.05, 0.16) * W
                xx_ = Rs_.uniform(-0.2, 1.1) * W
                self.add_streak(glow, xx_, yy_, xx_ + ln, yy_, (0.55, 0.62, 0.80), 0.10 * spd, width=1.2)
        scen = np.where(bike_a[..., None] > 0, bike_rgb, img) + glow * 1.0

        # ---------- chao ----------
        grain = vnoise(gx * 11.0, gz * 11.0)
        patch = vnoise(gx * 0.55 + 11.0, gz * 0.42)
        grain2 = self.micro
        puddle = smoothstep(0.50, 0.88, patch).astype(np.float32)
        alb = (0.022 + 0.030 * grain + 0.016 * grain2 + 0.010 * patch).astype(np.float32)
        chao = np.stack([alb * 0.86, alb * 0.96, alb * 1.42], -1).astype(np.float32)
        # guias (meio-fio) + calcada: |x| > 5.15
        curb = smoothstep(5.10, 5.18, np.abs(gx))
        calc = smoothstep(5.18, 5.30, np.abs(gx))
        tile = 0.5 + 0.5 * np.sin(gx * 9.0) * np.sin(gz * 9.0)
        chao = chao * (1 - calc[..., None] * 0.85) + calc[..., None] * (np.stack([0.052 * tile + 0.020, 0.054 * tile + 0.020,
                                                                                    0.060 * tile + 0.022], -1).astype(np.float32))
        edge = smoothstep(0.10, 0.0, np.abs(np.abs(gx) - 5.14))
        chao = chao + (edge * 0.16)[..., None] * np.array([0.9, 0.9, 0.95], np.float32)
        # trilhas de pneu (mais molhadas/escuras)
        track = np.exp(-((np.abs(gx - 0.85) - 0.0) ** 2) / 0.10) + 0.85 * np.exp(-((np.abs(gx + 1.35)) ** 2) / 0.10)
        chao = chao * (1 - np.clip(track, 0, 1)[..., None] * 0.35)
        puddle = np.clip(puddle + 0.5 * np.clip(track, 0, 1) * smoothstep(0.4, 0.8, patch), 0, 1)
        # faixas de pista
        lane = np.maximum(smoothstep(0.055, 0.0, np.abs(gx - 2.55)),
                          smoothstep(0.055, 0.0, np.abs(gx + 3.25)))
        dash = smoothstep(0.52, 0.38, np.abs(((gz * 0.75) % 1.0) - 0.5))
        lane = np.maximum(lane, smoothstep(0.075, 0.0, np.abs(gx - 0.02)) * dash * 0.85)
        lane = lane * (1 - calc)
        wear = (0.40 + 0.60 * vnoise(gx * 3.0, gz * 3.0)).astype(np.float32)
        chao = chao + (lane * wear)[..., None] * np.array([0.26, 0.255, 0.23], np.float32)
        chao = chao * (1.0 - 0.70 * puddle[..., None]) + puddle[..., None] * np.array([0.004, 0.008, 0.018], np.float32)

        relx = gx - head_pos[0]; relz = gz - head_pos[2]
        dl = np.sqrt(relx * relx + relz * relz + head_pos[1] * head_pos[1] * 1.6)
        cosb = (relx * head_dir[0] + relz * head_dir[2]) / np.maximum(dl, 1e-3)
        beam = smoothstep(0.64, 0.98, cosb) * (11.0 / (1.0 + dl * dl * 0.55)) \
               * (0.80 + 0.35 * patch)
        glitter = np.maximum(grain - 0.82, 0.0) * 5.0 * smoothstep(0.55, 0.97, cosb) * 9.0
        beam = beam + glitter * 0.35
        illum = beam[..., None] * np.array([0.98, 0.94, 0.84], np.float32)
        for lp, lint in self.lamp_positions():
            d2 = (gx - lp[0]) ** 2 + (gz - lp[2]) ** 2
            pool = lint * 5.0 / (1.0 + d2 * 0.085) * smoothstep(0.0, 1.0, 1.0 - d2 / 80.0)
            illum = illum + np.maximum(pool, 0)[..., None] * np.array([1.0, 0.62, 0.28], np.float32)
        for sp, scol, sint in self.signs():
            d2 = (gx - sp[0]) ** 2 + (gz - sp[2]) ** 2
            pool = sint * 3.4 / (1.0 + d2 * 0.10) * smoothstep(0.0, 1.0, 1.0 - d2 / 70.0)
            illum = illum + np.maximum(pool, 0)[..., None] * np.array(scol, np.float32)
        if T_IMPACT <= t < T_IMPACT + 0.6:
            fa = math.exp(-(t - T_IMPACT) * 6.5) * 3.4
            df = (gx - org[0]) ** 2 + (gz - org[2]) ** 2
            illum = illum + (fa * np.exp(-df * 0.22))[..., None] * np.array([1.0, 0.68, 0.38], np.float32)
        chao = chao + chao * np.clip(illum, 0, 3.2) * 1.35 + np.clip(illum, 0, 3.0) * 0.022
        spm = (puddle ** 2) * (0.45 + 0.55 * (0.5 + 0.5 * np.sin(gz * 2.6 + t * 6.0) * np.sin(gx * 1.9 - t * 2.0)))
        chao = chao + spm[..., None] * np.array([0.05, 0.075, 0.13], np.float32)

        # reflexo screen-space (espelho + ripple)
        band = scen[:int(H * 0.46)][::-1]
        refl = resize_f(np.clip(band, 0, 2.2), (W, H))
        rows = np.arange(H, dtype=np.float32)
        shift = (np.sin(rows * 0.070 + t * 3.0) * 4.0 + np.sin(rows * 0.019 - t * 1.7) * 7.0).astype(np.int32)
        cidx = np.mod(np.arange(W, dtype=np.int32)[None, :] - shift[:, None], W)
        refl = np.take_along_axis(refl, cidx[:, :, None], axis=1)
        rel = (rows / H)[:, None]
        rw = np.clip(1.0 - (rel - 0.42) / 0.58, 0, 1) ** 1.6 * (0.22 + 0.78 * puddle)
        chao = chao + refl * (rw * 0.50)[..., None]
        chao[1:] = chao[1:] * 0.76 + chao[:-1] * 0.24

        fogw = ((1.0 - np.exp(-depth * 0.016)) * 0.95)[..., None]
        chao = chao * (1 - fogw) + np.array([0.040, 0.048, 0.078], np.float32) * fogw
        bg = np.where(ground[..., None], chao, img)
        # neblina quente colada no horizonte (esconde a emenda ceu/chao)
        hz = np.exp(-np.abs(Dy * inv)[...] * 26)[..., None]
        bg = bg + hz * np.array([0.055, 0.040, 0.045], np.float32)
        # composicao: cobertura da moto + camada aditiva (chuva/faiscas/halos)
        out = bg * (1 - bike_a[..., None]) + bike_rgb * bike_a[..., None]
        out = out + np.minimum(glow, 2.2)

        # ---------- volumetrico ----------
        q = 4
        Dq_st = np.stack([Dx[::q, ::q], Dy[::q, ::q], Dz[::q, ::q]], -1)
        acc = np.zeros(Dq_st.shape, np.float32)
        lights = [(head_pos, head_dir, (1.0, 0.90, 0.74), 0.20, 0.34)]
        for lp, lint in self.lamp_positions():
            lights.append((np.array(lp), np.array([0.0, -1.0, 0.0]), (1.0, 0.58, 0.24), 0.34, 0.055 * lint))
        for org_, dirv, colr, cone_r, gain in lights:
            dirv = np.asarray(dirv, np.float64)
            for s_ in range(4):
                tt = 0.9 + s_ * 2.6
                Pp = cpos[None, None, :].astype(np.float32) + Dq_st * tt
                rp = Pp - org_[None, None, :].astype(np.float32)
                along = rp[..., 0] * dirv[0] + rp[..., 1] * dirv[1] + rp[..., 2] * dirv[2]
                perp2 = np.maximum(0.0, (rp[..., 0] ** 2 + rp[..., 1] ** 2 + rp[..., 2] ** 2) - along ** 2)
                rad = cone_r * (1.0 + np.maximum(along, 0) * 0.10)
                g = np.exp(-perp2 / (rad * rad * 3.0)) * (along > -0.3)
                acc += (g * (gain / (1.0 + s_ * 0.55)))[..., None] * np.array(colr, np.float32)
        vol = resize_f(acc, (W, H))
        out = out + vol

        # ---------- bloom ----------
        lum = out.mean(axis=2)
        bright = np.clip((lum - 0.45) * 2.1, 0, 6)
        small = Image.fromarray(np.clip(bright * 40, 0, 255).astype(np.uint8)).resize((max(2, W // 4), max(2, H // 4)), Image.BILINEAR)
        small = small.filter(ImageFilter.GaussianBlur(radius=max(1.0, W / 220.0)))
        bl = np.asarray(small.resize((W, H), Image.BILINEAR)).astype(np.float32) / 40.0
        out = out + bl[..., None] * np.array([1.0, 0.82, 0.62], np.float32) * 0.42

        # ---------- tonemap ----------
        out = np.clip(out, 0, None)
        tm = 1.0 - np.exp(-out * 1.85)
        tm = np.power(np.clip(tm, 0, 1), 0.90)
        yy = (np.arange(H, dtype=np.float32)[:, None] / H - 0.5) * 2
        xx = (np.arange(W, dtype=np.float32)[None, :] / W - 0.5) * 2
        vig = np.clip(1.0 - 0.26 * (xx * xx * 0.55 + yy * yy * 0.85), 0, 1)
        tm = tm * vig[..., None]
        g = self.grain[frame_idx % len(self.grain)]
        gi = np.asarray(Image.fromarray(((g * 0.5 + 0.5) * 255).astype(np.uint8))
                        .resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.0 - 0.5
        tm = tm + gi[..., None] * 0.026
        return np.clip(tm, 0, 1)

    # -------------------------------------------------------------- saída
    def to_frame_u8(self, arr, out_w, out_h, t, captions=True):
        img = Image.fromarray((np.clip(arr, 0, 1) ** (1.0 / 1.05) * 255).astype(np.uint8))
        if (out_w, out_h) != img.size:
            img = img.resize((out_w, out_h), Image.LANCZOS)
            img = img.filter(ImageFilter.UnsharpMask(radius=1.4, percent=55, threshold=2))
        if captions:
            self.draw_captions(img, t)
        return np.asarray(img)

    def draw_captions(self, img, t):
        W, H = img.size
        txt = None; alpha = 0.0
        for (t0, t1, s) in CAPS:
            if t0 <= t < t1:
                txt = s
                alpha = float(np.clip(min(1.0, (t - t0) / 0.14, (t1 - t) / 0.14), 0, 1))
                break
        if txt is None or alpha <= 0.01:
            return
        sx0, sx1 = int(W * 0.08), int(W * 0.92)
        sy0, sy1 = int(H * 0.15), int(H * 0.72)
        dr = ImageDraw.Draw(img)
        size = int(W * 0.080)
        lines = []
        while size > 14:
            font = ImageFont.truetype(FONT_PATH, size)
            stroke = max(4, size // 11)
            words = txt.split(); lines = []; cur = ""
            for w in words:
                test = (cur + " " + w).strip()
                bb = dr.textbbox((0, 0), test, font=font, stroke_width=stroke)
                if bb[2] - bb[0] > (sx1 - sx0) * 0.90 and cur:
                    lines.append(cur); cur = w
                else:
                    cur = test
            if cur:
                lines.append(cur)
            bw = max(dr.textbbox((0, 0), l, font=font, stroke_width=stroke)[2] for l in lines)
            if bw <= (sx1 - sx0) and size * 1.2 * len(lines) <= (sy1 - sy0):
                break
            size = int(size * 0.92)
        font = ImageFont.truetype(FONT_PATH, size)
        stroke = max(4, size // 11)
        lh = int(size * 1.18)
        tot = lh * len(lines)
        cy = int(H * 0.655)
        cy = min(max(cy, sy0 + tot // 2), sy1 - tot // 2)
        ov = Image.new("L", img.size, 0)
        od = ImageDraw.Draw(ov)
        od.rounded_rectangle([sx0, cy - tot // 2 - stroke * 2, sx1, cy + tot // 2 + stroke * 2],
                             radius=int(H * 0.018), fill=int(85 * alpha))
        img.paste(Image.new("RGB", img.size, (0, 0, 0)), (0, 0),
                  ov.filter(ImageFilter.GaussianBlur(radius=max(2, int(H * 0.010)))))
        dr = ImageDraw.Draw(img)
        for i, l in enumerate(lines):
            bb = dr.textbbox((0, 0), l, font=font, stroke_width=stroke)
            x = (W - (bb[2] - bb[0])) // 2 - bb[0]
            y = cy - tot // 2 + i * lh + lh // 2 - (bb[3] - bb[1]) // 2 - bb[1]
            dr.text((x, y), l, font=font, fill=(255, 255, 255), stroke_width=stroke,
                    stroke_fill=(0, 0, 0))

# ------------------------------------------------------------------ execução
def ffmpeg_bin():
    here = os.path.dirname(os.path.abspath(__file__))
    cand = os.path.join(here, "..", "bin", "ffmpeg")
    return cand if os.path.exists(cand) else "ffmpeg"

def encode_frames(W, H, out_path, frames_iter, fps=24):
    cmd = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-movflags", "+faststart", out_path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in frames_iter:
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    p.wait()
    return p.returncode

def cpu_banner():
    gpu_mods = [m for m in ("torch", "cupy", "pyopencl", "OpenCL", "tensorrt", "pycuda")
                if m in sys.modules]
    print("=" * 66)
    print("RENDERIZADOR: CPU-ONLY (numpy float32 + Pillow)")
    print("  CUDA_VISIBLE_DEVICES=''  HIP_VISIBLE_DEVICES=''  GPU_DEVICE_ORDINAL=''")
    print("  modulos GPU carregados:", gpu_mods if gpu_mods else "NENHUM")
    print("  backend grafico: nenhum | threads:", os.environ.get("OMP_NUM_THREADS"))
    print("=" * 66, flush=True)

def main():
    cpu_banner()
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--full", nargs=2, type=int)
    ap.add_argument("--w", type=int, default=1080)
    ap.add_argument("--h", type=int, default=1920)
    ap.add_argument("--iw", type=int, default=720)
    ap.add_argument("--ih", type=int, default=1280)
    ap.add_argument("--out", default=None)
    ap.add_argument("--keyframes", default="")
    ap.add_argument("--keys-dir", default=None)
    args = ap.parse_args()
    base = os.path.dirname(os.path.abspath(__file__))
    outdir = os.path.join(base, "..", "entrega")

    if args.sample:
        ow, oh = 540, 960
        R = Renderer(540, 960)
        os.makedirs(os.path.join(outdir, "sample"), exist_ok=True)
        frames = []; tot = 0.0
        for i in range(24):
            t = i / 24.0
            t0 = time.time()
            arr = R.render(t, i)
            fr = R.to_frame_u8(arr, ow, oh, t)
            dt = time.time() - t0
            tot += dt; frames.append(fr)
            print(f"  q{i:02d} t={t:5.3f}  {dt*1000:6.1f} ms", flush=True)
        avg = tot / 24.0
        print(f"SAMPLE_AVG_MS={avg*1000:.1f}")
        print(f"EST_240_540x960={240*avg:.1f}s")
        print(f"EST_240_720x1280={240*avg*(720/540)**2:.1f}s")
        print(f"EST_240_1080x1920={240*avg*(1080/540)**2:.1f}s")
        encode_frames(ow, oh, os.path.join(outdir, "sample_1s_540x960.mp4"), frames)
        for i in (0, 6, 12, 18, 23):
            Image.fromarray(frames[i]).save(os.path.join(outdir, "sample", f"sample_{i:03d}.png"))
        return

    if args.full:
        a, b = args.full
        out = args.out or os.path.join(base, "..", "trabalho", "video_silent_1080.mp4")
        keyidx = set(int(x) for x in args.keyframes.split(",") if x.strip())
        kdir = args.keys_dir or os.path.join(base, "..", "trabalho", "keys")
        if keyidx:
            os.makedirs(kdir, exist_ok=True)
        R = Renderer(args.iw, args.ih)
        t_start = time.time()
        def gen():
            for i in range(a, b):
                t = i / 24.0
                arr = R.render(t, i)
                fr = R.to_frame_u8(arr, args.w, args.h, t, captions=True)
                if i in keyidx:
                    Image.fromarray(fr).save(os.path.join(kdir, f"key_{i:03d}.png"))
                if (i - a) % 24 == 0:
                    el = time.time() - t_start
                    print(f"  q{i:03d}/{b} t={t:5.3f}  media={el/max(1,i-a+1):.2f}s/q", flush=True)
                yield fr
        rc = encode_frames(args.w, args.h, out, gen())
        print("ENCODE_RC", rc, out, f"total={time.time()-t_start:.1f}s")
        return
    print("nada a fazer")

if __name__ == "__main__":
    main()
