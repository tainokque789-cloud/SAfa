#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v2_scene.py — monta a cena: moto + piloto + capacete (hierarquia de peças, bevel
em tudo), cidade em 3 planos de profundidade e materiais PBR.
"""
import numpy as np
import v2_geom as g

# ---------------------------------------------------------------- materiais
# id : (albedo r,g,b, roughness, metal, emissive r,g,b, kind)
MAT = {}
def mat(i, alb, rough, metal, em=(0, 0, 0), kind="surf"):
    MAT[i] = dict(alb=alb, rough=rough, metal=metal, em=em, kind=kind)

M_PAINT   = 0
M_DARK    = 1
M_TIRE    = 2
M_RIM     = 3
M_CHROME  = 4
M_VISOR   = 5
M_HELMET  = 6
M_JACKET  = 7
M_GLOVE   = 8
M_LENS    = 9
M_TAIL    = 10
M_RAIL    = 11
M_CURB    = 12
M_BUILD   = 13
M_LAMP    = 14
M_NEON_M  = 15
M_NEON_C  = 16
M_GROUND  = 17
M_FORK    = 18
M_SEAT    = 19
M_GLASS   = 20

mat(M_PAINT,  (0.46, 0.045, 0.040), 0.26, 0.0)
mat(M_DARK,   (0.075, 0.085, 0.105), 0.38, 0.0)
mat(M_TIRE,   (0.028, 0.028, 0.031), 0.86, 0.0)
mat(M_RIM,    (0.20, 0.205, 0.22), 0.34, 1.0)
mat(M_CHROME, (0.46, 0.47, 0.49), 0.20, 1.0)
mat(M_VISOR,  (0.014, 0.022, 0.040), 0.05, 0.0)
mat(M_HELMET, (0.30, 0.315, 0.345), 0.36, 0.0)
mat(M_JACKET, (0.075, 0.082, 0.100), 0.48, 0.0)
mat(M_GLOVE,  (0.065, 0.068, 0.075), 0.60, 0.0)
mat(M_LENS,   (1.00, 0.94, 0.80), 0.20, 0.0, em=(3.1, 2.55, 1.85), kind="emis")
mat(M_TAIL,   (1.00, 0.10, 0.06), 0.30, 0.0, em=(6.0, 0.35, 0.22), kind="emis")
mat(M_RAIL,   (0.42, 0.44, 0.47), 0.34, 0.9)
mat(M_CURB,   (0.26, 0.26, 0.28), 0.70, 0.0)
mat(M_BUILD,  (0.055, 0.060, 0.075), 0.80, 0.0, kind="facade")
mat(M_LAMP,   (1.00, 0.72, 0.38), 0.40, 0.0, em=(9.0, 5.4, 2.4), kind="emis")
mat(M_NEON_M, (1.00, 0.15, 0.55), 0.30, 0.0, em=(7.0, 0.9, 3.4), kind="emis")
mat(M_NEON_C, (0.15, 0.80, 1.00), 0.30, 0.0, em=(0.9, 5.0, 7.0), kind="emis")
mat(M_GROUND, (0.030, 0.031, 0.036), 0.55, 0.0, kind="ground")
mat(M_FORK,   (0.55, 0.56, 0.58), 0.20, 1.0)
mat(M_SEAT,   (0.045, 0.045, 0.050), 0.72, 0.0)
mat(M_GLASS,  (0.05, 0.06, 0.08), 0.08, 0.0)

def lut():
    ids = sorted(MAT)
    n = max(ids) + 1
    alb = np.zeros((n, 3)); ro = np.zeros(n); me = np.zeros(n); em = np.zeros((n, 3))
    kind = np.zeros(n, np.int32)
    KINDS = {"surf": 0, "emis": 1, "facade": 2, "ground": 3}
    for i in ids:
        d = MAT[i]
        alb[i] = d["alb"]; ro[i] = d["rough"]; me[i] = d["metal"]
        em[i] = d["em"]; kind[i] = KINDS[d["kind"]]
    return alb, ro, me, em, kind

# ---------------------------------------------------------------- capacete
def helmet_profile(scale=1.0):
    """perfil de revolução do casco (não é esfera)."""
    prof = [(0.000, 0.150), (0.048, 0.146), (0.086, 0.132), (0.112, 0.104),
            (0.126, 0.068), (0.133, 0.026), (0.134, -0.014), (0.129, -0.048),
            (0.112, -0.070), (0.075, -0.082), (0.030, -0.086), (0.000, -0.087)]
    return [(r * scale, y * scale) for (r, y) in prof]

def helmet_shell():
    """casco: superelipsoide deformado (afina a mandíbula, alarga a coroa) + normais reais."""
    sx, sy, sz, e = 0.118, 0.132, 0.140, 0.56
    nu, nv = 28, 20
    u = np.linspace(-np.pi, np.pi, nu, endpoint=False)
    v = np.linspace(-np.pi / 2, np.pi / 2, nv)
    U, Vv = np.meshgrid(u, v)
    cu = np.sign(np.cos(U)) * np.abs(np.cos(U)) ** e; su = np.sign(np.sin(U)) * np.abs(np.sin(U)) ** e
    cv = np.sign(np.cos(Vv)) * np.abs(np.cos(Vv)) ** e; sv = np.sign(np.sin(Vv)) * np.abs(np.sin(Vv)) ** e
    X = sx * cv * cu; Y = sy * sv; Z = sz * cv * su
    yn = Y / sy
    taper = np.where(yn < 0, 1.0 + 0.20 * yn, 1.0 - 0.05 * yn)      # mandíbula estreita
    X = X * taper
    Z = Z * (1.0 + 0.06 * np.clip(yn, 0, 1)) * np.where(yn < 0, 1.0 + 0.16 * yn, 1.0)
    Y = Y * (1.0 - 0.05 * np.clip(-yn, 0, 1) ** 2)
    return g._grid_to_mesh(np.stack([X, Y, Z], -1), wrap_u=True, wrap_v=False)

def shell_radii(y, sx=0.118, sy=0.132, sz=0.140, e=0.56):
    """semieixos (rx, rz) da seção do casco em y — espelha EXATAMENTE a deformação do casco."""
    y = np.asarray(y, float)
    yn = y / sy
    a = np.clip(np.abs(yn), 0, 1) ** (1.0 / e)
    cv = np.sqrt(np.maximum(0.0, 1.0 - a * a)) ** e
    tx = np.where(yn < 0, 1.0 + 0.20 * yn, 1.0 - 0.05 * yn)
    zf = (1.0 + 0.06 * np.clip(yn, 0, 1)) * np.where(yn < 0, 1.0 + 0.16 * yn, 1.0)
    return sx * cv * tx, sz * cv * zf

def place(mesh, geo, mat, ao=1.0, t=(0, 0, 0), R=None):
    """adiciona UMA peça aplicando rotação e translação apenas nela (sem tocar no resto)."""
    V, N, T = geo
    V = np.asarray(V, float); N = np.asarray(N, float)
    if R is not None:
        V = V @ R.T; N = N @ R.T
    V = V + np.asarray(t, float)
    g.add(mesh, V, N, T, mat, ao)
    return mesh

def build_bike():
    """moto em espaço local (x dir, y cima, z frente), roda no chão y=0."""
    body = g.empty()
    AX = 0.323
    # ---- motor / chassi
    place(body, g.superellipsoid(0.150, 0.170, 0.270, 0.34, 14, 9), M_DARK, 0.55, (0, 0.625, 0.02))
    place(body, g.superellipsoid(0.170, 0.150, 0.205, 0.30, 14, 9), M_DARK, 0.50, (0, 0.505, 0.055))
    place(body, g.superellipsoid(0.128, 0.086, 0.120, 0.34, 12, 8), M_CHROME, 0.62, (0, 0.470, 0.115))
    place(body, g.superellipsoid(0.040, 0.100, 0.130, 0.30, 10, 6), M_DARK, 0.55, (0.168, 0.560, 0.010))
    place(body, g.superellipsoid(0.135, 0.090, 0.075, 0.32, 12, 7), M_DARK, 0.60, (0, 0.760, 0.075))
    # ---- tanque (curvo, bevel alto) e banco
    place(body, g.superellipsoid(0.180, 0.130, 0.300, 0.44, 18, 12), M_PAINT, 0.75, (0, 0.868, 0.185))
    place(body, g.superellipsoid(0.128, 0.046, 0.250, 0.36, 14, 8), M_SEAT, 0.70, (0, 0.858, -0.300))
    place(body, g.superellipsoid(0.108, 0.052, 0.135, 0.32, 12, 7), M_PAINT, 0.70, (0, 0.888, -0.660))
    # ---- carenagem frontal
    place(body, g.superellipsoid(0.150, 0.145, 0.100, 0.32, 14, 9), M_PAINT, 0.80, (0, 0.930, 0.618))
    # ---- garfo + mesas
    for sx in (-1, 1):
        place(body, g.capsule((sx * 0.104, 0.960, 0.605), (sx * 0.104, 0.350, 0.700), 0.029, 0.025, 10, 2),
              M_FORK, 0.80)
    place(body, g.superellipsoid(0.132, 0.028, 0.048, 0.30, 12, 6), M_DARK, 0.70, (0, 0.985, 0.632))
    place(body, g.superellipsoid(0.126, 0.026, 0.044, 0.30, 12, 6), M_DARK, 0.70, (0, 1.055, 0.570))
    # ---- guidão, punhos, manetes
    place(body, g.capsule((-0.310, 1.078, 0.548), (0.310, 1.078, 0.548), 0.016, 0.016, 8, 2), M_CHROME, 0.85)
    for sx in (-1, 1):
        place(body, g.capsule((sx * 0.250, 1.078, 0.548), (sx * 0.312, 1.078, 0.548), 0.023, 0.023, 8, 2), M_GLOVE, 0.60)
        place(body, g.capsule((sx * 0.300, 1.082, 0.565), (sx * 0.208, 1.092, 0.690), 0.008, 0.007, 6, 2), M_CHROME, 0.90)
        # retrovisor
        place(body, g.capsule((sx * 0.268, 1.092, 0.548), (sx * 0.352, 1.212, 0.520), 0.009, 0.009, 6, 2), M_DARK, 0.70)
        place(body, g.superellipsoid(0.044, 0.030, 0.015, 0.40, 12, 7), M_GLASS, 0.80,
              (sx * 0.356, 1.222, 0.518), R=g.rotz(np.radians(-sx * 14)))
    # ---- farol (lente) e lanterna
    place(body, g.disc(0.086, 0.020, 18, (0, 0, 0), 'z'), M_LENS, 1.0, (0, 0.932, 0.712))
    place(body, g.disc(0.070, 0.014, 14, (0, 0, 0), 'z'), M_DARK, 1.0, (0, 0.932, 0.700))
    place(body, g.superellipsoid(0.055, 0.032, 0.012, 0.35, 10, 6), M_TAIL, 0.90, (0, 0.888, -0.740))
    # ---- braço oscilante, pedaleiras, amortecedor, escape
    for sx in (-1, 1):
        place(body, g.capsule((sx * 0.096, 0.323, -0.725), (sx * 0.090, 0.500, -0.255), 0.023, 0.019, 8, 2), M_FORK, 0.65)
        place(body, g.capsule((sx * 0.190, 0.305, -0.150), (sx * 0.240, 0.305, -0.150), 0.012, 0.010, 6, 2), M_CHROME, 0.80)
    place(body, g.capsule((0, 0.855, -0.180), (0, 0.560, -0.360), 0.030, 0.026, 8, 2), M_CHROME, 0.60)
    place(body, g.capsule((0.150, 0.430, -0.120), (0.190, 0.372, -0.560), 0.030, 0.033, 8, 2), M_CHROME, 0.70)
    place(body, g.cylinder(0.046, 0.040, 0.300, 12, 'z', (0.196, 0.368, -0.700)), M_CHROME, 0.80)
    # ---- para-lamas (aros de seção reta, recortados do pneu)
    for (rr, zc, a0, a1, rad, mat) in ((0.352, 0.720, 14, 118, 0.026, M_PAINT),
                                       (0.352, -0.730, 62, 168, 0.024, M_PAINT)):
        aa = np.linspace(np.radians(a0), np.radians(a1), 8)
        for k in range(len(aa) - 1):
            p0 = (0.0, AX + rr * np.sin(aa[k]), zc + rr * np.cos(aa[k]))
            p1 = (0.0, AX + rr * np.sin(aa[k + 1]), zc + rr * np.cos(aa[k + 1]))
            place(body, g.capsule(p0, p1, rad, rad, 8, 2), mat, 0.85)
    # ---- disco dianteiro
    place(body, g.disc(0.146, 0.010, 18, (0, 0, 0), 'x'), M_RIM, 0.85, (0.070, AX, 0.718))
    return body

def build_wheel(front=True):
    """roda em espaço local, eixo x, centro na origem (gira em torno de x)."""
    w = g.empty()
    place(w, g.tire(R=0.245, r=0.078, seg_u=26 if front else 20, seg_v=12, grooves=24), M_TIRE, 0.80)
    place(w, g.lathe([(0.198, -0.055), (0.196, 0.055), (0.150, 0.055), (0.150, -0.055)], 20), M_RIM, 0.90,
          R=g.rotz(np.pi / 2))
    place(w, g.disc(0.090, 0.110, 14, (0, 0, 0), 'x'), M_CHROME, 0.90)
    if not front:
        place(w, g.disc(0.050, 0.150, 12, (0, 0, 0), 'x'), M_CHROME, 0.90)
    for k in range(5):
        a = k * np.pi * 2 / 5
        place(w, g.capsule((0, -0.170 * np.cos(a), -0.170 * np.sin(a)),
                           (0, 0.170 * np.cos(a), 0.170 * np.sin(a)), 0.011, 0.011, 6, 2), M_RIM, 0.80)
    return w

def build_rider():
    """piloto articulado (tronco, ombros, braços com luvas, pernas, capacete)."""
    b = g.empty()
    Rt = g.rotx(np.radians(-18))
    place(b, g.superellipsoid(0.178, 0.150, 0.138, 0.36, 16, 10), M_JACKET, 0.62, (0, 1.150, 0.030), R=Rt)
    place(b, g.superellipsoid(0.196, 0.115, 0.146, 0.34, 16, 10), M_JACKET, 0.62, (0, 1.300, 0.018), R=Rt)
    place(b, g.superellipsoid(0.214, 0.062, 0.112, 0.32, 14, 8), M_JACKET, 0.66, (0, 1.360, 0.058), R=Rt)
    place(b, g.superellipsoid(0.090, 0.070, 0.075, 0.40, 12, 8), M_JACKET, 0.70, (0, 1.352, -0.088), R=Rt)
    place(b, g.superellipsoid(0.168, 0.108, 0.128, 0.34, 12, 8), M_JACKET, 0.60, (0, 1.038, -0.138))
    place(b, g.capsule((-0.070, 1.398, 0.078), (0.070, 1.398, 0.078), 0.046, 0.046, 10, 2), M_JACKET, 0.75)
    for sx in (-1, 1):
        sh = (sx * 0.203, 1.348, 0.082); el = (sx * 0.266, 1.182, 0.330); gr = (sx * 0.262, 1.080, 0.548)
        place(b, g.capsule(sh, el, 0.060, 0.048, 10, 2), M_JACKET, 0.62)
        place(b, g.capsule(el, gr, 0.048, 0.039, 10, 2), M_JACKET, 0.62)
        place(b, g.superellipsoid(0.054, 0.050, 0.062, 0.36, 10, 6), M_GLOVE, 0.70, (sx * 0.266, 1.072, 0.556))
        hip = (sx * 0.132, 1.012, -0.122); knee = (sx * 0.202, 0.792, 0.215); ank = (sx * 0.198, 0.362, -0.012)
        place(b, g.capsule(hip, knee, 0.093, 0.074, 10, 2), M_JACKET, 0.60)
        place(b, g.capsule(knee, ank, 0.074, 0.057, 10, 2), M_JACKET, 0.58)
        place(b, g.capsule((sx * 0.198, 0.330, -0.070), (sx * 0.198, 0.300, 0.060), 0.055, 0.048, 10, 2), M_GLOVE, 0.55)
    place(b, g.capsule((0, 1.392, 0.092), (0, 1.452, 0.104), 0.050, 0.048, 10, 2), M_JACKET, 0.70)
    # ---- capacete: casco deformado + viseira curva + queixeira + aerofólio + ventilações
    helm = g.empty()
    place(helm, helmet_shell(), M_HELMET, 0.95)
    # viseira: banda cilíndrica rebaixada, cobrindo a frente entre a testa e a queixeira
    us = np.linspace(-1.34, 1.34, 21); vs = np.linspace(0, 1, 7)
    U, Vv = np.meshgrid(us, vs)
    ys = 0.056 - 0.128 * Vv
    rx, rz = shell_radii(ys)
    Pv = np.stack([(rx + 0.005) * np.sin(U), ys, (rz + 0.005) * np.cos(U)], -1)
    Vv2, Nn, Tt = g._grid_to_mesh(Pv, wrap_u=False, wrap_v=False)
    flip = np.einsum('ij,ij->i', Nn, Vv2 - np.array([0, 0.03, -0.02])) < 0
    Nn[flip] *= -1
    g.add(helm, Vv2, Nn, Tt, M_VISOR, 1.0)
    # moldura de borracha da viseira (guia cromática escura)
    for a0 in (-1.34, 1.34):
        yy = 0.056 - 0.128 * np.linspace(0, 1, 4)
        rx, rz = shell_radii(yy)
        pts = [(0.5 * (rx + rz) * np.sin(a0) + 0.002, y, 0.5 * (rx + rz) * np.cos(a0)) for rx, rz, y in
               zip(rx, rz, yy)]
        for k in range(3):
            place(helm, g.capsule(pts[k], pts[k + 1], 0.0075, 0.0075, 6, 2), M_DARK, 0.9)
    # queixeira (chin bar volumétrico, avança à frente da viseira)
    place(helm, g.superellipsoid(0.100, 0.050, 0.062, 0.34, 14, 8), M_HELMET, 0.90, (0, -0.070, 0.072))
    place(helm, g.superellipsoid(0.086, 0.030, 0.016, 0.30, 12, 7), M_DARK, 0.85, (0, -0.078, 0.128))
    # aerofólio traseiro + crista central
    place(helm, g.superellipsoid(0.058, 0.026, 0.042, 0.30, 12, 7), M_HELMET, 0.85, (0, 0.022, -0.128))
    place(helm, g.superellipsoid(0.019, 0.013, 0.100, 0.32, 10, 6), M_DARK, 0.90, (0, 0.129, 0.008))
    for sx in (-1, 1):
        place(helm, g.superellipsoid(0.010, 0.010, 0.070, 0.30, 8, 5), M_PAINT, 0.95, (sx * 0.052, 0.112, -0.010))
    # ventilações e saia inferior
    for sx in (-1, 1):
        place(helm, g.superellipsoid(0.030, 0.009, 0.048, 0.30, 10, 6), M_DARK, 0.9, (sx * 0.045, 0.120, 0.045))
        place(helm, g.capsule((sx * 0.108, -0.030, -0.020), (sx * 0.082, -0.088, 0.020), 0.008, 0.006, 6, 2), M_GLOVE, 0.8)
    place(helm, g.capsule((-0.074, -0.086, 0.012), (0.0, -0.112, 0.034), 0.006, 0.006, 6, 2), M_GLOVE, 0.80)
    place(helm, g.capsule((0.074, -0.086, 0.012), (0.0, -0.112, 0.034), 0.006, 0.006, 6, 2), M_GLOVE, 0.80)
    helm = g.xform(helm, R=g.rotx(np.radians(5)), t=(0, 1.572, 0.100))
    g.add(b, helm.V, helm.N, helm.T, 0, 1.0)
    b.M[-len(helm.T):] = helm.M
    return b

def build_city(seed=7):
    """prédios com recuos/sacadas + guard-rail + postes. 3 planos de profundidade."""
    rs = np.random.RandomState(seed)
    c = g.empty()
    def box(cx, cy, cz, sx, sy, sz, m, ao=1.0):
        place(c, g.superellipsoid(sx / 2, sy / 2, sz / 2, 0.06, 10, 6), m, ao, (cx, cy, cz))
    # ---- prédios nas duas laterais, com recuos (2 volumes) e recuo de esquina
    for i in range(9):
        side = -1 if i % 2 == 0 else 1
        x = side * (13.0 + rs.rand() * 9.0)
        z = -14.0 + i * 11.5 + rs.rand() * 3.0
        h = 16.0 + rs.rand() * 30.0
        w = 7.0 + rs.rand() * 5.5
        d = 8.0 + rs.rand() * 6.0
        box(x, h / 2, z, w, h, d, M_BUILD, 1.0)
        # recuo superior (setback)
        if rs.rand() > 0.45:
            box(x + side * 1.2, h + 4.0, z + 0.8, w * 0.62, 8.0, d * 0.7, M_BUILD, 1.0)
    # ---- prédios distantes (background, sem detalhe mas com fachada)
    for i in range(6):
        x = -60 + i * 24 + rs.rand() * 8
        z = 95 + rs.rand() * 55
        h = 34 + rs.rand() * 40
        box(x, h / 2, z, 16 + rs.rand() * 10, h, 14, M_BUILD, 1.0)
    # ---- letreiros neon (midground)
    for (x, y, z, m) in ((5.2, 3.4, 9.0, M_NEON_M), (-6.0, 4.1, 17.0, M_NEON_C),
                         (4.6, 2.8, 33.0, M_NEON_C)):
        place(c, g.superellipsoid(0.10, 1.5, 0.06, 0.25, 8, 5), m, 1.0, (x, y, z))
    # ---- guard-rail à direita (foreground/midground)
    for i in range(9):
        z = -6 + i * 2.6
        g.add(c, *g.capsule((3.95, 0.0, z), (3.95, 1.02, z), 0.045, 0.035, 6, 2), M_RAIL, 0.8)
    g.add(c, *g.capsule((3.95, 0.98, -6), (3.95, 0.98, 16.8), 0.052, 0.052, 8, 2), M_RAIL, 0.85)
    g.add(c, *g.capsule((3.95, 0.62, -6), (3.95, 0.62, 16.8), 0.038, 0.038, 8, 2), M_RAIL, 0.8)
    # ---- postes com luminária (braço + cabeça emissiva)
    for z in (5.0, 15.0, 26.0, 38.0):
        x = 4.55
        g.add(c, *g.capsule((x, 0.0, z), (x, 4.75, z), 0.075, 0.055, 8, 2), M_RAIL, 0.9)
        g.add(c, *g.capsule((x, 4.75, z), (x - 1.15, 4.95, z), 0.045, 0.040, 6, 2), M_RAIL, 1.0)
        place(c, g.superellipsoid(0.20, 0.075, 0.30, 0.35, 10, 6), M_LAMP, 1.0, (x - 1.30, 4.93, z))
    # ---- meio-fio + sarjeta (bevel por perfil, não caixa nua)
    for side in (-1, 1):
        x = side * 4.70
        seg = 14
        zs = np.linspace(-30, 70, seg)
        top = np.stack([np.full(seg, x), np.full(seg, 0.145), zs], -1)
        inn = np.stack([np.full(seg, x - side * 0.15), np.full(seg, 0.145), zs], -1)
        bot = np.stack([np.full(seg, x - side * 0.15), np.full(seg, 0.0), zs], -1)
        for a, b in ((top, inn), (inn, bot)):
            v, n, t = g.quad_strip(a, b)
            g.add(c, v, n, t, M_CURB, 0.9)
    return c

def build_all():
    bike = g.merge(build_bike(), build_rider())
    wf = build_wheel(True)
    wr = build_wheel(False)
    city = build_city()
    return dict(body=bike, wheel_f=wf, wheel_r=wr, city=city)

if __name__ == "__main__":
    d = build_all()
    for k, v in d.items():
        print(f"{k:8s} V={len(v.V):5d} T={len(v.T):5d}")
    print("total tris:", sum(len(v.T) for v in d.values()))
