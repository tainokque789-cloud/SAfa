"""Personagem continuo (sem aneis de junta) construido por SDF + Surface Nets,
com roupas/cabelo como superficies proprias e deformacao por skinning linear.

Fluxo:
  build(character)  -> malhas em repouso + pesos por osso  (cache em assets/gen)
  posed(character, pose) -> malhas ja deformadas (LBS), prontas para a cena

Nada de capsula solta: a superficie e uma so, com normais do gradiente do SDF
(smooth shading real). Roupas = superficie inflada com roughness de tecido.
"""
import os

import numpy as np

import sdf as S
from mesh import Mesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "assets", "gen")

# ------------------------------------------------------------------ esqueleto
# (nome, pai, cabeca_em_repouso, cauda_em_repouso)
BONES = [
    ("root", None, (0.0, 0.0, 0.0), (0.0, 0.90, 0.0)),
    ("pelvis", "root", (0.0, 0.90, 0.0), (0.0, 1.03, 0.0)),
    ("spine", "pelvis", (0.0, 1.03, 0.0), (0.0, 1.20, 0.0)),
    ("chest", "spine", (0.0, 1.20, 0.0), (0.0, 1.40, 0.0)),
    ("neck", "chest", (0.0, 1.40, 0.0), (0.0, 1.50, 0.0)),
    ("head", "neck", (0.0, 1.50, 0.0), (0.0, 1.70, 0.0)),
    ("upperarm_L", "chest", (-0.168, 1.35, 0.0), (-0.185, 1.07, 0.0)),
    ("forearm_L", "upperarm_L", (-0.185, 1.07, 0.0), (-0.196, 0.83, 0.0)),
    ("hand_L", "forearm_L", (-0.196, 0.83, 0.0), (-0.200, 0.72, 0.0)),
    ("upperarm_R", "chest", (0.168, 1.35, 0.0), (0.185, 1.07, 0.0)),
    ("forearm_R", "upperarm_R", (0.185, 1.07, 0.0), (0.196, 0.83, 0.0)),
    ("hand_R", "forearm_R", (0.196, 0.83, 0.0), (0.200, 0.72, 0.0)),
    ("thigh_L", "pelvis", (-0.088, 0.90, 0.0), (-0.095, 0.445, 0.0)),
    ("shin_L", "thigh_L", (-0.095, 0.445, 0.0), (-0.098, 0.085, 0.0)),
    ("foot_L", "shin_L", (-0.098, 0.085, 0.0), (-0.098, 0.02, -0.16)),
    ("thigh_R", "pelvis", (0.088, 0.90, 0.0), (0.095, 0.445, 0.0)),
    ("shin_R", "thigh_R", (0.095, 0.445, 0.0), (0.098, 0.085, 0.0)),
    ("foot_R", "shin_R", (0.098, 0.085, 0.0), (0.098, 0.02, -0.16)),
]
BONE_NAMES = [b[0] for b in BONES]
BONE_INDEX = {n: i for i, n in enumerate(BONE_NAMES)}

CHAR = dict(
    lucas=dict(skin=(0.66, 0.50, 0.40), top=(0.105, 0.135, 0.225),
               top_alt=(0.080, 0.100, 0.170), pants=(0.255, 0.300, 0.390),
               shoe=(0.90, 0.89, 0.86), sole=(0.78, 0.77, 0.74),
               hair=(0.105, 0.070, 0.045), style="mop"),
    bia=dict(skin=(0.72, 0.55, 0.44), top=(0.560, 0.255, 0.125),
             top_alt=(0.450, 0.195, 0.095), pants=(0.370, 0.320, 0.235),
             shoe=(0.135, 0.135, 0.150), sole=(0.800, 0.780, 0.720),
             hair=(0.098, 0.062, 0.040), style="ponytail"),
)


# ------------------------------------------------------------------- SDF corpo
# Cada superficie e UMA malha fechada e suave. Pele = cabeca/pescoco/maos;
# roupa = tronco/mangas/calcas (cobre a pele, sem pele "vazando" nas juntas).
def _skin_field():
    parts = [
        S.ellipsoid((0.0, 1.585, 0.006), (0.097, 0.116, 0.104)),          # cranio
        S.capsule((0.0, 1.385, 0.0), (0.0, 1.500, 0.004), 0.041, 0.047),  # pescoco
    ]
    for sd in (-1, 1):
        parts += [
            S.capsule((sd * 0.202, 0.900, 0.0), (sd * 0.204, 0.836, -0.004),
                      0.031, 0.029),                                       # punho
            S.ellipsoid((sd * 0.205, 0.802, -0.014), (0.027, 0.048, 0.021)),  # mao
            S.capsule((sd * 0.192, 0.812, -0.030), (sd * 0.182, 0.772, -0.048),
                      0.012, 0.009),                                       # polegar
        ]
    return S.sunion(parts, 0.030)


def _shoe_field():
    parts = []
    for sd in (-1, 1):
        parts += [
            S.box_round((sd * 0.098, 0.062, -0.040), (0.046, 0.052, 0.112), 0.026),
            S.ellipsoid((sd * 0.098, 0.022, -0.048), (0.048, 0.019, 0.116)),   # sola
        ]
    return S.sunion(parts, 0.012)


def _top_field():
    """Moletom/sueter: tronco + mangas (uma superficie continua)."""
    parts = [
        S.ellipsoid((0.0, 1.245, 0.0), (0.143, 0.138, 0.098)),   # peito
        S.ellipsoid((0.0, 1.100, 0.0), (0.121, 0.098, 0.092)),   # cintura
        S.ellipsoid((0.0, 1.020, 0.0), (0.118, 0.055, 0.090)),   # barra (entra na calca)
        S.capsule((0.0, 1.295, 0.0), (0.0, 1.400, 0.0), 0.068, 0.054),   # gola
    ]
    for sd in (-1, 1):
        parts += [
            S.ellipsoid((sd * 0.150, 1.338, 0.0), (0.042, 0.046, 0.048)),   # ombro
            S.capsule((sd * 0.184, 1.318, 0.0), (sd * 0.196, 1.070, 0.0), 0.049, 0.041),
            S.capsule((sd * 0.196, 1.070, 0.0), (sd * 0.202, 0.898, 0.0), 0.041, 0.031),
        ]
    return S.sunion(parts, 0.012)


def _pants_field():
    """Calca: quadril + pernas (cobre a barra do moletom)."""
    legs = []
    for sd in (-1, 1):
        legs.append(S.sunion([
            S.capsule((sd * 0.099, 0.985, 0.0), (sd * 0.096, 0.445, 0.0), 0.066, 0.057),
            S.capsule((sd * 0.096, 0.445, 0.0), (sd * 0.098, 0.115, 0.0), 0.057, 0.044),
        ], 0.020))
    hips = S.ellipsoid((0.0, 0.968, 0.0), (0.118, 0.086, 0.094))
    return S.sunion([hips, legs[0]] + legs[1:], 0.005)


def _hair_field(style):
    cap = S.ellipsoid((0.0, 1.598, 0.010), (0.110, 0.126, 0.117))
    face_cut = S.ellipsoid((0.0, 1.545, -0.118), (0.086, 0.100, 0.086))
    hair = S.ssub(cap, face_cut, 0.010)
    if style == "mop":
        parts = [hair,
                 S.ellipsoid((0.0, 1.662, -0.040), (0.088, 0.040, 0.055)),
                 S.ellipsoid((-0.052, 1.650, -0.050), (0.042, 0.032, 0.038)),
                 S.ellipsoid((0.050, 1.648, -0.048), (0.040, 0.030, 0.036)),
                 S.ellipsoid((0.0, 1.688, 0.004), (0.076, 0.028, 0.066))]
        return S.sunion(parts, 0.016)
    parts = [hair,
             S.ellipsoid((0.0, 1.666, 0.040), (0.060, 0.050, 0.056)),        # coque
             S.capsule((0.0, 1.670, 0.062), (0.008, 1.556, 0.126), 0.034, 0.024),
             S.capsule((0.008, 1.556, 0.126), (0.014, 1.436, 0.118), 0.024, 0.013)]
    return S.sunion(parts, 0.016)


# -------------------------------------------------------------------- skinning
def _bone_segments():
    segs = []
    for name, parent, h, t in BONES:
        segs.append((np.array(h), np.array(t)))
    return segs


def _weights(V, rigid_map):
    """Pesos por vertice: distancia ao segmento do osso (top 3, suave)."""
    segs = _bone_segments()
    d = np.empty((len(V), len(segs)))
    for i, (a, b) in enumerate(segs):
        ab = b - a
        L2 = float(ab @ ab) + 1e-12
        t = np.clip(((V - a) @ ab) / L2, 0.0, 1.0)
        d[:, i] = np.linalg.norm(V - (a + t[:, None] * ab), axis=1)
    # ossos sem deformacao propria (root) nao recebem peso
    d[:, BONE_INDEX["root"]] = 1e3
    w = np.exp(-(d / 0.075) ** 2)
    # regiao rigida: cada entrada e (osso, seletor) onde seletor e uma funcao
    # de V -> mascara booleana (antes era so faixa de y e um osso sobrescrevia o outro)
    for bone_name, sel_fn in rigid_map.items():
        bi = BONE_INDEX[bone_name]
        sel = sel_fn(V)
        w[sel] = 0.0
        w[sel, bi] = 1.0
    idx = np.argsort(-w, axis=1)[:, :3]
    ww = np.take_along_axis(w, idx, axis=1)
    s = ww.sum(1, keepdims=True)
    s[s < 1e-9] = 1.0
    return idx.astype(np.int32), (ww / s).astype(np.float64)


# ------------------------------------------------------------------- FK / pose
def _rot_x(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def _rot_y(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def _rot_z(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def _trans(v):
    m = np.eye(4)
    m[:3, 3] = v
    return m


def pose_matrices(pose):
    """Matrizes globais por osso para uma pose (mesma semantica do rig v2)."""
    p = pose
    local = {}
    root = (_trans((p.get("root_x", 0.0), p.get("root_y", 0.0), p.get("root_z", 0.0)))
            @ _rot_y(p.get("root_yaw", 0.0)) @ _rot_z(p.get("root_roll", 0.0)))
    local["root"] = root
    sp, sy_, sr = p.get("spine_pitch", 0.0), p.get("spine_yaw", 0.0), p.get("spine_roll", 0.0)
    local["pelvis"] = _rot_x(sp * 0.35) @ _rot_y(sy_ * 0.35) @ _rot_z(sr * 0.35)
    local["spine"] = _rot_x(sp * 0.35) @ _rot_y(sy_ * 0.35) @ _rot_z(sr * 0.35)
    local["chest"] = _rot_x(sp * 0.30) @ _rot_y(sy_ * 0.30) @ _rot_z(sr * 0.30)
    hp, hy, hr = p.get("head_pitch", 0.0), p.get("head_yaw", 0.0), p.get("head_roll", 0.0)
    local["neck"] = _rot_x(hp * 0.35) @ _rot_y(hy * 0.35) @ _rot_z(hr * 0.35)
    local["head"] = _rot_x(hp * 0.65) @ _rot_y(hy * 0.65) @ _rot_z(hr * 0.65)
    for side, sg in (("L", -1), ("R", 1)):
        pitch = p.get("sh_%s_pitch" % side, 0.0)
        yaw = p.get("sh_%s_yaw" % side, 0.0) * sg
        roll = p.get("sh_%s_roll" % side, 0.0)
        local["upperarm_%s" % side] = _rot_x(pitch) @ _rot_y(yaw) @ _rot_z(roll)
        eyaw = p.get("el_yaw_%s" % side, 0.0) * sg
        local["forearm_%s" % side] = _rot_x(p.get("el_%s" % side, 0.0)) @ _rot_y(eyaw)
        local["hand_%s" % side] = _rot_x(p.get("wr_%s" % side, 0.0))
        hp2 = p.get("hip_%s_pitch" % side, 0.0)
        hy2 = p.get("hip_%s_yaw" % side, 0.0) * sg
        local["thigh_%s" % side] = _rot_x(hp2) @ _rot_y(hy2) @ _rot_z(p.get("hip_%s_roll" % side, 0.0))
        local["shin_%s" % side] = _rot_x(-p.get("kn_%s" % side, 0.0))
        local["foot_%s" % side] = _rot_x(p.get("an_%s" % side, 0.0))
    head_of = {name: np.array(h) for name, parent, h, t in BONES}
    parent_of = {name: parent for name, parent, h, t in BONES}
    world = {}

    def solve(name):
        if name in world:
            return world[name]
        par = parent_of[name]
        if par is None:
            m = local[name]
        else:
            rest_delta = head_of[name] - head_of[par]
            m = solve(par) @ _trans(rest_delta) @ local[name]
        world[name] = m
        return m
    for name in BONE_NAMES:
        solve(name)
    return world


def _deform(V, idx, w, mats, rest_inv):
    out = np.zeros_like(V)
    for k in range(idx.shape[1]):
        for b in np.unique(idx[:, k]):
            sel = idx[:, k] == b
            if not sel.any():
                continue
            D = mats[BONE_NAMES[b]] @ rest_inv[BONE_NAMES[b]]
            out[sel] += w[sel, k:k + 1] * (V[sel] @ D[:3, :3].T + D[:3, 3])
    return out


def rest_matrices():
    """Inversa da matriz de repouso de cada osso (T(-cabeca))."""
    return {name: _trans(-np.array(h)) for name, parent, h, t in BONES}


# ---------------------------------------------------------------------- build
def build(character, cell=0.0135):
    """Malhas em repouso + pesos. Cache em assets/gen/body_<char>.npz."""
    os.makedirs(GEN, exist_ok=True)
    npz = os.path.join(GEN, "body_%s.npz" % character)
    if os.path.exists(npz):
        d = np.load(npz)
        return {k: d[k] for k in d.files}
    skin_fn = _skin_field()
    top_fn = _top_field()
    pants_fn = _pants_field()
    shoe_fn = _shoe_field()
    hair_fn = _hair_field(CHAR[character]["style"])
    out = {}
    lo = np.array([-0.30, -0.02, -0.28])
    hi = np.array([0.30, 1.76, 0.30])
    for key, fn, cell_k, rigid in (
            ("skin", skin_fn, cell, {"head": lambda V: V[:, 1] > 1.500}),
            ("top", top_fn, cell, {}),
            ("pants", pants_fn, cell, {}),
            ("shoes", shoe_fn, cell * 0.8,
             {"foot_L": lambda V: V[:, 0] < 0.0, "foot_R": lambda V: V[:, 0] >= 0.0}),
            ("hair", hair_fn, cell * 0.75, {"head": lambda V: np.ones(len(V), bool)})):
        if key == "hair":
            blo = np.array([-0.16, 1.42, -0.16])
            bhi = np.array([0.16, 1.76, 0.24])
        elif key == "skin":
            blo = np.array([-0.25, 0.68, -0.14])
            bhi = np.array([0.25, 1.75, 0.14])
        elif key == "shoes":
            blo = np.array([-0.20, -0.02, -0.22])
            bhi = np.array([0.20, 0.16, 0.10])
        elif key == "top":
            blo, bhi = np.array([-0.29, 0.84, -0.16]), np.array([0.29, 1.47, 0.16])
        elif key == "pants":
            blo, bhi = np.array([-0.22, 0.02, -0.16]), np.array([0.22, 1.06, 0.16])
        else:
            blo, bhi = lo, hi
        V, N, T = S.surface_nets(fn, blo, bhi, cell_k)
        idx, w = _weights(V, rigid)
        out[key + "_v"] = V.astype(np.float32)
        out[key + "_n"] = N.astype(np.float32)
        out[key + "_t"] = T.astype(np.int32)
        out[key + "_bi"] = idx
        out[key + "_bw"] = w
        print("  %-7s verts %6d tris %6d" % (key, len(V), len(T)))
    np.savez_compressed(npz, **out)
    return out


def posed(character, pose, data=None):
    """Devolve {part: Mesh} ja deformado pela pose (LBS) com materiais."""
    d = data if data is not None else build(character)
    ch = CHAR[character]
    mats = pose_matrices(pose)
    rest = rest_matrices()          # ja invertidas
    out = {}
    for part, albedo, rough, metal in (
            ("skin", ch["skin"], 0.62, 0.0),
            ("top", ch["top"], 0.855, 0.0),
            ("pants", ch["pants"], 0.87, 0.0),
            ("shoes", ch["shoe"], 0.45, 0.02),
            ("hair", ch["hair"], 0.78, 0.0)):
        V = d[part + "_v"].astype(np.float64)
        N = d[part + "_n"].astype(np.float64)
        T = d[part + "_t"]
        idx = d[part + "_bi"]
        w = d[part + "_bw"]
        V2 = _deform(V, idx, w, mats, rest)
        # normais: media das matrizes ponderada (aproximacao suficiente)
        N2 = np.zeros_like(N)
        for k in range(idx.shape[1]):
            for b in np.unique(idx[:, k]):
                sel = idx[:, k] == b
                if not sel.any():
                    continue
                D = mats[BONE_NAMES[b]] @ rest[BONE_NAMES[b]]
                ninv = np.linalg.inv(D[:3, :3])
                n = N[sel] @ ninv
                N2[sel] += w[sel, k:k + 1] * n
        N2 /= np.maximum(np.linalg.norm(N2, axis=1, keepdims=True), 1e-9)
        m = Mesh(V2, N2, T)
        m.paint(albedo=albedo, rough=rough, metal=metal)
        out[part] = m
    return out


def head_frame(pose):
    """Centro da cabeca e eixos no mundo (para o decal de rosto e look-at)."""
    mats = pose_matrices(pose)
    rest = rest_matrices()
    D = mats["head"] @ rest["head"]
    c_local = np.array([0.0, 1.585, 0.0])
    center = D[:3, :3] @ c_local + D[:3, 3]
    return center, D[:3, :3].copy()


# ------------------------------------------------------------------ decal rosto
HEAD_C = np.array([0.0, 1.585, 0.006])
HEAD_R = np.array([0.097, 0.116, 0.104])
FACE_AZ = 0.80          # meia-abertura horizontal do patch (rad)
FACE_EL = 0.62          # meia-abertura vertical
FACE_CY = -0.008        # deslocamento vertical do centro do rosto (m)


def face_patch(pose, expr="neutro", nu=18, nv=22):
    """Patch curvo colado na frente da cabeca, com UV do tile de expressao.

    Devolve Mesh (uv preenchido) ja no mundo, para batch "decal" com textura.
    """
    import face as FA
    u0, v0, u1, v1 = FA.tile_uv(expr)
    verts, norms, uvs = [], [], []
    for j in range(nv + 1):
        v = j / nv
        el = (0.5 - v) * 2.0 * FACE_EL
        for i in range(nu + 1):
            u = i / nu
            az = (u - 0.5) * 2.0 * FACE_AZ
            d = np.array([np.sin(az) * np.cos(el),
                          np.sin(el) + FACE_CY / HEAD_R[1],
                          -np.cos(az) * np.cos(el)])
            d = d / np.linalg.norm(d)
            p = HEAD_C + d * HEAD_R * 1.006
            n = d / HEAD_R
            n = n / np.linalg.norm(n)
            verts.append(p)
            norms.append(n)
            uvs.append([u0 + (u1 - u0) * u, v0 + (v1 - v0) * v])
    tris = []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            b = a + 1
            c = a + (nu + 1)
            d2 = c + 1
            tris += [[a, c, b], [b, c, d2]]
    V = np.array(verts)
    N = np.array(norms)
    T = np.array(tris, dtype=np.int64)
    # aplica a transformacao do osso da cabeca
    mats = pose_matrices(pose)
    D = mats["head"] @ rest_matrices()["head"]
    V = V @ D[:3, :3].T + D[:3, 3]
    N = N @ np.linalg.inv(D[:3, :3]).T
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    m = Mesh(V, N, T)
    m.uv = np.array(uvs)
    m.paint(albedo=(1.0, 1.0, 1.0), rough=0.55, metal=0.0)
    return m


def bone_point(pose, bone, t=0.5):
    """Ponto no mundo ao longo do osso (t=0 cabeca, t=1 cauda) — usado no look-at."""
    head = tail = None
    for name, parent, h, tl in BONES:
        if name == bone:
            head, tail = np.array(h), np.array(tl)
            break
    if head is None:
        return np.array([0.0, 1.0, 0.0])
    p_rest = head + t * (tail - head)
    D = pose_matrices(pose)[bone] @ rest_matrices()[bone]
    return D[:3, :3] @ p_rest + D[:3, 3]
