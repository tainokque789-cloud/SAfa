"""Passe de personagem em resolução cheia: skinning -> projeção -> g-buffer ->
sombreamento com contorno âmbar e base azul-ardósia. Também a sombra projetada.
"""
import numpy as np
from .core import Camera, box_blur, normalize
from .char import skin, MAT

# cores base em linear
COLORS = {
    MAT['skin']:      (0.330, 0.215, 0.152),
    MAT['hair']:      (0.075, 0.045, 0.028),
    MAT['jacket']:    (0.088, 0.093, 0.105),
    MAT['zipper']:    (0.220, 0.225, 0.240),
    MAT['pants']:     (0.038, 0.038, 0.044),
    MAT['boot']:      (0.045, 0.040, 0.034),
    MAT['eye_white']: (0.560, 0.545, 0.520),
    MAT['iris']:      (0.105, 0.055, 0.024),
    MAT['mouth']:     (0.150, 0.062, 0.055),
    MAT['brow']:      (0.036, 0.026, 0.020),
    MAT['glass']:     (0.30, 0.34, 0.36),
    MAT['metal']:     (0.18, 0.19, 0.21),
    MAT['glow']:      (0.9, 0.7, 0.3),
    MAT['teeth']:     (0.55, 0.53, 0.50),
    MAT['cuff']:      (0.062, 0.065, 0.075),
    MAT['face']:      (0.330, 0.215, 0.152),
}
ROUGH = {MAT['skin']: 0.55, MAT['hair']: 0.5, MAT['jacket']: 0.42, MAT['zipper']: 0.25,
         MAT['pants']: 0.75, MAT['boot']: 0.6, MAT['eye_white']: 0.12, MAT['iris']: 0.10,
         MAT['mouth']: 0.45, MAT['brow']: 0.6, MAT['cuff']: 0.5}


def _ss(a, b, x):
    x = np.clip((x - a) / (b - a + 1e-9), 0, 1)
    return x * x * (3 - 2 * x)


def _ell(x, y, cx, cy, rx, ry, soft=0.0016):
    d = np.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
    return 1.0 - _ss(1.0 - soft / rx, 1.0 + soft / rx, d)


def face_paint(x, y, base):
    """Pinta olhos, sobrancelhas, nariz e boca em coordenadas de repouso.

    x,y: coordenadas locais da cabeça (m). base: cor de pele (N,3) -> retorna
    cor pintada e um mapa especular extra.
    """
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    col = base.copy()
    spec = np.zeros(len(x), dtype=np.float32)

    def blend(mask, rgb):
        m = np.asarray(mask, np.float32)[:, None]
        col[:] = col * (1 - m) + np.asarray(rgb, np.float32)[None, :] * m

    for s_ in (-1.0, 1.0):
        cx, cy = s_ * 0.0385, 1.6640
        # sombra da órbita
        orb = _ell(x, y, cx, cy + 0.001, 0.026, 0.020, 0.006) * 0.45
        col *= (1 - orb[:, None] * np.array([1.0, 0.85, 0.8]))
        sclera = _ell(x, y, cx, cy, 0.0158, 0.0128, 0.0012)
        blend(sclera, (0.760, 0.740, 0.715))
        # íris (castanho-claro) e pupila
        iris = _ell(x, y, cx, cy - 0.0006, 0.0072, 0.0072, 0.0008)
        blend(iris * sclera, (0.235, 0.125, 0.055))
        pup = _ell(x, y, cx, cy - 0.0006, 0.0031, 0.0031, 0.0007)
        blend(pup * sclera, (0.014, 0.012, 0.012))
        # catchlight
        catch = _ell(x, y, cx - 0.0022 * s_, cy + 0.0026, 0.0019, 0.0019, 0.0006)
        blend(catch * sclera, (1.9, 1.9, 1.9))
        spec += catch * sclera * 1.2
        # pálpebra superior grossa + cílios
        lid = np.clip(_ss(cy + 0.0105, cy + 0.0135, y), 0, 1) * _ell(x, y, cx, cy + 0.0115, 0.0172, 0.0055, 0.0018)
        blend(lid, (0.045, 0.028, 0.022))
        # pálpebra inferior
        low = _ell(x, y, cx, cy - 0.0140, 0.0150, 0.0035, 0.0015) * 0.75
        blend(low, (0.300, 0.190, 0.145))
        # sobrancelha inclinada
        br = _ell(x, y, cx * 1.02, 1.7025 + 0.004 * s_ * (x * s_ - cx * s_), 0.0215, 0.0038, 0.0014)
        blend(br * 0.92, (0.048, 0.030, 0.022))
    # nariz: sombra lateral + narinas
    nsh = _ell(x, y, -0.0075, 1.637, 0.0065, 0.016, 0.004) + _ell(x, y, 0.0075, 1.637, 0.0065, 0.016, 0.004)
    col *= (1 - np.clip(nsh, 0, 1)[:, None] * 0.35)
    nost = _ell(x, y, -0.0092, 1.6195, 0.0034, 0.0022, 0.0009) + _ell(x, y, 0.0092, 1.6195, 0.0034, 0.0022, 0.0009)
    blend(np.clip(nost, 0, 1) * 0.8, (0.075, 0.045, 0.038))
    # boca: linha + lábio inferior
    lip = _ell(x, y, 0.0, 1.5918, 0.0215, 0.0026, 0.0014)
    blend(lip * 0.95, (0.135, 0.052, 0.048))
    lowlip = _ell(x, y, 0.0, 1.5845, 0.0175, 0.0042, 0.0020)
    blend(lowlip * 0.55, (0.360, 0.165, 0.140))
    # sombra sob o lábio e nos cantos
    col *= (1 - (_ell(x, y, 0, 1.5785, 0.020, 0.0035, 0.002) * 0.28)[:, None])
    return col, spec


def light_setup(kind='alley', amber=1.0, top=0.0, gold=0.0, gold_pos=None, flash=0.0,
                fill=1.0, ambient=1.0, ring=0.0):
    L = []
    # contorno âmbar vindo da esquerda/atrás
    L.append(dict(dir=np.array([-0.78, 0.34, -0.52]), col=np.array([1.00, 0.52, 0.20]) * (2.1 * amber),
                  rim=True))
    # preenchimento azul-ardósia (direita/trás)
    L.append(dict(dir=np.array([0.80, 0.22, -0.55]), col=np.array([0.30, 0.44, 0.72]) * (0.95 * fill),
                  rim=True))
    # luz de topo azul-esverdeada
    if top > 0:
        L.append(dict(dir=np.array([0.12, 1.0, 0.10]), col=np.array([0.30, 0.78, 0.78]) * (1.55 * top),
                      rim=False))
    if ring > 0:
        # contraluz branca do anel (recorte duro)
        L.append(dict(dir=np.array([0.0, 0.05, -1.0]), col=np.array([0.95, 0.97, 1.0]) * (2.2 * ring),
                      rim=True))
    # frontal fraca (leitura do rosto)
    L.append(dict(dir=np.array([-0.25, 0.30, 0.92]), col=np.array([0.42, 0.50, 0.66]) * (0.55 * fill),
                  rim=False))
    return dict(lights=L, amb=np.array([0.115, 0.145, 0.215]) * 1.5 * ambient,
                gold=gold, gold_pos=gold_pos, flash=flash)


def render_character(ch, pose, cam, W, H, LS, cull=True, extra_emis=None):
    if LS.get('head_inv') is None:
        LS = dict(LS)
        LS['head_inv'] = np.linalg.inv(pose.bone_matrix('head'))
    V, N = skin(ch, pose)
    S = cam.project(V)
    Vv = cam.to_view(V)
    depth, NG, MID = _raster(S, ch.tris, N, ch.mat, W, H, cull)
    alpha = np.isfinite(depth)
    if not alpha.any():
        return np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32), depth

    rgb = np.zeros((H, W, 3), dtype=np.float32)
    idx = np.where(alpha)
    n = normalize(NG[idx]).astype(np.float32)
    mid = MID[idx]

    base = np.zeros((len(idx[0]), 3), dtype=np.float32)
    for k, c in COLORS.items():
        m = mid == k
        if m.any():
            base[m] = c
    rough = np.full(len(idx[0]), 0.55, dtype=np.float32)
    for k, rv in ROUGH.items():
        m = mid == k
        if m.any():
            rough[m] = rv

    # direção de visão
    xs = (np.arange(W, dtype=np.float32)[None, :] + 0.5)
    ys = (np.arange(H, dtype=np.float32)[:, None] + 0.5)
    zb = depth[idx]
    vx = (xs - cam.cx) / cam.f
    vy = -(ys - cam.cy) / cam.f
    dx = np.broadcast_to(vx, (H, W))[idx]
    dy = np.broadcast_to(vy, (H, W))[idx]
    view_dir = normalize(np.stack([dx, dy, np.ones_like(dx)], axis=1) @ cam.view[:3, :3])
    # dois lados: normal sempre apontando para a câmera
    flip = np.sum(n * view_dir, axis=1) > 0
    n[flip] *= -1

    # posição em mundo (para poça/luz pontual)
    Pw = np.stack([dx * zb, dy * zb, zb], axis=1) @ cam.view[:3, :3] + cam.eye

    # pintura do rosto ANTES da iluminação (material 'face'), em espaço de repouso
    espec = np.zeros(len(idx[0]), dtype=np.float32)
    if LS.get('head_inv') is not None:
        mf = mid == MAT['face']
        if mf.any():
            Mi = LS['head_inv']
            pr = Pw[mf] @ Mi[:3, :3].T + Mi[:3, 3]
            painted, espec[mf] = face_paint(pr[:, 0], pr[:, 1], base[mf])
            fade = np.clip((np.abs(n[mf, 2]) - 0.18) / 0.42, 0, 1)[:, None]
            base[mf] = base[mf] * (1 - fade) + painted * fade
            espec[mf] *= fade[:, 0]

    lit = np.zeros_like(base)
    spec = np.zeros_like(base)
    shade = np.clip(n[:, 1] * 0.5 + 0.5, 0, 1)  # oclusão fake vertical
    ao = (0.55 + 0.45 * np.clip(Pw[:, 1] / 1.7, 0, 1))[:, None]
    lit += base * (LS['amb'] * ao) * (0.4 + 0.8 * shade[:, None])
    for L in LS['lights']:
        ld = normalize(L['dir'])
        ndl = np.clip(np.sum(n * ld, axis=1), 0, 1)
        if L.get('rim'):
            fres = np.clip(1.0 - np.abs(np.sum(n * view_dir, axis=1)), 0, 1) ** 2.2
            ndl = ndl * 0.35 + fres * 1.25
        lit += base * L['col'] * ndl[:, None]
    # luz pontual dourada (esfera rachada)
    if LS.get('gold', 0) > 0 and LS.get('gold_pos') is not None:
        d = np.asarray(LS['gold_pos'], float) - Pw
        r2 = np.sum(d * d, axis=1) + 0.02
        ndl = np.clip(np.sum(n * normalize(d), axis=1), 0, 1) / r2
        lit += base * np.array([1.0, 0.72, 0.28]) * (ndl * LS['gold'] * 0.9)[:, None]
    # flash de faíscas
    if LS.get('flash', 0) > 0:
        lit += base * np.array([1.0, 0.85, 0.55]) * LS['flash'] * 0.5
    # especular
    for L in LS['lights']:
        ld = normalize(L['dir'])
        hv = normalize(ld[None, :] + view_dir)
        ndh = np.clip(np.sum(n * hv, axis=1), 0, 1)
        pw = 2.0 / np.maximum(0.06, (1.0 - rough) ** 2 + 0.06)
        spec += L['col'] * (ndh ** pw * (1.0 - rough) * 1.6)[:, None]
    # brilho dos olhos (catchlight) para leitura no close
    eye = (mid == MAT['eye_white']) | (mid == MAT['iris'])
    if eye.any():
        hl = np.array([0.62, 0.70, 0.85])
        lit[eye] += hl * 0.5
    spec += espec[:, None] * np.array([0.55, 0.55, 0.60], np.float32)
    out = lit * 0.9 + spec
    rgb[idx] = out
    return rgb, alpha.astype(np.float32), depth


def _raster(S, tris, N, mats, W, H, cull):
    import numpy as np
    depth = np.full((H, W), np.inf, dtype=np.float32)
    NG = np.zeros((H, W, 3), dtype=np.float32)
    MID = np.zeros((H, W), dtype=np.int16)
    sx, sy, sz = S[:, 0], S[:, 1], S[:, 2]
    nx, ny, nz = N[:, 0], N[:, 1], N[:, 2]
    inf = np.inf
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
            # face traseira (winding do mesh é anti-horário em tela)
            if cull:
                continue
            x1, x2 = x2, x1
            y1, y2 = y2, y1
            z1, z2 = z2, z1
            b, c = c, b
            area = -area
            if area < 1e-9:
                continue
        minx = max(int(min(x0, x1, x2)), 0)
        maxx = min(int(max(x0, x1, x2)) + 1, W - 1)
        miny = max(int(min(y0, y1, y2)), 0)
        maxy = min(int(max(y0, y1, y2)) + 1, H - 1)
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
        subn = NG[miny:maxy + 1, minx:maxx + 1]
        w0z = (w0 / z0)[..., None]
        w1z = (w1 / z1)[..., None]
        w2z = (w2 / z2)[..., None]
        inv_z = (1.0 / iz)[..., None]
        nn = (w0z * np.array([nx[a], ny[a], nz[a]]) + w1z * np.array([nx[b], ny[b], nz[b]]) +
              w2z * np.array([nx[c], ny[c], nz[c]])) * inv_z
        subn[m] = nn[m]
        MID[miny:maxy + 1, minx:maxx + 1][m] = mats[i]
    return depth, NG, MID


def render_shadow(ch, pose, cam, W, H, light_dir, ground=0.0, spread=1.0):
    """Silhueta achatada no chão (projeção paralela) para sombra de contato."""
    V, _ = skin(ch, pose)
    ld = normalize(np.asarray(light_dir, float))
    t = (V[:, 1] - ground) / max(ld[1], 1e-3)
    Pf = V - ld[None, :] * np.maximum(t, 0)[:, None]
    Pf[:, 1] = ground + 0.001
    S = cam.project(Pf)
    S2 = S.copy()
    S2[:, 0] = cam.cx + (S[:, 0] - cam.cx) * spread
    S2[:, 1] = cam.cy + (S[:, 1] - cam.cy) * spread
    im = np.zeros((H, W), dtype=np.float32)
    _fill_tris(im, S2[:, :2], ch.tris)
    return im


def _fill_tris(im, S, tris):
    W = im.shape[1]
    H = im.shape[0]
    for i in range(len(tris)):
        a, b, c = tris[i]
        x0, y0 = S[a]; x1, y1 = S[b]; x2, y2 = S[c]
        minx = max(int(min(x0, x1, x2)), 0)
        maxx = min(int(max(x0, x1, x2)) + 1, W - 1)
        miny = max(int(min(y0, y1, y2)), 0)
        maxy = min(int(max(y0, y1, y2)) + 1, H - 1)
        if minx > maxx or miny > maxy:
            continue
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        inv = 1.0 / area
        px = (np.arange(minx, maxx + 1, dtype=np.float64) + 0.5)[None, :] - x0
        py = (np.arange(miny, maxy + 1, dtype=np.float64) + 0.5)[:, None] - y0
        w1 = (px * (y2 - y0) - py * (x2 - x0)) * inv
        w2 = (py * (x1 - x0) - px * (y1 - y0)) * inv
        w0 = 1.0 - w1 - w2
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if m.any():
            im[miny:maxy + 1, minx:maxx + 1][m] = 1.0
