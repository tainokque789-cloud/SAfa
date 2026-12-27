"""Cidade v3 montada com os kits CC0 reais (Quaternius) — nada de cubo solto.

Rua = tiles `Street_2Lane`, calcada = `Sidewalk_Straight_3m`, predios =
`Building_Small_1` / `Building_Medium_2_001`, arvores = `CommonTree_*`,
mobiliario = `Prop_*`. O chao/calcada entram como batch `nocast` (nao projetam
sombra) e os objetos que estao na rua projetam sombra real do sol.
"""
import numpy as np

import assets
from mathutil import translate, rot_y, compose
from mesh import Mesh, merge, plane, sphere

# eixos do mundo: rua corre em X; calcada em z in [-1.55, +3.4]; predios atras em +Z
GROUND_Y = 0.0
ROAD_Y = -0.15
CURB_Z = -1.55
FACADE_Z = 3.40
SUN_DIR = (-0.78, 0.44, 0.45)

KIT = assets.KIT


def _paint(me, albedo=None, rough=None, metal=None, tint=1.0):
    if albedo is not None:
        me.paint(albedo=albedo, rough=rough if rough is not None else 0.9,
                 metal=metal if metal is not None else 0.0)
    if tint != 1.0:
        me.albedo = me.albedo * tint
    return me


def sky_dome(radius=260.0, seg=40, rings=14):
    """Domo de ceu em gradiente (quente no horizonte), emissivo e sem sombra."""
    verts, tris = [], []
    cols = []
    horizon = np.array([0.78, 0.62, 0.46])
    zenith = np.array([0.24, 0.36, 0.58])
    for i in range(rings + 1):
        v = i / rings
        th = v * (np.pi * 0.62)   # passa um pouco abaixo do horizonte
        st, ct = np.sin(th), np.cos(th)
        for j in range(seg):
            ph = j / seg * 2 * np.pi
            verts.append([radius * st * np.cos(ph), radius * ct, radius * st * np.sin(ph)])
            t = max(ct, 0.0) ** 0.55
            col = horizon * (1 - t) + zenith * t
            cols.append(col)
    for i in range(rings):
        for j in range(seg):
            j2 = (j + 1) % seg
            a = i * seg + j
            b = i * seg + j2
            c = (i + 1) * seg + j
            d = (i + 1) * seg + j2
            tris += [[a, b, c], [b, d, c]]
    m = Mesh(np.array(verts), np.array(verts) / radius, np.array(tris))
    m.emi = np.array(cols) * 0.85
    m.albedo = np.zeros_like(m.emi)
    m.ao = np.zeros(len(verts))
    return m


def _ground():
    """Chao continuo em tiles pequenos.

    IMPORTANTE: o rasterizador nao recorta triangulos contra o near plane — um
    quad gigante de 30 m tem vertices atras da camera e o triangulo inteiro cai
    (buraco preto). Por isso o chao e fatiado em celulas de 2 m.
    """
    out = []
    CELL = 2.0
    # calcada: y = GROUND_Y, z de -0.4 a 42
    nx, nz = 60, 21
    walk = plane(CELL * nx, CELL * nz, nx, nz)
    walk.transform(translate(0.0, GROUND_Y, -0.4 + CELL * nz / 2))
    walk.paint(albedo=(0.500, 0.474, 0.438), rough=0.93)
    walk.ao_gradient(0.0, 6.0, 0.90, 1.0)
    out.append(walk)
    # asfalto: y = ROAD_Y
    nxr, nzr = 60, 62
    road = plane(CELL * nxr, CELL * nzr, nxr, nzr)
    road.transform(translate(0.0, ROAD_Y, -0.4 - CELL * nzr / 2))
    road.paint(albedo=(0.152, 0.150, 0.154), rough=0.94)
    out.append(road)

    from mesh import box
    # guia em segmentos de 2 m (mesmo motivo)
    for i in range(-30, 30):
        curb = box((CELL, 0.16, 0.34), bevel=0.012, seg=1)
        curb.transform(translate(i * CELL + CELL / 2, GROUND_Y - 0.072, -0.30))
        curb.paint(albedo=(0.585, 0.560, 0.520), rough=0.88)
        out.append(curb)
    # faixa central tracejada
    for k in range(-20, 21):
        if k % 2:
            continue
        dash = box((2.2, 0.006, 0.14), bevel=0.0015, seg=1)
        dash.transform(translate(k * 3.0, ROAD_Y + 0.004, -8.4))
        dash.paint(albedo=(0.640, 0.555, 0.230), rough=0.9)
        out.append(dash)
    # bordo branco continuo (em segmentos)
    for i in range(-30, 30):
        edge = box((CELL, 0.006, 0.12), bevel=0.0015, seg=1)
        edge.transform(translate(i * CELL + CELL / 2, ROAD_Y + 0.004, -1.35))
        edge.paint(albedo=(0.700, 0.690, 0.660), rough=0.9)
        out.append(edge)
    return out


def build_static(seed=11):
    """Devolve (base, props): base = chao/predios (nocast), props = objetos (sombra)."""
    base, props = [], []
    base.extend(_ground())


    # ---- predios do outro lado da rua (fachada voltada para +Z = para a camera)
    across = [("Building_Medium_2_001", -16.0, -30.0, 0.62, 9200),
              ("Building_Small_1", 6.0, -26.0, 0.70, 7400),
              ("Building_Medium_2_001", 26.0, -34.0, 0.55, 8200)]
    for name, x, z, s, tt in across:
        m = KIT.mesh(name, cell=0.05, target_tris=tt, scale=(s, s, s),
                     offset=(x, 0.0, z), tint=1.06)
        m.rough = np.full(len(m.verts), 0.88)
        base.append(m)

    # ---- silhuetas distantes (fecham o horizonte)
    for name, x, z, s, tt in (("Building_Medium_2_001", -44.0, -64.0, 0.75, 3800),
                              ("Building_Small_1", 30.0, -70.0, 0.85, 3600),
                              ("Building_Medium_2_001", 62.0, -58.0, 0.70, 3400)):
        m = KIT.mesh(name, cell=0.07, target_tris=tt, scale=(s, s, s),
                     offset=(x, 0.0, z), tint=1.0)
        base.append(m)

    # ---- predios atras da calcada (fachada girada 180 graus)
    behind = [("Building_Small_1", -13.0, 16.5, 0.52, 6200),
              ("Building_Medium_2_001", 11.0, 19.0, 0.48, 7200)]
    for name, x, z, s, tt in behind:
        m = KIT.mesh(name, cell=0.05, target_tris=tt, scale=(s, s, s),
                     rot_y=np.pi, offset=(x, 0.0, z), tint=0.96)
        m.rough = np.full(len(m.verts), 0.9)
        base.append(m)

    # ---- arvores na calcada (sombra real projetada)
    for (x, z, s, tw, seed_i) in ((-9.6, -6.4, 0.58, 2600, 0),
                                  (9.8, -8.2, 0.52, 2400, 1),
                                  (15.2, -17.0, 0.44, 2000, 2)):
        name = "CommonTree_1" if seed_i != 1 else "CommonTree_3"
        m = KIT.mesh(name, sub="nature", target_tris=tw,
                     scale=(s, s, s), rot_y=0.7 + 0.9 * seed_i,
                     offset=(x, 0.0, z),
                     foliage_center=(0.0, 7.0 * s * 0.62, 0.0))
        props.append(m)

    # ---- mobiliario urbano do kit
    for x, z, r in ((-3.1, -1.15, 0.0), (0.9, -1.15, 0.0), (8.4, -1.15, 0.0)):
        props.append(KIT.mesh("Prop_Bollard", cell=0.02, offset=(x, 0.0, z), rot_y=r))
    props.append(KIT.mesh("Prop_Planter_Single", cell=0.03, scale=(0.55, 0.75, 0.55),
                          offset=(-1.35, 0.0, 2.35)))
    mh = KIT.mesh("Prop_ManholeCover", cell=0.03, offset=(2.4, ROAD_Y + 0.005, -4.2))
    base.append(mh)
    props.append(KIT.mesh("Bush_Common", sub="nature", target_tris=700,
                          scale=(0.55, 0.5, 0.55), offset=(15.6, 0.0, 2.4)))

    base = [m for m in base if m is not None and len(m.tris)]
    props = [m for m in props if m is not None and len(m.tris)]
    return merge(base), merge(props)


def sun_dir():
    return np.array(SUN_DIR, dtype=np.float64)
