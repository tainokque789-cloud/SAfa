"""Camadas de FX: esfera de vidro fosco, trinca dourada, faíscas e anel branco.

Renderizados separadamente do personagem (como pede a estratégia de camadas) e
compostos por cima com teste de profundidade.
"""
import numpy as np
from .core import normalize, Camera
from .render import _raster
from .char import ellipsoid

GOLD = np.array([1.00, 0.62, 0.16], dtype=np.float32)


def render_mesh(cam, V, N, tris, W, H, shade_fn, depth=None, cull=True):
    S = cam.project(V)
    d, NG, MID = _raster(S, tris, N, np.zeros(len(tris), dtype=np.int32), W, H, cull)
    alpha = np.isfinite(d)
    if depth is not None:
        alpha &= d < depth
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    if alpha.any():
        idx = np.where(alpha)
        n = normalize(NG[idx])
        xs = (np.arange(W, dtype=np.float32)[None, :] + 0.5)
        ys = (np.arange(H, dtype=np.float32)[:, None] + 0.5)
        vx = (xs - cam.cx) / cam.f
        vy = -(ys - cam.cy) / cam.f
        dx = np.broadcast_to(vx, (H, W))[idx]
        dy = np.broadcast_to(vy, (H, W))[idx]
        view_dir = normalize(np.stack([dx, dy, np.ones_like(dx)], axis=1) @ cam.view[:3, :3])
        flip = np.sum(n * view_dir, axis=1) > 0
        n[flip] *= -1
        rgb[idx] = shade_fn(n, view_dir, d[idx], MID[idx])
    return rgb, alpha.astype(np.float32), d


# ------------------------------------------------------------------ esfera
def make_sphere(center, r, nu=26, nv=18):
    V, F, N = ellipsoid((0, 0, 0), (r, r, r), nu, nv)
    return V + np.asarray(center, float), F, N


def glass_shade(frost=0.55, glow=0.0, key=np.array([1.0, 0.55, 0.22])):
    def f(n, v, z, mid):
        fres = np.clip(1.0 + np.sum(n * v, axis=1), 0, 1) ** 2.0
        ndl = np.clip(np.sum(n * normalize(np.array([-0.7, 0.5, -0.5])), axis=1), 0, 1)
        base = np.array([0.30, 0.34, 0.40]) * (0.35 + 0.65 * ndl)[:, None]
        base = base * (1 - frost) + np.array([0.42, 0.45, 0.50]) * frost * (0.5 + 0.5 * ndl)[:, None]
        col = base + GLOW(n, v, glow)
        col += (fres ** 1.4)[:, None] * (np.array([0.55, 0.68, 0.95]) * 0.9 +
                                         key[None, :] * 0.6)
        return col
    return f


def GLOW(n, v, glow):
    if glow <= 0:
        return 0.0
    inner = np.clip(1.0 + np.sum(n * v, axis=1), 0, 1) ** 1.3
    return (inner * glow * 2.2)[:, None] * np.array([1.0, 0.68, 0.25])


def crack_ribbons(center, r, progress, seed=3, nlines=7):
    """Trinca dourada: polilinhas na superfície da esfera (fitas emissivas)."""
    rng = np.random.default_rng(seed)
    V = []
    for k in range(nlines):
        # direção inicial aleatória (a partir de um ponto de toque)
        th = rng.uniform(0, 2 * np.pi)
        phi = rng.uniform(0.5, 1.4)
        d = np.array([np.sin(phi) * np.cos(th), np.cos(phi), np.sin(phi) * np.sin(th)])
        p = d * r
        segs = rng.integers(3, 6)
        for s in range(segs):
            step = d * (r * 0.22) + rng.normal(0, r * 0.09, 3)
            step = step - d * np.dot(step, d)
            d = normalize(normalize(p) * 0.6 + normalize(step) * 0.6)
            p2 = normalize(p + d * r * 0.25) * r
            if (s / segs) < progress:
                V.append((p.copy(), p2.copy(), rng.uniform(0.25, 1.0) * progress))
            p = p2
    return V


def draw_radial_sprites(img, cam, pts, colors, radii, depth=None, dbuf=None):
    """Pontos luminosos aditivos (faíscas / brilhos)."""
    H, W = img.shape[:2]
    if len(pts) == 0:
        return img
    S = cam.project(np.asarray(pts, float))
    for i in range(len(S)):
        x, y, z = S[i]
        if z <= 0.05:
            continue
        r = radii[i]
        rad = max(1, int(r * cam.f / max(z, 0.1)))
        x0, x1 = int(x) - rad, int(x) + rad + 1
        y0, y1 = int(y) - rad, int(y) + rad + 1
        if x1 < 0 or x0 >= W or y1 < 0 or y0 >= H:
            continue
        x0, x1 = max(x0, 0), min(x1, W)
        y0, y1 = max(y0, 0), min(y1, H)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = np.sqrt((xx - x) ** 2 + (yy - y) ** 2) / max(rad, 1)
        f = np.clip(1 - d, 0, 1) ** 2.2
        img[y0:y1, x0:x1] += f[..., None] * np.asarray(colors[i], dtype=np.float32)
    return img


def draw_crack(img, cam, ribbons, center, r, radius_px_scale=1.5):
    """Desenha a trinca como fitas brilhantes projetadas (com anti-serrilhado)."""
    H, W = img.shape[:2]
    c = np.asarray(center, float)
    for (p0, p1, wgt) in ribbons:
        a = c + p0 * 1.001
        b = c + p1 * 1.001
        S = cam.project(np.stack([a, b]))
        if (S[:, 2] <= 0.05).any():
            continue
        x0, y0 = S[0, 0], S[0, 1]
        x1, y1 = S[1, 0], S[1, 1]
        L = max(abs(x1 - x0), abs(y1 - y0), 1.0)
        n = int(min(max(L, 2), 900))
        ts = np.linspace(0, 1, n)
        xs = x0 + (x1 - x0) * ts
        ys = y0 + (y1 - y0) * ts
        zs = S[0, 2] + (S[1, 2] - S[0, 2]) * ts
        rad = np.clip(radius_px_scale * cam.f / np.maximum(zs, 0.1) * 0.0016, 0.8, 3.0)
        col = GOLD * (1.2 + 2.2 * wgt)
        _stamp_line(img, xs, ys, rad, col, H, W)
    return img


def _stamp_line(img, xs, ys, rad, col, H, W):
    for i in range(len(xs)):
        x, y, r = xs[i], ys[i], rad[i]
        x0, x1 = int(x - r) - 1, int(x + r) + 2
        y0, y1 = int(y - r) - 1, int(y + r) + 2
        if x1 < 0 or x0 >= W or y1 < 0 or y0 >= H:
            continue
        x0, x1 = max(x0, 0), min(x1, W)
        y0, y1 = max(y0, 0), min(y1, H)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = np.sqrt((xx - x) ** 2 + (yy - y) ** 2)
        f = np.clip(1.0 - d / max(r, 0.6), 0, 1) ** 1.5
        img[y0:y1, x0:x1] += f[..., None] * col


def spark_burst(n, center, rng, spread=0.35, speed=1.0):
    """Posições/velocidades de faíscas curtas a partir do ponto de impacto."""
    dirs = normalize(rng.normal(0, 1, (n, 3)) + np.array([0, 0.35, 1.0]))
    v = dirs * rng.uniform(0.6, 2.4, (n, 1)) * speed
    return np.asarray(center, float), v


def spark_pos(p0, v, t, g=4.2):
    return p0 + v * t - np.array([0, 0.5 * g, 0]) * (t * t)
