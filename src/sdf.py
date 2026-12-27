"""SDF + Surface Nets: gera MALHA CONTINUA (sem aneis de junta) a partir de
primitivas suaves — o equivalente, sem Blender, de Skin Modifier + Subdivision.

- `capsule`, `cone_capsule`, `ellipsoid`, `box_round` devolvem funcoes f(P)->dist
- `smin` faz uniao suave (k em metros) = junta arredondada continua
- `surface_nets(f, lo, hi, cell)` extrai a superficie com normais do gradiente
  (smooth shading real, sem facetas de capsula)
"""
import numpy as np


# ------------------------------------------------------------------ primitivas
def sphere(center, radius):
    c = np.asarray(center, dtype=np.float64)
    r = np.asarray(radius, dtype=np.float64)

    def f(P):
        q = (P - c) / r
        return (np.sqrt((q * q).sum(-1)) - 1.0) * float(np.min(r))
    return f


def ellipsoid(center, radii):
    c = np.asarray(center, dtype=np.float64)
    r = np.asarray(radii, dtype=np.float64)

    def f(P):
        q = (P - c) / r
        return (np.sqrt((q * q).sum(-1)) - 1.0) * float(np.min(r))
    return f


def capsule(p0, p1, r0, r1=None):
    """Capsula/cone-capsula (raio interpolado ao longo do eixo)."""
    a = np.asarray(p0, dtype=np.float64)
    b = np.asarray(p1, dtype=np.float64)
    if r1 is None:
        r1 = r0
    ab = b - a
    L2 = float(ab @ ab) + 1e-12

    def f(P):
        ap = P - a
        t = np.clip((ap @ ab) / L2, 0.0, 1.0)
        d = ap - t[..., None] * ab
        r = r0 + (r1 - r0) * t
        return np.sqrt((d * d).sum(-1)) - r
    return f


def box_round(center, half, radius=0.02):
    c = np.asarray(center, dtype=np.float64)
    h = np.asarray(half, dtype=np.float64) - radius

    def f(P):
        q = np.abs(P - c) - h
        out = np.sqrt((np.maximum(q, 0.0) ** 2).sum(-1))
        inside = np.minimum(q.max(-1), 0.0)
        return out + inside - radius
    return f


def smin(a, b, k):
    """Uniao suave polinomial: junta arredondada, sem anel visivel."""
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1 - h) + a * h - k * h * (1 - h)


def sunion(fs, k):
    def f(P):
        d = fs[0](P)
        for g in fs[1:]:
            d = smin(d, g(P), k)
        return d
    return f


def smax(a, b, k):
    """Intersecao suave (equivalente a -smin(-a,-b))."""
    if k <= 0:
        return np.maximum(a, b)
    h = np.clip(0.5 - 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1 - h) + a * h + k * h * (1 - h)


def ssub(a, b, k=0.01):
    """Diferenca suave: a menos b (smax, nao smin — smin fazia o oposto)."""
    def f(P):
        return smax(a(P), -(b(P)), k)
    return f


# --------------------------------------------------------------- surface nets
def surface_nets(fn, lo, hi, cell, max_verts=400000):
    """Extrai a superficie de nivel 0 (malha fechada, quads -> 2 triangulos)."""
    lo = np.asarray(lo, dtype=np.float64)
    hi = np.asarray(hi, dtype=np.float64)
    n = np.ceil((hi - lo) / cell).astype(int) + 1
    xs = lo[0] + np.arange(n[0]) * cell
    ys = lo[1] + np.arange(n[1]) * cell
    zs = lo[2] + np.arange(n[2]) * cell
    G = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), axis=-1)
    F = fn(G)

    # ---- vertices: um por celula ativa (media das interseccoes das arestas)
    inside = F < 0.0
    active = np.zeros((n[0] - 1, n[1] - 1, n[2] - 1), dtype=bool)
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                active |= inside[dx:n[0] - 1 + dx, dy:n[1] - 1 + dy, dz:n[2] - 1 + dz] != inside[0:n[0] - 1, 0:n[1] - 1, 0:n[2] - 1]
    cell_idx = np.argwhere(active)
    nv = len(cell_idx)
    if nv == 0 or nv > max_verts:
        raise RuntimeError(f"surface_nets: {nv} celulas ativas (limite {max_verts})")
    vid = -np.ones(active.shape, dtype=np.int64)
    vid[active] = np.arange(nv)

    acc = np.zeros((nv, 3))
    cnt = np.zeros(nv)
    # arestas ao longo de cada eixo do grid
    for axis in range(3):
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[axis] = slice(0, n[axis] - 1)
        sl1[axis] = slice(1, n[axis])
        f0 = F[tuple(sl0)]
        f1 = F[tuple(sl1)]
        cross = (f0 < 0) != (f1 < 0)
        if not cross.any():
            continue
        idx = np.argwhere(cross)                      # pontos inicial da aresta
        t = f0[cross] / (f0[cross] - f1[cross])
        p0 = G[tuple(sl0)][cross]
        pt = p0.copy()
        pt[:, axis] += t * cell
        # 4 celulas em volta da aresta
        offs = []
        for a in (-1, 0):
            for b in (-1, 0):
                o = [0, 0, 0]
                o[(axis + 1) % 3] = a
                o[(axis + 2) % 3] = b
                offs.append(o)
        for o in offs:
            ci = idx + np.array(o)
            ok = np.all((ci >= 0) & (ci < np.array(active.shape)), axis=1)
            c2 = ci[ok]
            ids = vid[c2[:, 0], c2[:, 1], c2[:, 2]]
            ok2 = ids >= 0
            np.add.at(acc, ids[ok2], pt[ok][ok2])
            np.add.at(cnt, ids[ok2], 1.0)
    cnt[cnt == 0] = 1.0
    V = acc / cnt[:, None]

    # ---- faces: uma quad por aresta com troca de sinal
    quads = []
    for axis in range(3):
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[axis] = slice(0, n[axis] - 1)
        sl1[axis] = slice(1, n[axis])
        f0 = F[tuple(sl0)]
        f1 = F[tuple(sl1)]
        cross = (f0 < 0) != (f1 < 0)
        if not cross.any():
            continue
        idx = np.argwhere(cross)
        flip = (f0[cross] < 0)                     # dentro -> fora
        a1 = (axis + 1) % 3
        a2 = (axis + 2) % 3
        q = []
        for (d1, d2) in ((0, 0), (1, 0), (1, 1), (0, 1)):
            ci = idx.copy()
            ci[:, a1] += d1 - 1
            ci[:, a2] += d2 - 1
            ok = np.all((ci >= 0) & (ci < np.array(active.shape)), axis=1)
            ci = np.clip(ci, 0, np.array(active.shape) - 1)
            q.append(vid[ci[:, 0], ci[:, 1], ci[:, 2]])
        q = np.stack(q, axis=1)
        good = (q >= 0).all(axis=1)
        q = q[good]
        fl = flip[good]
        # ordem inversa quando a aresta vai de fora para dentro
        q[fl] = q[fl][:, ::-1]
        quads.append(q)
    quads = np.concatenate(quads) if quads else np.zeros((0, 4), np.int64)
    tris = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])

    # ---- normais analiticas (gradiente central do SDF) = smooth shading
    e = cell * 0.5
    N = np.stack([
        fn(V + np.array([e, 0, 0])) - fn(V - np.array([e, 0, 0])),
        fn(V + np.array([0, e, 0])) - fn(V - np.array([0, e, 0])),
        fn(V + np.array([0, 0, e])) - fn(V - np.array([0, 0, e]))], axis=1)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    return V, N, tris.astype(np.int64)
