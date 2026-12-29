"""Personagem: malha procedural rigada, skinning rígido por peça + IK de 2 ossos.

Princípios (para não haver esticamento automático de braços/pernas):
  * cada osso tem uma matriz de pose RÍGIDA (rotação + translação, sem escala);
  * segmentos vizinhos se sobrepõem com juntas esféricas -> sem fendas;
  * comprimento de braço/perna é constante por construção (IK resolve ângulos,
    nunca escala).
"""
import numpy as np
from .core import T, Rx, Ry, Rz, basis_from_dir, xform, normalize

# ------------------------------------------------------------------ materiais
MAT = {
    'skin': 0, 'hair': 1, 'jacket': 2, 'zipper': 3, 'pants': 4, 'boot': 5,
    'eye_white': 6, 'iris': 7, 'mouth': 8, 'brow': 9, 'glass': 10,
    'metal': 11, 'glow': 12, 'teeth': 13, 'cuff': 14, 'face': 15,
}

# ------------------------------------------------------------------ primitivas
def _grid_faces(nu, nv, wrap_u=True):
    f = []
    for i in range(nv - 1):
        for j in range(nu if wrap_u else nu - 1):
            j2 = (j + 1) % nu
            a = i * nu + j
            b = i * nu + j2
            c = (i + 1) * nu + j2
            d = (i + 1) * nu + j
            f.append((a, b, c))
            f.append((a, c, d))
    return f


def ellipsoid(center, radii, nu=16, nv=10, squash=None):
    cx, cy, cz = center
    rx, ry, rz = radii
    verts, norms = [], []
    for i in range(nv):
        v = i / (nv - 1)
        phi = np.pi * v
        sy, cyy = np.sin(phi), np.cos(phi)
        for j in range(nu):
            th = 2 * np.pi * j / nu
            x = np.sin(th) * sy
            y = cyy
            z = np.cos(th) * sy
            p = np.array([x * rx, y * ry, z * rz])
            if squash is not None:
                p = squash(p)
            verts.append(p + np.array(center))
            norms.append(normalize(np.array([x / max(rx, 1e-6), y / max(ry, 1e-6), z / max(rz, 1e-6)])))
    tris = _grid_faces(nu, nv, wrap_u=True)
    return np.array(verts), np.array(tris, dtype=np.int32), np.array(norms)


def capsule(p0, p1, r0, r1, nu=12, nv=6):
    """Cápsula entre p0 e p1 (raios r0/r1) com tampas arredondadas."""
    p0 = np.asarray(p0, dtype=np.float64)
    p1 = np.asarray(p1, dtype=np.float64)
    axis = p1 - p0
    L = np.linalg.norm(axis)
    d = axis / max(L, 1e-9)
    ref = np.array([1.0, 0.0, 0.0]) if abs(d[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = normalize(np.cross(ref, d))
    e2 = np.cross(d, e1)
    verts, norms = [], []
    rings = []
    cap0 = 3
    for k in range(cap0):  # tampa inferior
        a = (k / cap0) * (np.pi / 2)
        rings.append((p0 - d * (r0 * np.cos(a)), r0 * np.sin(a), a))
    for i in range(nv + 1):
        t = i / nv
        rings.append((p0 + axis * t, r0 + (r1 - r0) * t, None))
    for k in range(cap0, 0, -1):  # tampa superior
        a = (k / cap0) * (np.pi / 2)
        rings.append((p1 + d * (r1 * np.cos(a)), r1 * np.sin(a), None))
    for (c, r, a) in rings:
        for j in range(nu):
            th = 2 * np.pi * j / nu
            n = np.cos(th) * e1 + np.sin(th) * e2
            if a is not None and a > 1e-6:
                n = n * np.sin(a)
                if c is not None and np.dot(c - p0, d) < 0:
                    n = n - d * np.cos(a)
                else:
                    n = n + d * np.cos(a)
            verts.append(c + n * r)
            norms.append(normalize(n))
    tris = _grid_faces(nu, len(rings), wrap_u=True)
    return np.array(verts), np.array(tris, dtype=np.int32), np.array(norms)


def loft(rings, nu=16, cap=True, zoff=None):
    """rings: lista de (y, rx, rz) ou (y, rx, rz, dz)."""
    verts, norms = [], []
    n = len(rings)
    for idx, rg in enumerate(rings):
        y, rx, rz = rg[0], rg[1], rg[2]
        dz = rg[3] if len(rg) > 3 else 0.0
        for j in range(nu):
            th = 2 * np.pi * j / nu
            x = np.sin(th)
            z = np.cos(th)
            verts.append([x * rx, y, z * rz + dz])
    verts = np.array(verts)
    # normais por diferença de anel
    norms = np.zeros_like(verts)
    for idx in range(n):
        for j in range(nu):
            k = idx * nu + j
            th = 2 * np.pi * j / nu
            norms[k] = normalize(np.array([np.sin(th) / max(rings[idx][1], 1e-6), 0.0,
                                           np.cos(th) / max(rings[idx][2], 1e-6)]))
    tris = _grid_faces(nu, n, wrap_u=True)
    if cap:
        # fecha topo e base com leque
        top = len(verts)
        verts = np.vstack([verts, [[0, rings[-1][0], (rings[-1][3] if len(rings[-1]) > 3 else 0.0)]]])
        norms = np.vstack([norms, [[0, 1, 0]]])
        bot = len(verts)
        verts = np.vstack([verts, [[0, rings[0][0], (rings[0][3] if len(rings[0]) > 3 else 0.0)]]])
        norms = np.vstack([norms, [[0, -1, 0]]])
        base = (n - 1) * nu
        for j in range(nu):
            j2 = (j + 1) % nu
            tris.append((base + j, base + j2, top))
            tris.append((j2, j, bot))
    return verts, np.array(tris, dtype=np.int32), np.array(norms)


def box(center, size, rot=None):
    cx, cy, cz = center
    sx, sy, sz = size
    v = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                  [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], dtype=np.float64)
    v = v * np.array([sx / 2, sy / 2, sz / 2])
    if rot is not None:
        v = xform_dir(np.linalg.inv(rot).T @ np.eye(4), v) if False else v @ rot[:3, :3].T
    v = v + np.array([cx, cy, cz])
    f = [(2, 1, 0), (3, 2, 0), (5, 6, 4), (6, 7, 4), (5, 4, 0), (1, 5, 0),
         (6, 5, 1), (2, 6, 1), (7, 6, 2), (3, 7, 2), (4, 7, 3), (0, 4, 3)]
    # normal por vértice = direção do canto (cantos suaves, bom p/ tiras pequenas)
    vn = normalize(v - np.array([cx, cy, cz]))
    return v, np.array(f, dtype=np.int32), vn


def xform_dir(m, v):
    return v @ m[:3, :3].T


# ------------------------------------------------------------------ esqueleto
# posições de repouso (personagem em pé, olhando para +Z)
REST = {
    'pelvis':   ((0.00, 0.945, 0.00), (0.00, 1.10, 0.00)),
    'spine':    ((0.00, 1.10, 0.00), (0.00, 1.28, 0.00)),
    'chest':    ((0.00, 1.28, 0.00), (0.00, 1.47, 0.00)),
    'neck':     ((0.00, 1.47, 0.00), (0.00, 1.56, 0.00)),
    'head':     ((0.00, 1.56, 0.00), (0.00, 1.79, 0.00)),
    'clav_l':   ((-0.03, 1.42, 0.00), (-0.19, 1.42, 0.00)),
    'clav_r':   ((0.03, 1.42, 0.00), (0.19, 1.42, 0.00)),
    'uarm_l':   ((-0.19, 1.42, 0.00), (-0.34, 1.15, 0.01)),
    'uarm_r':   ((0.19, 1.42, 0.00), (0.34, 1.15, 0.01)),
    'farm_l':   ((-0.34, 1.15, 0.01), (-0.41, 0.90, 0.03)),
    'farm_r':   ((0.34, 1.15, 0.01), (0.41, 0.90, 0.03)),
    'hand_l':   ((-0.41, 0.90, 0.03), (-0.44, 0.80, 0.04)),
    'hand_r':   ((0.41, 0.90, 0.03), (0.44, 0.80, 0.04)),
    'thigh_l':  ((-0.10, 0.93, 0.00), (-0.105, 0.52, 0.01)),
    'thigh_r':  ((0.10, 0.93, 0.00), (0.105, 0.52, 0.01)),
    'shin_l':   ((-0.105, 0.52, 0.01), (-0.11, 0.09, 0.00)),
    'shin_r':   ((0.105, 0.52, 0.01), (0.11, 0.09, 0.00)),
    'foot_l':   ((-0.11, 0.09, 0.00), (-0.11, 0.02, 0.20)),
    'foot_r':   ((0.11, 0.09, 0.00), (0.11, 0.02, 0.20)),
}
PARENT = {
    'pelvis': None, 'spine': 'pelvis', 'chest': 'spine', 'neck': 'chest', 'head': 'neck',
    'clav_l': 'chest', 'uarm_l': 'clav_l', 'farm_l': 'uarm_l', 'hand_l': 'farm_l',
    'clav_r': 'chest', 'uarm_r': 'clav_r', 'farm_r': 'uarm_r', 'hand_r': 'farm_r',
    'thigh_l': 'pelvis', 'shin_l': 'thigh_l', 'foot_l': 'shin_l',
    'thigh_r': 'pelvis', 'shin_r': 'thigh_r', 'foot_r': 'shin_r',
}
BONES = list(REST.keys())
LEN = {k: float(np.linalg.norm(np.subtract(REST[k][1], REST[k][0]))) for k in BONES}


# ------------------------------------------------------------------ malha
class Character:
    def __init__(self, seed=7):
        rng = np.random.default_rng(seed)
        V, F, N, M_, W_ = [], [], [], [], []

        IDX = []
        IDX3 = []
        W3 = []

        def add(v, f, n, mat, bone, extra=None):
            off = sum(len(x) for x in V)
            V.append(v); F.append(f + off); N.append(n)
            M_.append(np.full(len(f), MAT[mat], dtype=np.int32))
            ib = BONES.index(bone)
            idx = np.array([[ib, ib]], dtype=np.int32)
            if extra is not None:
                W_.append(np.concatenate([np.full((len(v), 1), 1.0), np.zeros((len(v), 1))], axis=1)
                          .astype(np.float32))
            else:
                W_.append(np.concatenate([np.ones((len(v), 1)), np.zeros((len(v), 1))], axis=1)
                          .astype(np.float32))
            IDX.append(np.tile(idx, (len(v), 1)))
            IDX3.append(np.full((len(v),), BONES.index(bone), dtype=np.int32))
            W3.append(np.zeros((len(v),), dtype=np.float32))

        # ---- quadril / calça
        v, f, n = loft([(0.94, 0.135, 0.105), (1.02, 0.145, 0.112), (1.09, 0.140, 0.108)],
                       nu=18, cap=False)
        add(v, f, n, 'pants', 'pelvis')
        for side, s in (('l', -1), ('r', 1)):
            v, f, n = capsule((s * 0.10, 0.99, 0.0), (s * 0.105, 0.55, 0.01), 0.088, 0.070, nu=14, nv=4)
            add(v, f, n, 'pants', f'thigh_{side}')
            v, f, n = ellipsoid((s * 0.105, 0.53, 0.01), (0.068, 0.070, 0.072), 14, 8)
            add(v, f, n, 'pants', f'shin_{side}')
            # cano da calça cargo (mais largo, com bolso)
            v, f, n = capsule((s * 0.105, 0.72, 0.01), (s * 0.11, 0.60, 0.005), 0.082, 0.079, nu=14, nv=2)
            add(v, f, n, 'pants', f'thigh_{side}')
            v, f, n = box((s * 0.155, 0.80, 0.02), (0.045, 0.10, 0.10))
            add(v, f, n, 'pants', f'thigh_{side}')
            v, f, n = capsule((s * 0.107, 0.52, 0.005), (s * 0.11, 0.20, 0.0), 0.066, 0.052, nu=14, nv=4)
            add(v, f, n, 'pants', f'shin_{side}')
            # bota
            v, f, n = capsule((s * 0.11, 0.20, 0.0), (s * 0.11, 0.075, 0.0), 0.058, 0.062, nu=14, nv=3)
            add(v, f, n, 'boot', f'foot_{side}')
            v, f, n = box((s * 0.11, 0.045, 0.055), (0.108, 0.085, 0.255))
            add(v, f, n, 'boot', f'foot_{side}')
            v, f, n = ellipsoid((s * 0.11, 0.05, 0.17), (0.055, 0.045, 0.05), 12, 7)
            add(v, f, n, 'boot', f'foot_{side}')

        # ---- tronco (jaqueta) com blend quadril<->peito
        torso_rings = [(0.925, 0.142, 0.110), (1.03, 0.150, 0.117), (1.13, 0.158, 0.122),
                       (1.23, 0.174, 0.128), (1.32, 0.190, 0.134), (1.39, 0.196, 0.136),
                       (1.44, 0.178, 0.126), (1.475, 0.120, 0.098), (1.495, 0.070, 0.070)]
        v, f, n = loft(torso_rings, nu=20, cap=False)
        off = sum(len(x) for x in V)
        V.append(v); F.append(f + off); N.append(n)
        M_.append(np.full(len(f), MAT['jacket'], dtype=np.int32))
        yy = v[:, 1]
        w_pelvis = np.clip((1.07 - yy) / 0.13, 0, 1)
        w_chest = np.clip((yy - 1.20) / 0.16, 0, 1)
        w_spine = np.clip(1.0 - w_pelvis - w_chest, 0.0, 1.0)
        t = w_pelvis + w_spine + w_chest
        w_pelvis, w_spine, w_chest = w_pelvis / t, w_spine / t, w_chest / t
        W_.append(np.concatenate([w_pelvis[:, None], w_spine[:, None]], axis=1).astype(np.float32))
        IDX.append(np.tile(np.array([[BONES.index('pelvis'), BONES.index('spine')]], dtype=np.int32),
                           (len(v), 1)))
        IDX3.append(np.full((len(v),), BONES.index('chest'), dtype=np.int32))
        W3.append(w_chest.astype(np.float32))

        # zíper fechado (faixa central) + gola
        for k in range(14):
            y = 1.00 + k * 0.033
            rr = np.interp(y, [r[0] for r in torso_rings], [r[2] for r in torso_rings])
            v, f, n = box((0.0, y, rr * 1.005), (0.022, 0.031, 0.012))
            add(v, f, n, 'zipper', 'spine' if y < 1.24 else 'chest')
        v, f, n = loft([(1.44, 0.115, 0.098), (1.50, 0.105, 0.090)], nu=18, cap=False)
        add(v, f, n, 'jacket', 'chest')
        # barra da jaqueta
        v, f, n = loft([(0.93, 0.146, 0.114), (0.965, 0.150, 0.118)], nu=18, cap=False)
        add(v, f, n, 'jacket', 'pelvis')

        # ---- pescoço e cabeça
        v, f, n = capsule((0, 1.44, 0.0), (0, 1.575, 0.005), 0.058, 0.052, nu=12, nv=3)
        add(v, f, n, 'skin', 'neck')
        head_rings = [(1.556, 0.032, 0.034, 0.020), (1.572, 0.057, 0.064, 0.012),
                      (1.590, 0.072, 0.080, 0.006), (1.620, 0.083, 0.092, 0.002),
                      (1.655, 0.089, 0.097, 0.0), (1.690, 0.091, 0.098, -0.002),
                      (1.725, 0.086, 0.092, -0.004), (1.755, 0.070, 0.076, -0.004),
                      (1.775, 0.042, 0.046, -0.004)]
        vh, fh, nh = loft(head_rings, nu=22, cap=True)
        # achatamento frontal do rosto
        vh[:, 2] = np.where(vh[:, 2] > 0.075, 0.075 + (vh[:, 2] - 0.075) * 0.75, vh[:, 2])
        add(vh, fh, nh, 'face', 'head')
        # cabelo: casca acima da linha dos olhos, bagunçada no topo (sem furos)
        hr = []
        for (y, rx, rz, dz) in head_rings[3:]:
            hr.append((y + 0.006, rx * 1.062, rz * 1.055, dz - 0.004))
        vha, fha, nha = loft(hr, nu=22, cap=True)
        # franja: no rosto a linha do cabelo sobe acima das sobrancelhas
        front = vha[:, 2] > 0.030
        vha[front, 1] = np.maximum(vha[front, 1], 1.7225)
        rng2 = np.random.default_rng(4)
        top = vha[:, 1] > 1.735
        bump = rng2.normal(0, 1, (len(vha), 3))
        bump = np.column_stack([bump[:, 0] * 0.010, bump[:, 1] * 0.004, bump[:, 2] * 0.010])
        vha = vha + np.where(top[:, None], bump, 0.0)
        add(vha, fha, nha, 'hair', 'head')

        # marcas do rosto são PINTADAS no shader (ver render.py: face_paint)
        # orelhas
        for s_ in (-1, 1):
            v, f, n = ellipsoid((s_ * 0.0902, 1.652, 0.002), (0.011, 0.027, 0.021), 10, 6)
            add(v, f, n, 'face', 'head')
        # ponta do nariz (só silhueta; sombra é pintada)
        v, f, n = ellipsoid((0.0, 1.6255, 0.0875), (0.0125, 0.0125, 0.0135), 10, 6)
        add(v, f, n, 'face', 'head')
        # queixo
        v, f, n = ellipsoid((0.0, 1.5685, 0.0625), (0.0265, 0.0180, 0.0225), 10, 6)
        add(v, f, n, 'face', 'head')

        # ---- braços
        for side, s in (('l', -1), ('r', 1)):
            v, f, n = ellipsoid((s * 0.176, 1.418, 0.0), (0.070, 0.062, 0.066), 14, 8)
            add(v, f, n, 'jacket', f'uarm_{side}')
            v, f, n = capsule((s * 0.19, 1.42, 0.0), (s * 0.335, 1.16, 0.01), 0.058, 0.049, nu=12, nv=4)
            add(v, f, n, 'jacket', f'uarm_{side}')
            v, f, n = ellipsoid((s * 0.34, 1.155, 0.01), (0.050, 0.050, 0.050), 12, 7)
            add(v, f, n, 'jacket', f'farm_{side}')
            v, f, n = capsule((s * 0.34, 1.155, 0.01), (s * 0.405, 0.925, 0.03), 0.047, 0.038, nu=12, nv=4)
            add(v, f, n, 'jacket', f'farm_{side}')
            v, f, n = capsule((s * 0.405, 0.925, 0.03), (s * 0.412, 0.895, 0.032), 0.040, 0.036, nu=12, nv=2)
            add(v, f, n, 'cuff', f'farm_{side}')
            # mão (palma + dedos) apontando para baixo no repouso
            v, f, n = box((s * 0.420, 0.858, 0.035), (0.070, 0.080, 0.048))
            add(v, f, n, 'skin', f'hand_{side}')
            for k in range(4):
                xx = s * (0.420 + (k - 1.5) * 0.017)
                v, f, n = capsule((xx, 0.818, 0.040), (xx, 0.786, 0.062), 0.0115, 0.0100, nu=7, nv=2)
                add(v, f, n, 'skin', f'hand_{side}')
                v, f, n = capsule((xx, 0.786, 0.062), (xx, 0.792, 0.082), 0.0100, 0.0085, nu=7, nv=2)
                add(v, f, n, 'skin', f'hand_{side}')
            # polegar
            v, f, n = capsule((s * 0.396, 0.850, 0.050), (s * 0.404, 0.812, 0.080), 0.013, 0.011, nu=7, nv=2)
            add(v, f, n, 'skin', f'hand_{side}')

        self.v = np.vstack(V).astype(np.float64)
        self.tris = np.vstack(F).astype(np.int32)
        self.nrm = np.vstack(N).astype(np.float64)
        self.mat = np.concatenate(M_)
        self.idx2 = np.vstack(IDX).astype(np.int32)  # (N,2)
        self.w2 = np.vstack(W_).astype(np.float32)   # (N,2)
        self.idx3 = np.concatenate(IDX3).astype(np.int32)
        self.w3 = np.concatenate(W3).astype(np.float32)


def _two_bone_ik(root, target, l1, l2, pole):
    """Retorna (mid, end) com comprimentos fixos l1/l2."""
    root = np.asarray(root, float)
    target = np.asarray(target, float)
    d = target - root
    dist = np.linalg.norm(d)
    dist_c = np.clip(dist, abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3)
    u = d / max(dist, 1e-9)
    # posição do "cotovelo/joelho" via lei dos cossenos
    a = (l1 * l1 - l2 * l2 + dist_c * dist_c) / (2 * dist_c)
    h = np.sqrt(max(l1 * l1 - a * a, 0.0))
    pole = np.asarray(pole, float)
    perp = pole - u * np.dot(pole, u)
    n = np.linalg.norm(perp)
    if n < 1e-6:
        perp = np.cross(u, np.array([0.0, 0.0, 1.0]))
        n = np.linalg.norm(perp)
    perp = perp / max(n, 1e-9)
    mid = root + u * a + perp * h
    end = root + u * dist_c
    return mid, end


class Pose:
    """Mundos-para-mundo das juntas (posições) + rotações (matriz 3x3)."""

    def __init__(self):
        self.pos = {}
        self.rot = {}
        self.extra = {}

    def bone_matrix(self, name):
        rh = np.array(REST[name][0], dtype=np.float64)
        m = np.eye(4)
        m[:3, :3] = self.rot.get(name, np.eye(3))
        m[:3, 3] = self.pos[name]
        return m @ T(-rh[0], -rh[1], -rh[2])


def skin(ch, pose):
    """Aplica LBS rígido (1-3 ossos) e devolve vértices/normais no mundo."""
    M = np.zeros((len(BONES), 4, 4))
    for i, b in enumerate(BONES):
        M[i] = pose.bone_matrix(b)
    V = ch.v
    out = np.zeros_like(V)
    rot_out = np.zeros_like(V)
    # agrupa vértices por par de ossos para vetorizar
    keys = ch.idx2[:, 0] * 64 + ch.idx2[:, 1]
    for k in np.unique(keys):
        m = keys == k
        b0, b1 = k // 64, k % 64
        w0 = ch.w2[m, 0][:, None]
        w1 = ch.w2[m, 1][:, None]
        # terceira influência só existe no tronco
        w2 = ch.w3[m][:, None]
        b2 = ch.idx3[m]
        vb = V[m]
        acc = (w0 * xform(M[b0], vb) + w1 * xform(M[b1], vb))
        nacc = (w0 * xform_dir(M[b0], ch.nrm[m]) + w1 * xform_dir(M[b1], ch.nrm[m]))
        if w2.any():
            for b in np.unique(b2[w2[:, 0] > 0]):
                sel = (b2 == b) & (w2[:, 0] > 0)
                acc[sel] += w2[sel] * xform(M[b], vb[sel])
                nacc[sel] += w2[sel] * xform_dir(M[b], ch.nrm[m][sel])
        out[m] = acc
        rot_out[m] = nacc
    return out, normalize(rot_out)
