"""Cenário: sala técnica, ar-condicionado com grelha móvel, duto, piso molhado."""
import numpy as np
from ..engine.geom import (plane, box, tube, sphere, torus, grid_mesh, noise2)
from ..engine.raster import merge
from ..engine.mat3 import norm, F32

X0, X1 = -2.15, 2.15      # laterais
Y0, Y1 = 0.0, 2.78        # piso / teto
Z0, Z1 = -1.95, 2.10      # parede técnica / parede atrás da câmera

AC_X = -0.48
AC_Y = 2.04
AC_Z = -1.82              # centro do aparelho
AC_W, AC_H, AC_D = 1.02, 0.34, 0.24
AC_FRONT = AC_Z + AC_D * 0.5

M_FLOOR, M_WALL, M_METAL, M_POLY, M_EMIS, M_MISC, M_CEIL = 1, 2, 3, 4, 5, 6, 7

CONCRETE = (0.048, 0.054, 0.064)
FLOOR_BASE = (0.030, 0.036, 0.048)


def _wall_noise(P, amp=0.010, freq=7.0, seed=1.0):
    return noise2(P[..., 0] * freq, P[..., 1] * freq * 1.3, seed=seed) * amp


def build_room(t=0.0):
    out = []
    # --- piso molhado: rugosidade por poças (0,12 a 0,65) -------------------
    nf = 46
    a = np.linspace(X0, X1, nf)[:, None, None]
    b = np.linspace(Z0, Z1, nf)[None, :, None]
    P = np.zeros((nf, nf, 3), F32)
    P[..., 0] = np.broadcast_to(a[:, 0, 0][:, None], (nf, nf))
    P[..., 2] = np.broadcast_to(b[0, :, 0][None, :], (nf, nf))
    X = P[..., 0]; Z = P[..., 2]
    n1 = noise2(X * 2.2, Z * 2.0, seed=3.0)
    n2 = noise2(X * 6.5 + 3.0, Z * 5.2, seed=8.0)
    wet = np.clip(0.5 + 0.5 * (n1 * 0.8 + n2 * 0.45), 0, 1)
    # poças rasas: máscara suave
    pud = np.clip((n1 * 0.9 + n2 * 0.35 - 0.12) * 1.7, 0, 1)
    rough = (0.65 - 0.53 * pud).astype(F32)
    streak = np.clip(1.0 - (np.abs(AC_X) * 0 + np.abs(X - AC_X) * 1.1), 0, 1) * \
        np.clip((Z - Z0) / 0.9, 0, 1) * 0.0
    alb = np.stack([
        np.full_like(X, FLOOR_BASE[0]), np.full_like(X, FLOOR_BASE[1]),
        np.full_like(X, FLOOR_BASE[2])], -1)
    alb = alb * (1.0 - 0.45 * pud[..., None]) + 0.010 * wet[..., None]
    floor = grid_mesh(P, alb=alb, rough=rough, metal=0.02, mid=M_FLOOR,
                      want=(0, 1, 0), cull=False)
    out.append(floor)

    # faixa de condensação junto à parede técnica
    cond = plane((X0, 0.004, Z0), (X1 - X0, 0, 0), (0, 0, 0.42), 30, 6,
                 alb=(0.040, 0.050, 0.062), rough=0.14, metal=0.03, mid=M_FLOOR,
                 cull=False)
    out.append(cond)

    # --- paredes ----------------------------------------------------------
    nx, ny = 34, 22
    a = np.linspace(X0, X1, nx)[:, None, None]
    b = np.linspace(Y0, Y1, ny)[None, :, None]
    Pw = np.stack([np.broadcast_to(a, (nx, ny, 1))[..., 0],
                   np.broadcast_to(b, (nx, ny, 1))[..., 0],
                   np.full((nx, ny), Z0, F32)], -1)
    bump = _wall_noise(Pw, 0.012, 6.0, seed=2.0)
    Pm = Pw.copy()
    Pm[..., 2] += bump
    base = np.array(CONCRETE, F32)
    shade_v = np.clip(0.62 + 0.55 * (Pm[..., 1] / Y1), 0.5, 1.15)
    alb = base[None, None, :] * shade_v[..., None] * (1.0 + 0.22 * _wall_noise(Pw, 1.0, 3.0, 5.0)[..., None])
    out.append(grid_mesh(Pm, alb=alb, rough=0.78, metal=0.0, mid=M_WALL, want=(0, 0, 1)))

    # paredes laterais
    for sx, want in ((X0, (1, 0, 0)), (X1, (-1, 0, 0))):
        a = np.linspace(Z0, Z1, 26)[:, None, None]
        b = np.linspace(Y0, Y1, 18)[None, :, None]
        Pw = np.stack([np.full((26, 18), sx, F32),
                       np.broadcast_to(b, (26, 18, 1))[..., 0] + np.zeros((26, 18), F32),
                       np.broadcast_to(a, (26, 18, 1))[..., 0] + np.zeros((26, 18), F32)], -1)
        alb = np.array(CONCRETE, F32)[None, None, :] * (0.75 + 0.3 * (Pw[..., 1:2] / Y1))
        out.append(grid_mesh(Pw, alb=alb, rough=0.78, metal=0.0, mid=M_WALL, want=want))

    # teto
    a = np.linspace(X0, X1, 14)[:, None, None]
    b = np.linspace(Z0, Z1, 14)[None, :, None]
    Pt = np.stack([np.broadcast_to(a, (14, 14, 1))[..., 0] + np.zeros((14, 14), F32),
                   np.full((14, 14), Y1, F32),
                   np.broadcast_to(b, (14, 14, 1))[..., 0] + np.zeros((14, 14), F32)], -1)
    out.append(grid_mesh(Pt, alb=(0.030, 0.033, 0.040), rough=0.85, metal=0.0,
                         mid=M_CEIL, want=(0, -1, 0)))

    # --- detalhes da parede técnica --------------------------------------
    # painéis rebaixados
    for cx, cy, w, h in ((-1.62, 1.45, 0.66, 0.9), (0.95, 1.15, 0.52, 1.5),
                         (1.62, 2.35, 0.5, 0.45)):
        out.append(box((cx, cy, Z0 + 0.012), (w, h, 0.024),
                       alb=(0.042, 0.047, 0.056), rough=0.72, metal=0.05, mid=M_WALL))
        out.append(box((cx, cy, Z0 + 0.001), (w + 0.045, h + 0.045, 0.014),
                       alb=(0.032, 0.036, 0.043), rough=0.8, metal=0.02, mid=M_WALL))

    # tubulações verticais + clamps
    for x, r, tilt in ((0.30, 0.038, 0.02), (0.44, 0.030, -0.01), (1.06, 0.026, 0.0),
                       (1.19, 0.026, 0.012)):
        path = np.array([[x + tilt * y / Y1, y, Z0 + 0.075] for y in np.linspace(0.06, Y1, 9)], F32)
        out.append(tube(path, r, sides=9, cap0=False, cap1=False,
                        alb=(0.115, 0.122, 0.132), rough=0.38, metal=0.72, mid=M_METAL))
        for ylog in (0.55, 1.35, 2.05):
            out.append(box((x + tilt * ylog / Y1, ylog, Z0 + 0.075), (r * 3.1, 0.05, 0.05),
                           alb=(0.075, 0.080, 0.088), rough=0.45, metal=0.6, mid=M_METAL))
    # tubo horizontal
    path = np.array([[x, 1.02, Z0 + 0.075] for x in np.linspace(0.24, 2.1, 7)], F32)
    out.append(tube(path, 0.030, sides=9, cap0=False, cap1=False,
                    alb=(0.105, 0.112, 0.122), rough=0.40, metal=0.7, mid=M_METAL))

    # caixa de comando elétrica
    out.append(box((1.45, 1.62, Z0 + 0.05), (0.30, 0.38, 0.10),
                   alb=(0.060, 0.064, 0.070), rough=0.42, metal=0.35, mid=M_MISC))
    for i in range(3):
        out.append(box((1.45 + (i - 1) * 0.08, 1.48, Z0 + 0.105), (0.045, 0.045, 0.012),
                       alb=(0.040, 0.043, 0.048), rough=0.3, metal=0.5, mid=M_MISC))

    # luminária quente na parede esquerda (motiva a key 4800 K)
    out.append(box((X0 + 0.02, 1.98, -0.30), (0.03, 0.30, 0.52),
                   alb=(0.08, 0.08, 0.09), rough=0.5, metal=0.4, mid=M_MISC))
    out.append(box((X0 + 0.035, 1.98, -0.30), (0.012, 0.22, 0.44),
                   emis=(3.4, 2.75, 1.85), alb=(0.2, 0.2, 0.2), rough=0.4, mid=M_EMIS))

    # viga/vigota no teto (silhueta de profundidade)
    out.append(box((1.55, Y1 - 0.12, 0.2), (0.22, 0.24, 4.0),
                   alb=(0.075, 0.082, 0.095), rough=0.75, metal=0.1, mid=M_CEIL))
    return out


def build_unit(grille=0.0, flap=0.0, led=(1.0, 0.45, 0.15), led_power=2.2, jitter=0.0):
    """Aparelho de ar-condicionado de parede; grille/flap em 0..1."""
    out = []
    cy = AC_Y + jitter * 0.004
    body = box((AC_X, cy, AC_Z), (AC_W, AC_H, AC_D),
               alb=(0.255, 0.263, 0.268), rough=0.34, metal=0.10, mid=M_POLY)
    out.append(body)
    # frente levemente curvada (perfil suave)
    out.append(box((AC_X, cy, AC_FRONT + 0.006), (AC_W * 0.97, AC_H * 0.80, 0.016),
                   alb=(0.285, 0.294, 0.298), rough=0.30, metal=0.12, mid=M_POLY))
    # moldura da grelha
    out.append(box((AC_X, cy - 0.085, AC_FRONT + 0.012),
                   (AC_W * 0.90, AC_H * 0.44, 0.014),
                   alb=(0.46, 0.475, 0.48), rough=0.40, metal=0.18, mid=M_POLY))
    # aletas que abrem
    n = 6
    for i in range(n):
        yy = cy - 0.055 - i * 0.038
        ang = grille * (0.55 - i * 0.045)
        w = AC_W * 0.86
        slat = box((0.0, 0.0, 0.0), (w, 0.013, 0.052),
                   alb=(0.24, 0.250, 0.256), rough=0.33, metal=0.22, mid=M_POLY)
        from ..engine.raster import xform
        from ..engine.mat3 import rot_x
        slat = xform(slat, R=rot_x(ang), t=(AC_X, yy, AC_FRONT + 0.028 - 0.008 * grille))
        out.append(slat)
    # flap/louver inferior que abre para baixo
    from ..engine.raster import xform
    from ..engine.mat3 import rot_x
    hinge = np.array([AC_X, cy - AC_H * 0.46, AC_FRONT + 0.02], F32)
    louv = box((0.0, 0.0, 0.0), (AC_W * 0.93, 0.012, 0.20),
               alb=(0.270, 0.279, 0.284), rough=0.32, metal=0.12, mid=M_POLY)
    out.append(xform(louv, R=rot_x(-0.15 - flap * 0.95), t=hinge + np.array([0, -0.085, 0.07], F32)))
    # núcleo frio que aparece quando a grelha abre
    out.append(box((AC_X, cy - 0.055, AC_FRONT + 0.001), (AC_W * 0.80, AC_H * 0.30, 0.010),
                   emis=tuple(np.array([0.30, 0.78, 1.0], F32) * (1.2 + 5.0 * grille)),
                   alb=(0.05, 0.05, 0.06), rough=0.3, mid=M_EMIS))
    # LED/visor
    out.append(box((AC_X + AC_W * 0.30, cy + 0.085, AC_FRONT + 0.020), (0.12, 0.030, 0.010),
                   alb=(0.05, 0.05, 0.06), rough=0.25, metal=0.0, mid=M_MISC))
    out.append(box((AC_X + AC_W * 0.30, cy + 0.085, AC_FRONT + 0.027), (0.085, 0.016, 0.006),
                   emis=tuple(np.asarray(led, F32) * led_power), alb=(0.05, 0.05, 0.05),
                   rough=0.2, mid=M_EMIS))
    # grade lateral de entrada
    for i in range(5):
        out.append(box((AC_X - AC_W * 0.5 - 0.002, cy + 0.06 - i * 0.03, AC_Z + 0.02),
                       (0.010, 0.012, AC_D * 0.70),
                       alb=(0.30, 0.31, 0.32), rough=0.4, metal=0.3, mid=M_POLY))
    # suportes
    for sx in (-1, 1):
        out.append(box((AC_X + sx * AC_W * 0.36, cy - AC_H * 0.55, AC_Z + 0.02),
                       (0.05, 0.03, 0.16), alb=(0.082, 0.087, 0.094), rough=0.45,
                       metal=0.55, mid=M_METAL))
    return out


def build_duct():
    out = []
    # duto vertical até o teto
    y0, y1 = AC_Y + AC_H * 0.5 + 0.01, Y1
    out.append(box((AC_X, (y0 + y1) / 2, AC_Z), (0.30, y1 - y0, 0.28),
                   alb=(0.165, 0.174, 0.186), rough=0.36, metal=0.80, mid=M_METAL))
    for yy in (y0 + 0.06, y1 - 0.10):
        out.append(box((AC_X, yy, AC_Z), (0.345, 0.045, 0.325),
                       alb=(0.135, 0.143, 0.153), rough=0.42, metal=0.78, mid=M_METAL))
    # ramal horizontal junto ao teto
    out.append(box((0.55, Y1 - 0.20, AC_Z), (2.05, 0.26, 0.26),
                   alb=(0.150, 0.158, 0.170), rough=0.38, metal=0.78, mid=M_METAL))
    for xx in (-0.1, 1.0, 1.5):
        out.append(box((xx, Y1 - 0.20, AC_Z), (0.04, 0.29, 0.29),
                       alb=(0.125, 0.132, 0.142), rough=0.45, metal=0.72, mid=M_METAL))
    return out


def build_all(grille=0.0, flap=0.0, led=(1.0, 0.45, 0.15), led_power=2.2, jitter=0.0, t=0.0):
    return merge(build_room(t) + build_unit(grille, flap, led, led_power, jitter) + build_duct())
