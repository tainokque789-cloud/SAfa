#!/usr/bin/env python3
"""preview_model.py — avaliação isolada do modelo (sem cidade/chão/partículas)."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import v2_geom as g, v2_scene as S
from v2_render import Cam, Raster, sample_env, build_env, smoothstep

W, H = 420, 700
alb, ro, me, em, kind = S.lut()
sc = S.build_all()
env = build_env()

def render(az, el, dist, target=(0, 0.95, 0.0), fov=34, lean=0.0, spin=0.0, name="v"):
    pos = (np.array(target) + dist * np.array([math.sin(az) * math.cos(el),
                                               math.sin(el), math.cos(az) * math.cos(el)]))
    cam = Cam(pos, target, fov, 0, W, H)
    rb = Raster(W, H)
    Rb = g.rotz(np.radians(lean))
    rb.draw(sc["body"], Rb, np.zeros(3), cam)
    for key, wz in (("wheel_f", 0.720), ("wheel_r", -0.730)):
        Rw = g.rotx(-spin)
        off = np.array([0.0, 0.323, wz])
        M = g.Mesh(sc[key].V @ Rw.T + off, sc[key].N @ Rw.T, sc[key].T, 0, sc[key].A)
        M.M = sc[key].M.copy()
        rb.draw(M, Rb, np.zeros(3), cam)
    hit = rb.iz > 1e-6
    iz = rb.iz
    z = np.where(hit, 1.0 / np.maximum(iz, 1e-9), 0.0)
    px = (np.arange(W) + 0.5)[None, :]; py = (np.arange(H) + 0.5)[:, None]
    Dx = (cam.right[0] * ((px - W * 0.5) / cam.f) + cam.up[0] * (-(py - H * 0.5) / cam.f) + cam.fwd[0])
    Dy = (cam.right[1] * ((px - W * 0.5) / cam.f) + cam.up[1] * (-(py - H * 0.5) / cam.f) + cam.fwd[1])
    Dz = (cam.right[2] * ((px - W * 0.5) / cam.f) + cam.up[2] * (-(py - H * 0.5) / cam.f) + cam.fwd[2])
    dirs = np.stack([Dx, Dy, Dz], -1).astype(np.float32)
    posw = cam.pos[None, None, :].astype(np.float32) + dirs * z[..., None]
    nrm = rb.nb; nl = np.linalg.norm(nrm, axis=-1, keepdims=True)
    nrm = np.where(nl > 1e-6, nrm / np.maximum(nl, 1e-6), 0).astype(np.float32)
    Vd = -dirs / (np.linalg.norm(dirs, axis=-1, keepdims=True) + 1e-9)
    flip = np.einsum('ijk,ijk->ij', nrm, Vd) < 0
    nrm = np.where(flip[..., None], -nrm, nrm)
    mid = np.clip(rb.mb.astype(int), 0, len(alb) - 1)
    a = alb[mid]; r = ro[mid]; m = me[mid]; e = em[mid]
    col = a * 0.35
    # 3 luzes de estúdio (key, fill, rim)
    for Lp, Lc, pw in (((1.8, 3.4, 2.6), (1.0, 0.95, 0.88), 9.0),
                       ((-3.0, 1.6, 1.2), (0.55, 0.72, 1.0), 4.0),
                       ((-1.2, 2.2, -3.4), (1.0, 0.62, 0.28), 7.0)):
        Lv = np.asarray(Lp, float)[None, None, :] - posw
        d2 = np.einsum('ijk,ijk->ij', Lv, Lv); L = Lv / np.sqrt(d2 + 1e-9)[..., None]
        ndl = np.clip(np.einsum('ijk,ijk->ij', nrm, L), 0, 1)
        Hh = L + Vd; Hh /= (np.linalg.norm(Hh, axis=-1, keepdims=True) + 1e-9)
        ndh = np.clip(np.einsum('ijk,ijk->ij', nrm, Hh), 0, 1)
        ndv = np.clip(np.einsum('ijk,ijk->ij', nrm, Vd), 0, 1)
        aa = np.maximum(r * r, 0.003) ** 2
        D = aa / (np.pi * ((ndh * ndh * (aa - 1) + 1) ** 2) + 1e-9)
        F0 = 0.04 * (1 - m[..., None]) + a * m[..., None]
        Fr = F0 + (1 - F0) * (1 - np.clip(np.einsum('ijk,ijk->ij', Vd, Hh), 0, 1)[..., None]) ** 5
        spec = np.minimum(D[..., None] * Fr / (4 * ndv[..., None] + 1e-3), 5.0)
        att = pw / (1 + d2 * 0.12)
        col = col + ((a * (1 - m[..., None]) / np.pi + spec) * (ndl * att)[..., None]) * np.asarray(Lc, np.float32)
    refl = dirs - 2 * np.einsum('ijk,ijk->ij', dirs, nrm)[..., None] * nrm
    col = col + sample_env(env, refl, r.astype(np.float32)) * (0.25 + 0.5 * (1 - r[..., None])) * (0.5 + 0.5 * m[..., None])
    kindp = kind[mid]
    col = col + e * (kindp == 1)[..., None]
    x = col * 1.0
    out = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    out = np.power(np.clip(out, 0, 1), 1 / 2.2)
    bg = np.array([0.10, 0.11, 0.13])
    out = np.where(hit[..., None], out, bg)
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(f"../trabalho/{name}.png")

if __name__ == "__main__":
    render(math.radians(52), math.radians(8), 3.4, name="m_34")
    render(math.radians(90), math.radians(4), 3.2, name="m_side")
    render(math.radians(20), math.radians(6), 3.2, target=(0, 1.35, 0.15), fov=26, name="m_helm")
    render(math.radians(75), math.radians(3), 2.0, target=(0, 0.42, 0.6), fov=30, name="m_wheel")
    print("previews ok")
