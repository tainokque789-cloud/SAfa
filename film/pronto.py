"""Personagem PRONTO (CesiumMan, CC-BY-4.0, 19 ossos) deformado em CPU pelo bpy.

O bpy avalia o esqueleto (assets/pronto_anim.npz) e este módulo desenha os vértices
deformados no rasterizador do repositório — sem GPU/GL em nenhuma etapa.
"""
import numpy as np
from PIL import Image
from .core import normalize

_CACHE = {}


def load(path="assets/pronto_anim.npz", tex="assets/human/soldier_vanguard_vanguard_diffuse_tga.png"):
    if path in _CACHE:
        return _CACHE[path]
    d = np.load(path)
    key_v = 'V_run' if 'V_run' in d.files else 'V'
    key_n = 'N_run' if 'N_run' in d.files else 'N'
    V = d[key_v].astype(np.float64)    # (F, N, 3) Y-up, pés em y=0
    N = d[key_n].astype(np.float64)
    IDLE = (d['V_idle'].astype(np.float64), d['N_idle'].astype(np.float64)) if 'V_idle' in d.files else None
    tris = d['tris'].astype(np.int32)
    uv = d['uv'].astype(np.float64)
    img = np.asarray(Image.open(tex).convert('RGB'), np.float32) / 255.0
    img = np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4).astype(np.float32)
    ch = dict(V=V, N=N, tris=tris, uv=uv, tex=img, th=img.shape[0], tw=img.shape[1],
              nframes=len(V), nverts=V.shape[1], idle=IDLE)
    _CACHE[path] = ch
    return ch


def rot_y(deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def deformed(ch, idx, R, t, lean=0.0, clip="run"):
    Vsrc, Nsrc = ch['V'], ch['N']
    if clip == "idle" and ch.get('idle') is not None:
        Vsrc, Nsrc = ch['idle']
    V = Vsrc[idx % len(Vsrc)] @ R.T
    N = Nsrc[idx % len(Nsrc)] @ R.T
    if lean:
        a = np.radians(lean); c, s = np.cos(a), np.sin(a)
        Rz = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])   # inclinação lateral
        piv = np.array([0.0, 0.95, 0.0])
        V = (V - piv) @ Rz.T + piv
        N = N @ Rz.T
    V = V + t
    return V, N


def palm(ch, idx, R, t, side=+1, clip="run"):
    """Ponto da palma: vértices do antebraço/mão do lado pedido."""
    Vsrc = ch['V'] if clip == 'run' else (ch['idle'][0] if ch.get('idle') else ch['V'])
    V = Vsrc[idx % len(Vsrc)] @ R.T + t
    y0, y1 = 0.62, 1.02
    m = (V[:, 1] > y0) & (V[:, 1] < y1)
    xs = V[m, 0]
    sel = m & (V[:, 0] * side > (xs.max() if side > 0 else xs.min()) * 0.55)
    if not sel.any():
        sel = m
    return V[sel].mean(axis=0)


def foot_y(ch, idx, R, t):
    V = ch['V'][idx % ch['nframes']] @ R.T + t
    return float(V[:, 1].min())


# ------------------------------------------------------------------ raster
def _raster_uv(S, tris, N, uv, W, H):
    depth = np.full((H, W), np.inf, np.float32)
    NG = np.zeros((H, W, 3), np.float32)
    UVB = np.zeros((H, W, 2), np.float32)
    sx, sy, sz = S[:, 0], S[:, 1], S[:, 2]
    for i in range(len(tris)):
        a, b, c = tris[i]
        x0, y0, z0 = sx[a], sy[a], sz[a]
        x1, y1, z1 = sx[b], sy[b], sz[b]
        x2, y2, z2 = sx[c], sy[c], sz[c]
        if z0 <= 0.02 or z1 <= 0.02 or z2 <= 0.02:
            continue
        if min(x0, x1, x2) > W or max(x0, x1, x2) < 0 or min(y0, y1, y2) > H or max(y0, y1, y2) < 0:
            continue
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if area >= -1e-9:
            continue                      # costas (mesmo winding do motor atual)
        minx = max(int(min(x0, x1, x2)), 0); maxx = min(int(max(x0, x1, x2)) + 1, W - 1)
        miny = max(int(min(y0, y1, y2)), 0); maxy = min(int(max(y0, y1, y2)) + 1, H - 1)
        if minx > maxx or miny > maxy:
            continue
        inv = 1.0 / area
        px = (np.arange(minx, maxx + 1, dtype=np.float64) + 0.5)[None, :] - x0
        py = (np.arange(miny, maxy + 1, dtype=np.float64) + 0.5)[:, None] - y0
        w1 = (px * (y2 - y0) - py * (x2 - x0)) * inv
        w2 = (py * (x1 - x0) - px * (y1 - y0)) * inv
        w0 = 1.0 - w1 - w2
        m = (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7)
        if not m.any():
            continue
        iz = w0 / z0 + w1 / z1 + w2 / z2
        z = 1.0 / np.maximum(iz, 1e-9)
        sub = depth[miny:maxy + 1, minx:maxx + 1]
        m &= z < sub
        if not m.any():
            continue
        sub[m] = z[m]
        iw = (1.0 / iz)[..., None]
        w0z = (w0 / z0)[..., None]; w1z = (w1 / z1)[..., None]; w2z = (w2 / z2)[..., None]
        nn = (w0z * N[a] + w1z * N[b] + w2z * N[c]) * iw
        NG[miny:maxy + 1, minx:maxx + 1][m] = nn[m]
        uu = (w0z * uv[a] + w1z * uv[b] + w2z * uv[c]) * iw
        UVB[miny:maxy + 1, minx:maxx + 1][m] = uu[m]
    return depth, NG, UVB


def sample(tex, u, v):
    th, tw = tex.shape[0], tex.shape[1]
    x = np.clip(u % 1.0, 0, 0.999999) * (tw - 1)
    y = np.clip((1.0 - (v % 1.0)), 0, 0.999999) * (th - 1)
    x0 = x.astype(np.int32); y0 = y.astype(np.int32)
    x1 = np.minimum(x0 + 1, tw - 1); y1 = np.minimum(y0 + 1, th - 1)
    fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    c00 = tex[y0, x0]; c10 = tex[y0, x1]; c01 = tex[y1, x0]; c11 = tex[y1, x1]
    return (c00 * (1 - fx) * (1 - fy) + c10 * fx * (1 - fy) +
            c01 * (1 - fx) * fy + c11 * fx * fy)


def render(ch, idx, R, t, cam, W, H, LS, lean=0.0, clip="run"):
    V, N = deformed(ch, idx, R, t, lean, clip=clip)
    S = cam.project(V)
    depth, NG, UVB = _raster_uv(S, ch['tris'], N, ch['uv'], W, H)
    alpha = np.isfinite(depth)
    rgb = np.zeros((H, W, 3), np.float32)
    if not alpha.any():
        return rgb, np.zeros((H, W), np.float32), depth
    iy, ix = np.nonzero(alpha)
    n = normalize(NG[iy, ix]).astype(np.float32)
    base = sample(ch['tex'], UVB[iy, ix, 0], UVB[iy, ix, 1]).astype(np.float32)
    # luz calibrada para albedo de textura (o motor antigo usava albedo escuro)
    K = 0.26
    col = base * (LS['amb'][None, :] * 1.15)
    for L in LS['lights']:
        d = np.asarray(L['dir'], np.float32); d /= (np.linalg.norm(d) + 1e-9)
        nd = np.clip(-(n @ d), 0, 1)[:, None]
        if L.get('rim'):
            fres = (1.0 - np.clip((n @ np.array([0, 0, 1.0], np.float32)), 0, 1))[:, None] ** 2.2
            col += base * (np.asarray(L['col'], np.float32)[None, :] * K) * nd * (0.35 + 1.5 * fres)
        else:
            col += base * (np.asarray(L['col'], np.float32)[None, :] * K) * nd
    if LS.get('flash', 0) > 0:
        col += LS['flash'] * base * 0.35
    rgb[iy, ix] = col
    return rgb, alpha.astype(np.float32), depth


def support_offset(ch, idx, clip="run"):
    """Extração de movimento-raiz: z do pé de apoio (o mais baixo) no ciclo."""
    Vsrc = ch['V'] if clip == "run" else (ch['idle'][0] if ch.get('idle') else ch['V'])
    V = Vsrc[idx % len(Vsrc)]
    y = V[:, 1]
    lo = y < (y.min() + 0.06)
    if not lo.any():
        return 0.0
    return float(V[lo, 2].mean())


def render_shadow_pronto(ch, idx, R, t, cam, W, H, light_dir, ground=0.0, spread=1.0, clip="run"):
    from .render import _fill_tris
    V, _ = deformed(ch, idx, R, t, clip=clip)
    ld = normalize(np.asarray(light_dir, float))
    k = (V[:, 1] - ground) / max(ld[1], 1e-3)
    Pf = V - ld[None, :] * np.maximum(k, 0)[:, None]
    Pf[:, 1] = ground + 0.001
    S = cam.project(Pf)
    S2 = S.copy()
    S2[:, 0] = cam.cx + (S[:, 0] - cam.cx) * spread
    S2[:, 1] = cam.cy + (S[:, 1] - cam.cy) * spread
    im = np.zeros((H, W), np.float32)
    _fill_tris(im, S2[:, :2], ch['tris'])
    return im
