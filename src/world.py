"""Cenário v2 — rua brasileira em golden hour (CPU, geometria procedural).

Convenções:
  y = 0 é o piso da CALÇADA (onde os personagens andam, sola em y = 0.0)
  pista de rolamento em y = -0.15, guia (curb) em z = -1.55
  fachadas começam em z = +3.4 (lado direito do eixo X)
  rua corre ao longo de X; profundidade (paralaxe) vem de z negativo e de blocos distantes

Tudo é geometria de verdade (caixas/planos/cilindros/esferas) — nada de plaquinha 2D.
"""
import numpy as np
from mathutil import translate, rot_x, rot_y, rot_z, scale, compose
from mesh import (Mesh, merge, sphere, capsule, box, cylinder, torus, plane, quad,
                  disc_path)

GROUND_Y = 0.0
ROAD_Y = -0.15
CURB_Z = -1.55
FACADE_Z = 3.40
SIDEWALK_FAR = 3.60

# paleta golden hour
COL = dict(
    asphalt=(0.115, 0.112, 0.115),
    sidewalk=(0.470, 0.440, 0.405),
    curb=(0.640, 0.620, 0.585),
    cross=(0.640, 0.635, 0.620),
    paint=(0.760, 0.690, 0.290),
    wall_a=(0.780, 0.700, 0.560),     # creme/areia
    wall_b=(0.740, 0.455, 0.330),     # terracota
    wall_c=(0.560, 0.610, 0.560),     # verde suave
    wall_d=(0.700, 0.660, 0.610),     # cinza claro
    wall_e=(0.470, 0.400, 0.360),     # marrom escuro
    glass=(0.135, 0.170, 0.205),
    frame=(0.860, 0.850, 0.820),
    wood=(0.330, 0.205, 0.120),
    metal=(0.245, 0.250, 0.260),
    leaf_a=(0.150, 0.290, 0.110),
    leaf_b=(0.215, 0.360, 0.130),
    leaf_c=(0.105, 0.215, 0.090),
    trunk=(0.240, 0.165, 0.110),
    awning_a=(0.760, 0.205, 0.140),
    awning_b=(0.930, 0.900, 0.860),
    car_a=(0.560, 0.135, 0.110),
    car_b=(0.180, 0.230, 0.290),
    tyre=(0.045, 0.045, 0.050),
    dist_a=(0.470, 0.470, 0.500),
    dist_b=(0.520, 0.460, 0.430),
    dist_c=(0.400, 0.420, 0.460),
)


def _rng(seed):
    return np.random.default_rng(seed)


def speckle(m, amount=0.10, seed=1, tint=None, rough=None):
    """Ruído por vértice no albedo (grão de asfalto, reboco, concreto)."""
    r = _rng(seed)
    f = 1.0 + (r.random(len(m.verts)) - 0.5) * 2.0 * amount
    m.albedo = m.albedo * f[:, None]
    if tint is not None:
        m.albedo = m.albedo * (1.0 + (r.random((len(m.verts), 3)) - 0.5) * 2.0 * tint)
    if rough is not None:
        m.rough = np.clip(m.rough + (r.random(len(m.verts)) - 0.5) * 2.0 * rough, 0.05, 1.0)
    return m


# --------------------------------------------------------------- céu / fundo
def sky_dome(radius=140.0, top=(0.180, 0.330, 0.640), mid=(0.450, 0.560, 0.720),
             horizon=(0.900, 0.700, 0.500)):
    """Domo de céu invertido com gradiente azul -> pêssego (emissivo)."""
    m = sphere(radius, 30, 18)
    m.tris = m.tris[:, ::-1].copy()          # vista de dentro
    m.normals = -m.normals
    y = m.verts[:, 1] / radius
    t = np.clip((y + 0.05) / 1.0, 0.0, 1.0)
    top = np.array(top)
    mid = np.array(mid)
    horizon = np.array(horizon)
    colr = np.zeros((len(y), 3))
    lo = t < 0.35
    colr[lo] = horizon + (mid - horizon) * (t[lo] / 0.35)[:, None]
    hi = ~lo
    colr[hi] = mid + (top - mid) * np.clip((t[hi] - 0.35) / 0.65, 0, 1)[:, None]
    # sol: halo quente no lado do key light (x+)
    sun_dir = np.array([-0.78, 0.44, 0.45])
    sun_dir = sun_dir / np.linalg.norm(sun_dir)
    d = m.verts / (np.linalg.norm(m.verts, axis=1, keepdims=True) + 1e-9)
    glow = np.clip(d @ sun_dir, 0.0, 1.0) ** 8
    colr = colr + glow[:, None] * np.array([0.55, 0.34, 0.14])
    m.emi = colr
    m.albedo = np.zeros_like(colr)
    m.rough = np.full(len(y), 0.95)
    m.ao = np.zeros(len(y))          # sem neblina: é o próprio céu
    return m


# --------------------------------------------------------------- chão / guia
def ground():
    parts = []
    # calçada (concreto com juntas)
    sw = plane(56.0, SIDEWALK_FAR - CURB_Z, 14, 3)
    sw.transform(compose(t=(0.0, 0.0, (CURB_Z + SIDEWALK_FAR) / 2.0)))
    sw.paint(albedo=COL["sidewalk"], rough=0.90, metal=0.0)
    speckle(sw, 0.09, 3, tint=0.05, rough=0.05)
    parts.append(sw)
    # juntas da calçada (linhas finas rebaixadas)
    for i in range(-11, 12):
        j = box((0.022, 0.010, SIDEWALK_FAR - CURB_Z - 0.05), bevel=0.02, seg=1)
        j.transform(translate(i * 1.25, 0.004, (CURB_Z + SIDEWALK_FAR) / 2.0))
        j.paint(albedo=(0.430, 0.415, 0.395), rough=0.95)
        parts.append(j)
    for k in range(3):
        j = box((56.0, 0.012, 0.028), bevel=0.02, seg=1)
        j.transform(translate(0.0, 0.004, CURB_Z + 1.30 + k * 1.10))
        j.paint(albedo=(0.430, 0.415, 0.395), rough=0.95)
        parts.append(j)

    # guia (curb) com face vertical real
    curb = box((56.0, 0.185, 0.300), bevel=0.03, seg=1)
    curb.transform(translate(0.0, -0.092, CURB_Z - 0.150))
    curb.paint(albedo=COL["curb"], rough=0.88)
    speckle(curb, 0.07, 5, tint=0.04)
    parts.append(curb)

    # pista de asfalto com grão
    road = plane(56.0, 13.0, 22, 7)
    road.transform(translate(0.0, ROAD_Y, CURB_Z - 0.32 - 6.5))
    road.paint(albedo=COL["asphalt"], rough=0.86)
    speckle(road, 0.16, 7, tint=0.06, rough=0.08)
    parts.append(road)

    # faixa central tracejada
    for i in range(-9, 10):
        d = box((1.55, 0.010, 0.130), bevel=0.02, seg=1)
        d.transform(translate(i * 2.6, ROAD_Y + 0.006, CURB_Z - 6.6))
        d.paint(albedo=COL["paint"], rough=0.80)
        parts.append(d)

    # faixa de pedestres (zebra) perto dos personagens
    for i in range(7):
        s = box((0.520, 0.010, 3.55), bevel=0.02, seg=1)
        s.transform(translate(-1.7 + i * 0.78, ROAD_Y + 0.006, CURB_Z - 2.25))
        s.paint(albedo=COL["cross"], rough=0.82)
        speckle(s, 0.06, 11 + i)
        parts.append(s)
    return parts


# --------------------------------------------------------------- fachadas
def window(w=0.95, h=1.35, frame_col=None, glass_col=None, sill=True):
    parts = []
    g = box((w, h, 0.075), bevel=0.05, seg=1)
    g.paint(albedo=glass_col or COL["glass"], rough=0.16, metal=0.10)
    parts.append(g)
    fw = 0.055
    fc = frame_col or COL["frame"]
    top = box((w + 2 * fw, fw, 0.115), bevel=0.02, seg=1)
    top.transform(translate(0.0, h / 2 + fw / 2, 0.0))
    top.paint(albedo=fc, rough=0.55)
    parts.append(top)
    for sx in (-1, 1):
        side = box((fw, h + fw * 2, 0.115), bevel=0.02, seg=1)
        side.transform(translate(sx * (w / 2 + fw / 2), 0.0, 0.0))
        side.paint(albedo=fc, rough=0.55)
        parts.append(side)
    if sill:
        sl = box((w + 0.24, 0.065, 0.185), bevel=0.03, seg=1)
        sl.transform(translate(0.0, -h / 2 - 0.06, 0.030))
        sl.paint(albedo=(0.700, 0.680, 0.650), rough=0.82)
        parts.append(sl)
    # caixilho central
    mull = box((0.040, h, 0.100), bevel=0.02, seg=1)
    mull.paint(albedo=fc, rough=0.55)
    parts.append(mull)
    return merge(parts)


def balcony(w=1.60, d=0.62):
    parts = []
    slab = box((w, 0.100, d), bevel=0.04, seg=1)
    slab.transform(translate(0.0, 0.0, d / 2))
    slab.paint(albedo=(0.720, 0.700, 0.670), rough=0.85)
    parts.append(slab)
    rail_top = box((w, 0.055, 0.055), bevel=0.02, seg=1)
    rail_top.transform(translate(0.0, 0.42, d - 0.03))
    rail_top.paint(albedo=COL["metal"], rough=0.45, metal=0.55)
    parts.append(rail_top)
    n = 7
    for i in range(n):
        bar = cylinder((0.0, 0.05, d - 0.03), (0.0, 0.42, d - 0.03), 0.014, seg=6)
        bar.transform(translate(-w / 2 + 0.10 + i * (w - 0.20) / (n - 1), 0.0, 0.0))
        bar.paint(albedo=COL["metal"], rough=0.45, metal=0.55)
        parts.append(bar)
    for sx in (-1, 1):
        rail_side = cylinder((sx * w / 2, 0.05, 0.03), (sx * w / 2, 0.42, d - 0.03),
                             0.014, seg=6)
        rail_side.paint(albedo=COL["metal"], rough=0.45, metal=0.55)
        parts.append(rail_side)
    return merge(parts)


def awning(width=2.6, depth=1.15, height=0.0, c_a=None, c_b=None, tilt=0.30):
    """Toldo listrado (listras são geometria, não textura)."""
    parts = []
    c_a = c_a or COL["awning_a"]
    c_b = c_b or COL["awning_b"]
    n = 8
    for i in range(n):
        w = width / n
        seg = box((w * 0.96, 0.045, depth), bevel=0.02, seg=1)
        ang = np.arctan2(tilt, depth)
        seg.transform(compose(t=(-width / 2 + w * (i + 0.5), height - 0.05, -depth / 2),
                              r=(-ang, 0.0, 0.0)))
        seg.paint(albedo=c_a if i % 2 == 0 else c_b, rough=0.78)
        parts.append(seg)
    # barra frontal + valance
    bar = box((width, 0.085, 0.075), bevel=0.03, seg=1)
    bar.transform(translate(0.0, height - tilt - 0.03, -depth))
    bar.paint(albedo=c_a, rough=0.78)
    parts.append(bar)
    return merge(parts)


def building(x, w, h, d, col, seed, floors=2, balcony_rows=(), shop=False,
             style="plain"):
    width, height, depth, wall_col = w, h, d, col
    parts = []
    r = _rng(seed)
    body = box((width, height, depth), bevel=0.05, seg=2)
    body.transform(translate(0.0, height / 2, depth / 2))
    body.paint(albedo=wall_col, rough=0.88)
    speckle(body, 0.07, seed, tint=0.035, rough=0.05)
    body.ao_gradient(0.0, 3.2, 0.72, 1.0)
    parts.append(body)

    # cornija / beiral
    corn = box((width + 0.30, 0.22, depth + 0.30), bevel=0.04, seg=1)
    corn.transform(translate(0.0, height - 0.02, depth / 2))
    corn.paint(albedo=(0.860, 0.840, 0.800), rough=0.80)
    parts.append(corn)

    # janelas por andar
    ncol = max(2, int(width / 1.75))
    for f in range(floors):
        y = 2.05 + f * 2.55
        if y > height - 1.1:
            continue
        for c in range(ncol):
            wx = -width / 2 + width * (c + 0.5) / ncol
            w = window(0.88, 1.30)
            w.transform(compose(t=(wx, y, -0.055), r=(0.0, 0.0, 0.0)))
            parts.append(w)
        if f in balcony_rows:
            for c in range(ncol):
                wx = -width / 2 + width * (c + 0.5) / ncol
                b = balcony(1.35, 0.58)
                b.transform(translate(wx, y - 0.78, -0.02))
                parts.append(b)

    # térreo: porta com degraus ou vitrine de loja
    if shop:
        win = box((width * 0.62, 1.70, 0.10), bevel=0.04, seg=1)
        win.transform(translate(0.0, 1.02, -0.045))
        win.paint(albedo=(0.180, 0.230, 0.245), rough=0.12, metal=0.15)
        parts.append(win)
        for sx in (-1, 1):
            jamb = box((0.11, 1.86, 0.14), bevel=0.02, seg=1)
            jamb.transform(translate(sx * (width * 0.31 + 0.055), 1.02, -0.055))
            jamb.paint(albedo=COL["wood"], rough=0.70)
            parts.append(jamb)
        lint = box((width * 0.68, 0.16, 0.16), bevel=0.03, seg=1)
        lint.transform(translate(0.0, 1.94, -0.06))
        lint.paint(albedo=COL["wood"], rough=0.70)
        parts.append(lint)
    else:
        door = box((0.95, 2.10, 0.13), bevel=0.04, seg=1)
        door.transform(translate(width * 0.26, 1.06, -0.05))
        door.paint(albedo=(0.320, 0.190, 0.115), rough=0.66)
        parts.append(door)
        knob = sphere(0.032, 8, 6)
        knob.transform(translate(width * 0.26 - 0.33, 1.02, -0.115))
        knob.paint(albedo=(0.780, 0.660, 0.320), rough=0.30, metal=0.85)
        parts.append(knob)
        step = box((1.45, 0.135, 0.55), bevel=0.03, seg=1)
        step.transform(translate(width * 0.26, 0.068, -0.30))
        step.paint(albedo=(0.680, 0.660, 0.630), rough=0.88)
        parts.append(step)

    m = merge(parts)
    m.transform(translate(x, 0.0, FACADE_Z + depth / 2))
    return m


# --------------------------------------------------------------- mobiliário
def streetlight(x, z, height=5.6, arm=1.05, side=-1):
    parts = []
    base = cylinder((0.0, 0.0, 0.0), (0.0, 0.26, 0.0), 0.115, 0.095, seg=10)
    base.paint(albedo=(0.320, 0.320, 0.330), rough=0.70)
    parts.append(base)
    pole = cylinder((0.0, 0.22, 0.0), (0.0, height, 0.0), 0.075, 0.055, seg=10)
    pole.paint(albedo=(0.255, 0.260, 0.270), rough=0.55, metal=0.45)
    parts.append(pole)
    a = capsule((0.0, height - 0.06, 0.0), (side * arm, height + 0.16, 0.0), 0.045,
                seg=8, rings=3)
    a.paint(albedo=(0.255, 0.260, 0.270), rough=0.55, metal=0.45)
    parts.append(a)
    head = box((0.42, 0.15, 0.30), bevel=0.30, seg=2)
    head.transform(translate(side * (arm + 0.12), height + 0.20, 0.0))
    head.paint(albedo=(0.300, 0.300, 0.310), rough=0.50, metal=0.55)
    parts.append(head)
    bulb = box((0.34, 0.055, 0.23), bevel=0.30, seg=2)
    bulb.transform(translate(side * (arm + 0.12), height + 0.115, 0.0))
    bulb.paint(albedo=(0.95, 0.90, 0.78), rough=0.40,
               emi=(1.10, 0.86, 0.52), emi_strength=1.0)
    parts.append(bulb)
    m = merge(parts)
    m.transform(translate(x, 0.0, z))
    return m


def tree_split(seed=1, height=3.4, scale_f=1.0):
    """Devolve (tronco, copa) em coordenadas locais (base em y=0)."""
    r = _rng(seed)
    parts = []
    trunk = cylinder((0.0, 0.0, 0.0), (0.0, height * 0.62, 0.0), 0.145 * scale_f,
                     0.085 * scale_f, seg=9)
    trunk.paint(albedo=COL["trunk"], rough=0.92)
    speckle(trunk, 0.10, seed + 1)
    parts.append(trunk)
    for k in range(3):
        ang = r.random() * 6.28
        b = capsule(np.array([0.0, height * (0.42 + 0.07 * k), 0.0]),
                    np.array([np.cos(ang) * 0.55 * scale_f,
                              height * (0.60 + 0.09 * k),
                              np.sin(ang) * 0.55 * scale_f]),
                    0.055 * scale_f, seg=7, rings=3)
        b.paint(albedo=COL["trunk"], rough=0.92)
        parts.append(b)
    trunk_m = merge(parts)

    # copa: 6 volumes orgânicos, balançando com o vento
    canopy = []
    for k in range(6):
        ang = 2 * np.pi * k / 6.0 + r.random() * 0.5
        rad = 0.62 * scale_f * (0.65 + 0.5 * r.random())
        cx = np.cos(ang) * rad * 0.85
        cz = np.sin(ang) * rad * 0.85
        cy = height * (0.72 + 0.10 * r.random()) + 0.15 * np.sin(2.2 * k)
        s = (0.62 + 0.30 * r.random()) * scale_f
        blob = sphere(1.0, 12, 9)
        blob.transform(compose(t=(cx, cy, cz), s=(s, s * 0.82, s)))
        col = [COL["leaf_a"], COL["leaf_b"], COL["leaf_c"]][k % 3]
        blob.paint(albedo=col, rough=0.88)
        blob.ao_gradient(height * 0.45, height * 1.15, 0.55, 1.0)
        canopy.append(blob)
    # topo
    top = sphere(1.0, 12, 9)
    top.transform(compose(t=(0.0, height * 0.95, 0.0),
                          s=(0.72 * scale_f, 0.60 * scale_f, 0.72 * scale_f)))
    top.paint(albedo=COL["leaf_b"], rough=0.88)
    canopy.append(top)

    return trunk_m, merge(canopy)


def bench(x, z, yaw=0.0):
    parts = []
    seat = box((1.70, 0.085, 0.46), bevel=0.06, seg=2)
    seat.transform(translate(0.0, 0.44, 0.0))
    seat.paint(albedo=COL["wood"], rough=0.72)
    speckle(seat, 0.08, 21)
    parts.append(seat)
    back = box((1.70, 0.42, 0.075), bevel=0.05, seg=2)
    back.transform(compose(t=(0.0, 0.70, 0.21), r=(-0.12, 0.0, 0.0)))
    back.paint(albedo=COL["wood"], rough=0.72)
    speckle(back, 0.08, 22)
    parts.append(back)
    for sx in (-1, 1):
        leg = box((0.075, 0.44, 0.42), bevel=0.04, seg=1)
        leg.transform(translate(sx * 0.74, 0.22, 0.0))
        leg.paint(albedo=COL["metal"], rough=0.48, metal=0.55)
        parts.append(leg)
    m = merge(parts)
    m.transform(compose(t=(x, 0.0, z), r=(0.0, yaw, 0.0)))
    return m


def trashcan(x, z):
    parts = []
    body = cylinder((0.0, 0.0, 0.0), (0.0, 0.86, 0.0), 0.235, 0.205, seg=12)
    body.paint(albedo=(0.170, 0.320, 0.215), rough=0.62, metal=0.25)
    parts.append(body)
    rim = torus(0.212, 0.028, 14, 6)
    rim.transform(translate(0.0, 0.865, 0.0))
    rim.paint(albedo=(0.140, 0.260, 0.175), rough=0.55, metal=0.35)
    parts.append(rim)
    lid = cylinder((0.0, 0.87, 0.0), (0.0, 0.93, 0.0), 0.215, 0.165, seg=12)
    lid.paint(albedo=(0.200, 0.230, 0.210), rough=0.55, metal=0.35)
    parts.append(lid)
    m = merge(parts)
    m.transform(translate(x, 0.0, z))
    return m


def hydrant(x, z):
    parts = []
    base = cylinder((0.0, 0.0, 0.0), (0.0, 0.10, 0.0), 0.145, 0.125, seg=10)
    base.paint(albedo=(0.620, 0.180, 0.140), rough=0.70)
    parts.append(base)
    body = cylinder((0.0, 0.08, 0.0), (0.0, 0.62, 0.0), 0.115, 0.098, seg=10)
    body.paint(albedo=(0.720, 0.190, 0.145), rough=0.70)
    parts.append(body)
    cap = sphere(0.105, 10, 8)
    cap.transform(compose(t=(0.0, 0.66, 0.0), s=(1.0, 0.7, 1.0)))
    cap.paint(albedo=(0.760, 0.230, 0.170), rough=0.60)
    parts.append(cap)
    for sx in (-1, 1):
        n = cylinder((sx * 0.09, 0.42, 0.0), (sx * 0.185, 0.42, 0.0), 0.048, seg=8)
        n.paint(albedo=(0.560, 0.150, 0.120), rough=0.65)
        parts.append(n)
    m = merge(parts)
    m.transform(translate(x, 0.0, z))
    return m


def signpost(x, z, text_w=0.52):
    parts = []
    pole = cylinder((0.0, 0.0, 0.0), (0.0, 2.05, 0.0), 0.038, 0.034, seg=8)
    pole.paint(albedo=(0.330, 0.340, 0.350), rough=0.60, metal=0.40)
    parts.append(pole)
    plate = box((text_w, 0.42, 0.045), bevel=0.14, seg=2)
    plate.transform(translate(0.0, 1.90, 0.0))
    plate.paint(albedo=(0.120, 0.290, 0.480), rough=0.45)
    parts.append(plate)
    inner = box((text_w * 0.72, 0.24, 0.055), bevel=0.14, seg=2)
    inner.transform(translate(0.0, 1.90, 0.004))
    inner.paint(albedo=(0.920, 0.920, 0.900), rough=0.40)
    parts.append(inner)
    m = merge(parts)
    m.transform(translate(x, 0.0, z))
    return m


def planter(x, z, seed=3):
    r = _rng(seed)
    parts = []
    pot = box((1.05, 0.46, 0.52), bevel=0.20, seg=2)
    pot.transform(translate(0.0, 0.23, 0.0))
    pot.paint(albedo=(0.520, 0.330, 0.240), rough=0.85)
    speckle(pot, 0.07, seed)
    parts.append(pot)
    for k in range(4):
        b = sphere(1.0, 10, 8)
        b.transform(compose(t=((k - 1.5) * 0.24, 0.52 + 0.06 * r.random(), 0.02),
                            s=(0.20, 0.16, 0.18)))
        b.paint(albedo=COL["leaf_a"] if k % 2 else COL["leaf_c"], rough=0.90)
        parts.append(b)
    m = merge(parts)
    m.transform(translate(x, 0.0, z))
    return m


def table_set(x, z, yaw=0.0):
    """Mesa de café + 2 cadeiras (praça de alimentação na calçada)."""
    parts = []
    top = cylinder((0.0, 0.72, 0.0), (0.0, 0.76, 0.0), 0.42, 0.42, seg=14)
    top.paint(albedo=(0.860, 0.840, 0.800), rough=0.42)
    parts.append(top)
    leg = cylinder((0.0, 0.0, 0.0), (0.0, 0.73, 0.0), 0.045, 0.045, seg=8)
    leg.paint(albedo=COL["metal"], rough=0.42, metal=0.70)
    parts.append(leg)
    foot = cylinder((0.0, 0.02, 0.0), (0.0, 0.05, 0.0), 0.26, 0.26, seg=12)
    foot.paint(albedo=COL["metal"], rough=0.45, metal=0.65)
    parts.append(foot)
    for ang in (0.0, np.pi):
        cx = np.cos(ang) * 0.78
        cz = np.sin(ang) * 0.0 + 0.0
        seat = box((0.42, 0.06, 0.42), bevel=0.12, seg=2)
        seat.transform(translate(cx, 0.44, 0.0))
        seat.paint(albedo=(0.240, 0.390, 0.330), rough=0.62)
        parts.append(seat)
        back = box((0.42, 0.44, 0.055), bevel=0.10, seg=2)
        back.transform(translate(cx + (0.19 if cx > 0 else -0.19), 0.66, 0.0))
        back.paint(albedo=(0.240, 0.390, 0.330), rough=0.62)
        parts.append(back)
        for sx in (-1, 1):
            for sz in (-1, 1):
                l = cylinder((cx + sx * 0.15, 0.0, sz * 0.15),
                             (cx + sx * 0.15, 0.43, sz * 0.15), 0.018, seg=6)
                l.paint(albedo=COL["metal"], rough=0.42, metal=0.70)
                parts.append(l)
    m = merge(parts)
    m.transform(compose(t=(x, 0.0, z), r=(0.0, yaw, 0.0)))
    return m


def car(x, z, yaw=0.0, col=None, scale_f=1.0):
    parts = []
    col = col or COL["car_a"]
    body = box((1.78 * scale_f, 0.62 * scale_f, 4.10 * scale_f), bevel=0.28, seg=2)
    body.transform(translate(0.0, 0.62 * scale_f, 0.0))
    body.paint(albedo=col, rough=0.30, metal=0.35)
    parts.append(body)
    cabin = box((1.58 * scale_f, 0.52 * scale_f, 2.05 * scale_f), bevel=0.40, seg=2)
    cabin.transform(translate(0.0, 1.08 * scale_f, -0.10 * scale_f))
    cabin.paint(albedo=col, rough=0.28, metal=0.40)
    parts.append(cabin)
    glass = box((1.50 * scale_f, 0.40 * scale_f, 2.10 * scale_f), bevel=0.35, seg=2)
    glass.transform(translate(0.0, 1.10 * scale_f, -0.10 * scale_f))
    glass.paint(albedo=(0.090, 0.125, 0.150), rough=0.08, metal=0.30)
    parts.append(glass)
    for sx in (-1, 1):
        for sz in (-1, 1):
            w = cylinder((sx * 0.86 * scale_f, 0.30 * scale_f, sz * 1.30 * scale_f),
                         (sx * 0.98 * scale_f, 0.30 * scale_f, sz * 1.30 * scale_f),
                         0.30 * scale_f, seg=12)
            w.paint(albedo=COL["tyre"], rough=0.92)
            parts.append(w)
    m = merge(parts)
    m.transform(compose(t=(x, ROAD_Y, z), r=(0.0, yaw, 0.0)))
    return m


def distant_block(x, z, w, h, d, col, seed):
    parts = []
    b = box((w, h, d), bevel=0.04, seg=1)
    b.transform(translate(0.0, h / 2, 0.0))
    b.paint(albedo=col, rough=0.92)
    speckle(b, 0.10, seed, tint=0.04)
    parts.append(b)
    # cornija e caixa de telhado: silhueta de predio (sem faixas que "vazam" na
    # silhueta quando vistas em angulo rasante — o nevoeiro lavava as faixas)
    corn = box((w + 0.40, 0.42, d + 0.40), bevel=0.05, seg=1)
    corn.transform(translate(0.0, h - 0.20, 0.0))
    corn.paint(albedo=(0.700, 0.685, 0.655), rough=0.86)
    parts.append(corn)
    top = box((w * 0.42, 1.10, d * 0.46), bevel=0.06, seg=1)
    top.transform(translate(w * 0.16, h + 0.55, -d * 0.10))
    top.paint(albedo=(0.440, 0.430, 0.425), rough=0.90)
    parts.append(top)
    m = merge(parts)
    m.transform(translate(x, 0.0, z))
    return m


# --------------------------------------------------------------- montagem
def build_static(seed=7):
    """Cidade completa (sem o que balança).
    Retorna (base, props): `base` = chão/fachadas/blocos distantes (não projeta sombra),
    `props` = mobiliário, árvores, carros (projetam sombra no chão)."""
    parts = []
    base = []
    parts.extend(ground())

    # ---- fachadas na calçada (lado +Z)
    facades = [
        dict(x=-13.6, w=6.4, h=9.4, d=5.0, col=COL["wall_d"], seed=11, floors=3,
             balcony_rows=(1,), shop=False),
        dict(x=-6.9, w=6.0, h=11.2, d=5.4, col=COL["wall_a"], seed=12, floors=3,
             balcony_rows=(1, 2), shop=False),
        dict(x=-0.6, w=6.2, h=6.9, d=4.6, col=COL["wall_b"], seed=13, floors=2,
             balcony_rows=(), shop=True),
        dict(x=5.6, w=6.0, h=9.2, d=5.2, col=COL["wall_c"], seed=14, floors=3,
             balcony_rows=(1,), shop=False),
        dict(x=12.1, w=6.4, h=8.2, d=4.8, col=COL["wall_e"], seed=15, floors=2,
             balcony_rows=(), shop=True),
        dict(x=-20.4, w=6.6, h=10.8, d=5.0, col=COL["wall_a"], seed=16, floors=3,
             balcony_rows=(1,), shop=False),
        dict(x=18.6, w=6.6, h=9.6, d=5.0, col=COL["wall_d"], seed=17, floors=3,
             balcony_rows=(2,), shop=False),
    ]
    for f in facades:
        parts.append(building(**f))

    # toldos: café (listrado vermelho) + loja
    aw = awning(3.4, 1.35, 0.0)
    aw.transform(translate(-0.6, 3.05, FACADE_Z - 0.02))
    parts.append(aw)
    aw2 = awning(3.2, 1.25, 0.0, c_a=(0.190, 0.330, 0.290), c_b=COL["awning_b"])
    aw2.transform(translate(12.1, 2.95, FACADE_Z - 0.02))
    parts.append(aw2)

    # placa do café presa na fachada
    for i, (px, py, pw) in enumerate([(-1.55, 3.55, 1.5)]):
        board = box((pw, 0.44, 0.10), bevel=0.12, seg=2)
        board.transform(translate(px, py, FACADE_Z - 0.10))
        board.paint(albedo=(0.105, 0.100, 0.095), rough=0.55)
        parts.append(board)
        stripe = box((pw * 0.74, 0.16, 0.12), bevel=0.12, seg=2)
        stripe.transform(translate(px, py, FACADE_Z - 0.135))
        stripe.paint(albedo=(0.940, 0.910, 0.820), rough=0.42)
        parts.append(stripe)

    # ---- mobiliário urbano (>= 18 elementos distintos no total)
    base.extend(parts)
    parts = []
    parts.append(streetlight(-4.1, -1.05, height=5.3, arm=1.10, side=1))
    parts.append(streetlight(7.3, -1.05, height=5.6, arm=1.10, side=1))
    for (tx, tz, tseed, th, tsf) in TREES:
        trunk, _canopy = tree_cached(tx, tz, tseed, th, tsf)
        parts.append(trunk)
    parts.append(bench(1.15, 2.85, yaw=np.pi))
    parts.append(trashcan(-2.35, 2.95))
    parts.append(hydrant(-5.35, -1.15))
    parts.append(signpost(9.15, -1.10))
    parts.append(planter(-3.35, 2.90, seed=41))
    parts.append(planter(8.05, 2.90, seed=42))
    parts.append(table_set(-1.55, 2.05, yaw=0.15))
    parts.append(table_set(1.35, 2.20, yaw=-0.35))

    # ---- carros na pista (profundidade / paralaxe)
    parts.append(car(-9.5, -6.2, yaw=0.0, col=COL["car_a"], scale_f=1.0))
    parts.append(car(6.6, -3.5, yaw=np.pi, col=COL["car_b"], scale_f=1.0))
    parts.append(car(-2.2, -9.6, yaw=0.0, col=(0.30, 0.30, 0.32), scale_f=1.02))

    # ---- blocos distantes (paralaxe, com neblina)
    r = _rng(seed)
    dist = [(-34.0, 46.0, 11.0, 12.0, 9.0, COL["dist_a"]),
            (-16.0, 60.0, 12.0, 16.0, 10.0, COL["dist_c"]),
            (2.0, 66.0, 14.0, 13.0, 10.0, COL["dist_b"]),
            (20.0, 50.0, 11.0, 17.0, 9.0, COL["dist_a"]),
            (40.0, 62.0, 13.0, 11.0, 9.0, COL["dist_c"]),
            (-52.0, 68.0, 14.0, 15.0, 10.0, COL["dist_b"]),
            (-40.0, -46.0, 13.0, 14.0, 10.0, COL["dist_a"]),
            (-14.0, -58.0, 15.0, 18.0, 11.0, COL["dist_b"]),
            (12.0, -52.0, 12.0, 15.0, 10.0, COL["dist_c"]),
            (36.0, -62.0, 14.0, 12.0, 10.0, COL["dist_a"]),
            (62.0, -44.0, 12.0, 16.0, 9.0, COL["dist_b"]),
            (-66.0, -40.0, 13.0, 13.0, 10.0, COL["dist_c"])]
    for i, (x, z, w, h, d, col) in enumerate(dist):
        parts.append(distant_block(x, z, w, h, d, col, 60 + i))

    # ---- quarteirão do outro lado da rua (fecha a vista e dá profundidade)
    far_row = [dict(x=-21.0, w=7.4, h=6.8, d=6.0, col=COL["wall_d"], seed=81,
                    floors=2, balcony_rows=(), shop=False),
               dict(x=-12.4, w=7.4, h=8.6, d=6.0, col=COL["wall_a"], seed=82,
                    floors=2, balcony_rows=(1,), shop=True),
               dict(x=-3.8, w=7.4, h=6.4, d=6.0, col=COL["wall_c"], seed=83,
                    floors=2, balcony_rows=(), shop=True),
               dict(x=4.8, w=7.4, h=8.2, d=6.0, col=COL["wall_b"], seed=84,
                    floors=2, balcony_rows=(1,), shop=False),
               dict(x=13.4, w=7.4, h=6.6, d=6.0, col=COL["wall_e"], seed=85,
                    floors=2, balcony_rows=(), shop=False)]
    for f in far_row:
        b = building(**f)
        b.transform(rot_y(np.pi))                    # vira a frontaria para +Z (para nós)
        b.transform(translate(0.0, 0.0, -17.2))
        parts.append(b)
    # calçada do outro lado
    sw2 = plane(56.0, 2.2, 14, 1)
    sw2.transform(translate(0.0, 0.0, -15.4))
    sw2.paint(albedo=COL["sidewalk"], rough=0.90)
    speckle(sw2, 0.09, 91, tint=0.05)
    parts.append(sw2)

    # ---- muro/guarda-corpo da calçada no fundo (fecha o horizonte chão)
    wall = box((70.0, 0.55, 0.30), bevel=0.05, seg=1)
    wall.transform(translate(0.0, 0.27, SIDEWALK_FAR - 0.15))
    wall.paint(albedo=(0.620, 0.590, 0.550), rough=0.90)
    speckle(wall, 0.06, 71)
    parts.append(wall)
    return base, parts


_TREE_CACHE = {}
TREES = [(-8.6, 2.55, 31, 3.7, 1.00),
         (3.1, 2.60, 32, 4.1, 1.05),
         (-15.4, 2.50, 33, 3.3, 0.90)]


def tree_cached(x, z, seed, height, scale_f):
    key = (x, z, seed)
    if key not in _TREE_CACHE:
        trunk, canopy = tree_split(seed=seed, height=height, scale_f=scale_f)
        trunk.transform(translate(x, 0.0, z))
        canopy.transform(translate(x, 0.0, z))
        _TREE_CACHE[key] = (trunk, canopy)
    return _TREE_CACHE[key]


def build_dynamic(t, sway=1.0):
    """Copas balançando com o vento (rotação em torno da base da copa)."""
    out = []
    for (x, z, seed, h, sf) in TREES:
        _trunk, canopy = tree_cached(x, z, seed, h, sf)
        ph = (seed % 7) * 0.9
        a = sway * (0.028 * np.sin(1.35 * t + ph) + 0.011 * np.sin(2.9 * t + ph * 1.7))
        c = canopy.copy()
        pivot = np.array([x, h * 0.62, z])
        c.transform(translate(*pivot) @ rot_x(a * 0.30) @ rot_z(a) @ translate(*(-pivot)))
        out.append(c)
    return out
