"""Protagonista estilizado com proporção realista (1:7,5), esqueleto FK,
rosto com olhos/íris/pálpebras/sobrancelhas/boca e mãos com cinco dedos articulados."""
import numpy as np
from ..engine.geom import grid_mesh, sphere, patch_sphere, disc, torus, box, noise2
from ..engine.raster import merge, xform
from ..engine.mat3 import norm, rot_x, rot_y, rot_z, F32

# ---- proporções (metros) ---------------------------------------------------
TOTAL = 1.72
HIP_Y, CHEST_Y, NECK_Y = 0.945, 1.245, 1.435
HEAD_C = np.array([0.0, 1.560, 0.004], F32)
HEAD_RX, HEAD_RY, HEAD_RZ = 0.0755, 0.1115, 0.0955
UPPER, FORE, PALM = 0.288, 0.252, 0.090
THIGH, SHANK, ANKLE_Y = 0.440, 0.415, 0.086
SHOULDER_X, HIP_X = 0.176, 0.090
EYE_C = np.array([0.0305, 0.0105, -0.0762], F32)

# ---- materiais -------------------------------------------------------------
SKIN = (0.300, 0.196, 0.158)
SKIN_D = (0.230, 0.140, 0.115)
LIP = (0.245, 0.098, 0.092)
JACKET = (0.024, 0.026, 0.032)
SHIRT = (0.050, 0.053, 0.058)
PANTS = (0.022, 0.024, 0.030)
HAIR = (0.013, 0.011, 0.011)
EYEW = (0.70, 0.70, 0.68)
IRIS = (0.075, 0.145, 0.200)
PUPIL = (0.010, 0.010, 0.012)
METALC = (0.45, 0.47, 0.50)
MARKC = np.array([0.49, 0.83, 0.99], F32)

M_SKIN, M_JACKET, M_SHIRT, M_PANTS, M_HAIR, M_EYE, M_METAL, M_MARK = 20, 21, 22, 23, 24, 25, 26, 27


def _frame(d):
    d = norm(np.asarray(d, F32))
    ref = np.array([0.0, 1.0, 0.0], F32) if abs(d[1]) < 0.92 else np.array([1.0, 0.0, 0.0], F32)
    u = norm(np.cross(d, ref))
    v = np.cross(d, u)
    return u, v


def rot_about(v, axis, ang):
    axis = norm(np.asarray(axis, F32))
    c, s = np.cos(ang), np.sin(ang)
    return v * c + np.cross(axis, v) * s + axis * np.dot(axis, v) * (1 - c)


def seg(p0, p1, r0, r1, nu=6, nv=10, squash=1.0, fold=0.0, seed=1.0, bulge=0.0,
        bulge_at=0.5, caps=(True, True), alb=SKIN, rough=0.55, metal=0.0,
        emis=(0, 0, 0), mid=M_SKIN, cull=True, prof=None, squash_axis=None):
    p0 = np.asarray(p0, F32); p1 = np.asarray(p1, F32)
    axis = p1 - p0
    L = float(np.linalg.norm(axis))
    d = axis / max(L, 1e-6)
    if squash_axis is None:
        u, v = _frame(d)
    else:
        u = norm(np.asarray(squash_axis, F32))
        v = norm(np.cross(d, u))
    s = np.linspace(0.0, 1.0, nu)[:, None]
    if prof is None:
        ang = np.linspace(0, 2 * np.pi, nv, endpoint=False)[None, :]
        pr_u, pr_v = np.cos(ang), np.sin(ang)
    else:
        pr = np.asarray(prof, F32)
        pr_u, pr_v = pr[None, :, 0], pr[None, :, 1]
    base = r0 + (r1 - r0) * s
    if bulge:
        base = base * (1.0 + bulge * np.exp(-((s - bulge_at) ** 2) / 0.11))
    r = base
    if fold:
        r = r * (1.0 + fold * noise2(s * 6.5, pr_u * 2.2, seed))
    ring = (p0[None, None, :] + d[None, None, :] * (L * s)[..., None]
            + u[None, None, :] * (r * pr_u * squash)[..., None]
            + v[None, None, :] * (r * pr_v)[..., None])
    parts = []
    if caps[0]:
        rings = []
        for f in (0.78, 0.48):
            rr = np.sqrt(max(1 - f * f, 0.05))
            rings.append(p0[None, None, :] - d[None, None, :] * (base[0, 0] * f)
                         + u[None, None, :] * (base[0, 0] * rr * pr_u * squash)[..., None]
                         + v[None, None, :] * (base[0, 0] * rr * pr_v)[..., None])
        rings.append(np.repeat((p0 - d * base[0, 0])[None, None, :], nv, 1))
        parts.append(np.concatenate(rings, 0))
    parts.append(ring)
    if caps[1]:
        rings = []
        for f in (0.78, 0.48):
            rr = np.sqrt(max(1 - f * f, 0.05))
            rings.append(p1[None, None, :] + d[None, None, :] * (base[-1, 0] * f)
                         + u[None, None, :] * (base[-1, 0] * rr * pr_u * squash)[..., None]
                         + v[None, None, :] * (base[-1, 0] * rr * pr_v)[..., None])
        rings.append(np.repeat((p1 + d * base[-1, 0])[None, None, :], nv, 1))
        parts.append(np.concatenate(rings, 0))
    P = np.concatenate(parts, 0)
    return grid_mesh(P, alb=alb, rough=rough, metal=metal, emis=emis, mid=mid, cull=cull)


def loft(centers, radii_x, radii_z, angles, profile_pow=2.0, alb=SKIN, rough=0.6,
         metal=0.0, emis=(0, 0, 0), mid=M_SKIN, fold=0.0, seed=2.0, cull=True,
         frames=None):
    k = len(centers)
    cen = np.asarray(centers, F32)
    a = np.asarray(angles, F32)[None, :]
    ca, sa = np.cos(a), np.sin(a)
    p = 2.0 / max(profile_pow, 1e-3)
    ca = np.sign(ca) * np.abs(ca) ** p
    sa = np.sign(sa) * np.abs(sa) ** p
    if frames is None:
        us = np.tile(np.array([1.0, 0.0, 0.0], F32), (k, 1))
        vs = np.tile(np.array([0.0, 0.0, 1.0], F32), (k, 1))
    else:
        us = np.stack([f[0] for f in frames]); vs = np.stack([f[1] for f in frames])
    rx = np.asarray(radii_x, F32).reshape(k, 1)
    rz = np.asarray(radii_z, F32).reshape(k, 1)
    if fold:
        mod = 1.0 + fold * noise2(np.linspace(0, 6.28, k)[:, None] * 1.2, a * 2.4, seed)
    else:
        mod = 1.0
    P = (cen[:, None, :] + us[:, None, :] * (rx * sa * mod)[..., None]
         + vs[:, None, :] * (-rz * ca * mod)[..., None])
    return grid_mesh(P, alb=alb, rough=rough, metal=metal, emis=emis, mid=mid, cull=cull)


def head_deform(Pu):
    """Esfera unitária -> cabeça estilizada (crânio, mandíbula, órbitas, maçãs)."""
    x, y, z = Pu[..., 0], Pu[..., 1], Pu[..., 2]
    t = np.clip(-y, 0, 1)
    width = 1.0 - 0.40 * t ** 1.9
    depth = 1.0 - 0.13 * t ** 2.0
    X = x * HEAD_RX * width
    Z = z * HEAD_RZ * depth
    Y = y * HEAD_RY
    # testa levemente inclinada
    Z = Z + 0.009 * np.clip(y, 0, 1) ** 2 * (z < 0)
    # queixo projetado
    chin = np.exp(-((y + 0.80) / 0.24) ** 2) * np.clip(-z, 0, 1)
    Z = Z - 0.011 * chin
    Y = Y - 0.003 * np.exp(-((y + 0.95) / 0.12) ** 2)
    # maçãs do rosto
    cheek = np.exp(-((y + 0.13) / 0.22) ** 2 - ((np.abs(x) - 0.64) / 0.28) ** 2)
    X = X + np.sign(x) * 0.0045 * cheek
    Z = Z - 0.0025 * cheek * (z < 0)
    # órbitas
    for sx in (-1.0, 1.0):
        dx = (X - sx * 0.0315) / 0.0265
        dy = (Y - 0.0125) / 0.0205
        Z = Z + 0.0060 * np.exp(-(dx * dx + dy * dy)) * (z < 0)
    # arco superciliar
    brow = np.exp(-((Y - 0.0425) / 0.0145) ** 2) * np.clip(np.abs(X) / 0.048, 0, 1)
    Z = Z - 0.0045 * brow * (z < 0)
    # mandíbula: colapsa o polo inferior em queixo curto
    tj = np.clip((-y - 0.72) / 0.28, 0, 1) ** 1.2
    Y = Y * (1 - tj) + (-0.0835) * tj
    X = X * (1 - 0.45 * tj)
    Z = Z * (1 - 0.30 * tj) - 0.010 * tj * (z < 0)
    # plano facial: achata a frente para os traços assentarem
    front = np.clip(-z, 0, 1) ** 0.6
    win = np.exp(-((X / 0.090) ** 2 + ((Y + 0.010) / 0.095) ** 2)) * front
    Z = Z + (Z * 0.0 - 0.0885 - Z) * np.clip(win * 0.62, 0, 0.75)
    # têmporas recuadas
    temp = np.exp(-((Y - 0.030) / 0.05) ** 2) * np.clip((np.abs(x) - 0.72) / 0.3, 0, 1)
    X = X * (1.0 - 0.05 * temp)
    return np.stack([X, Y, Z], -1)


_SURF = None


def _surf_grid():
    """Amostragem densa da metade frontal do crânio (para ancorar traços)."""
    global _SURF
    if _SURF is None:
        nu, nv = 260, 300
        th = np.linspace(0.02, np.pi - 0.02, nu)[:, None]
        ph = np.linspace(np.pi, 2 * np.pi, nv)[None, :]
        x = np.sin(th) * np.cos(ph)
        z = np.sin(th) * np.sin(ph)
        y = np.cos(th) * np.ones_like(x)
        P = head_deform(np.stack([x, y, z], -1))
        _SURF = (P[..., 0].ravel(), P[..., 1].ravel(), P[..., 2].ravel())
    return _SURF


def front_z(x, y):
    """z da superfície frontal do crânio em (x, y) local (negativo = frente)."""
    X, Y, Z = _surf_grid()
    d = (X - x) ** 2 + (Y - y) ** 2
    return float(Z[int(np.argmin(d))])


def build_head(pose):
    out = []
    hc = HEAD_C
    out.append(xform(sphere(1.0, 30, 38, deform=head_deform, alb=SKIN, rough=0.50, mid=M_SKIN),
                     t=hc))
    lids = float(np.clip(pose.get("lids", 1.0), 0.0, 1.0))
    brow_ang = float(pose.get("brow", 0.0))
    brow_up = float(pose.get("brow_up", 0.0))
    mouth = float(pose.get("mouth", 0.0))
    jaw = float(pose.get("jaw", 0.0))
    gaze = np.asarray(pose.get("gaze", (0.0, 0.0)), F32)

    for side in (-1, 1):
        ez = front_z(side * 0.0315, 0.0115) + 0.0080
        ec = hc + np.array([side * 0.0315, 0.0115, ez], F32)
        out.append(xform(sphere(0.0137, 16, 20, alb=EYEW, rough=0.13, mid=M_EYE), t=ec))
        lk = np.array([gaze[0] * 0.0036, gaze[1] * 0.0030, -0.0139], F32)
        nrm_eye = norm(np.array([gaze[0] * 0.35, gaze[1] * 0.35, -1.0], F32))
        out.append(disc(0.0062, 20, 3, center=ec + lk, normal=nrm_eye, alb=IRIS,
                        rough=0.34, mid=M_EYE, cull=False))
        out.append(disc(0.0027, 14, 3, center=ec + lk * 1.03 + nrm_eye * 0.0006,
                        normal=nrm_eye, alb=PUPIL, rough=0.22, mid=M_EYE, cull=False))
        out.append(disc(0.0015, 8, 2, center=ec + lk * 0.99 + np.array(
            [-side * 0.0034, 0.0036, -0.0018], F32), normal=nrm_eye,
            emis=(1.1, 1.05, 0.95), alb=(1, 1, 1), rough=0.20, mid=M_EYE, cull=False))
        up_th1 = 1.02 - (1.0 - lids) * 0.85
        out.append(xform(patch_sphere(0.0151, 0.02, max(up_th1, 0.05),
                                      -np.pi / 2 - 1.55, -np.pi / 2 + 1.55,
                                      9, 18, alb=SKIN, rough=0.48, mid=M_SKIN), t=ec))
        out.append(xform(patch_sphere(0.0151, 2.16 - (1.0 - lids) * 0.10, 3.14,
                                      -np.pi / 2 - 1.4, -np.pi / 2 + 1.4,
                                      7, 16, alb=SKIN, rough=0.48, mid=M_SKIN), t=ec))
        # sobrancelha espessa sobre arco
        pts = []
        for i in range(6):
            f = i / 5.0
            xx = side * (0.0175 + f * 0.0455)
            yy = 0.0450 + 0.0055 * np.sin(f * 2.2) - brow_up * 0.0075 \
                + brow_ang * (f - 0.20) * 0.015
            zz = front_z(xx, yy) - 0.0012 + 0.0170 * f * f
            pts.append(hc + np.array([xx, yy, zz], F32))
        pts = np.array(pts, F32)
        for i in range(5):
            r0 = 0.0046 - 0.0006 * i
            out.append(seg(pts[i], pts[i + 1], r0, r0 * 0.90, nu=3, nv=8, squash=0.40,
                           alb=HAIR, rough=0.58, mid=M_HAIR, caps=(False, False),
                           squash_axis=(0, 1, 0)))

    # nariz
    z0 = front_z(0.0, 0.030)
    zt = front_z(0.0, -0.020)
    npts = np.array([hc + np.array([0.0, 0.030 - f * 0.050,
                                    (z0 * (1 - f) + zt * f) - 0.0100 * np.sin(f * 1.30) ** 1.3],
                                   F32) for f in np.linspace(0, 1, 6)], F32)
    for i in range(5):
        r0 = 0.0048 + 0.0030 * (i / 4.0) ** 0.8
        out.append(seg(npts[i], npts[i + 1], r0, r0 + 0.0026, nu=3, nv=10, squash=0.92,
                       alb=SKIN, rough=0.46, mid=M_SKIN, caps=(i == 0, False)))
    out.append(xform(sphere(0.0105, 12, 14, alb=SKIN, rough=0.46, mid=M_SKIN),
                     s=(1.05, 0.78, 1.0), t=hc + np.array([0, -0.0200, zt - 0.0180], F32)))
    for side in (-1, 1):
        out.append(xform(sphere(0.0082, 9, 12, alb=SKIN, rough=0.46, mid=M_SKIN),
                         s=(1.0, 0.80, 1.0),
                         t=hc + np.array([side * 0.0126, -0.0232, zt - 0.0105], F32)))
        out.append(disc(0.0026, 9, 2, center=hc + np.array([side * 0.0104, -0.0278, zt - 0.0128], F32),
                        normal=np.array([side * 0.30, -0.86, -0.40], F32),
                        alb=(0.035, 0.022, 0.020), rough=0.75, mid=M_SKIN, cull=False))

    # boca
    m_y = -0.0575
    m_z = front_z(0.0, m_y) - 0.0022
    op = 0.0010 + jaw * 0.0130
    pts_all = []
    for i in range(7):
        f = i / 6.0
        curve = 1 - (2 * f - 1) ** 2
        xx = (f - 0.5) * 0.052
        zz = m_z - 0.0035 * curve
        pts_all.append([xx, curve, zz])
    pts_all = np.array(pts_all)
    # interior escuro
    inner = np.array([hc + np.array([p[0], m_y - op * 0.30, p[2] + 0.0055], F32)
                      for p in pts_all], F32)
    for i in range(6):
        out.append(seg(inner[i], inner[i + 1], 0.0042, 0.0042, nu=3, nv=6, squash=0.32,
                       alb=(0.038, 0.016, 0.016), rough=0.75, mid=M_SKIN,
                       caps=(False, False), squash_axis=(0, 1, 0)))
    for sgn_y, r, al in ((1.0, 0.0040, LIP), (-1.0, 0.0056, LIP)):
        line = np.array([hc + np.array([p[0],
                                        m_y + sgn_y * (op * 0.55 + 0.0038 * p[1] * (1 + 0.4 * mouth)),
                                        p[2] - 0.0010], F32) for p in pts_all], F32)
        for i in range(6):
            out.append(seg(line[i], line[i + 1], r * (1 - 0.04 * abs(i - 2.5)),
                           r * (0.95 - 0.04 * abs(i - 2.5)), nu=3, nv=8, squash=0.78,
                           alb=al, rough=0.42, mid=M_SKIN, caps=(False, False),
                           squash_axis=(0, 1, 0)))

    # orelhas
    for side in (-1, 1):
        out.append(xform(sphere(1.0, 9, 12, alb=SKIN, rough=0.52, mid=M_SKIN),
                         s=(0.0075, 0.0262, 0.0165),
                         t=hc + np.array([side * 0.0715, -0.004, 0.006], F32)))

    # cabelo
    nu, nv = 12, 34
    ph = np.linspace(0, 2 * np.pi, nv, endpoint=False)
    thmax = 1.075 + 0.610 * (0.5 + 0.5 * np.sin(ph)) ** 1.35
    th = np.linspace(0.0, 1.0, nu)[:, None] * thmax[None, :] + 0.015
    phg = ph[None, :] * np.ones((nu, 1))
    Pu = np.stack([np.sin(th) * np.cos(phg), np.cos(th), np.sin(th) * np.sin(phg)], -1)
    Ph = head_deform(Pu)
    nrm_h = norm(Ph * np.array([1.0, 1.0, 1.2], F32))
    off = 0.0085 + 0.0038 * np.abs(noise2(Pu[..., 0] * 7, Pu[..., 1] * 7, 4.0))[..., None]
    out.append(xform(grid_mesh(Ph + nrm_h * off, alb=HAIR, rough=0.66, mid=M_HAIR), t=hc))
    return out


def build_arm(sh, R_up, ap, side):
    out = []
    d_up = R_up @ np.array([0, -1.0, 0], F32)
    elbow = sh + d_up * UPPER
    R_fo = R_up @ rot_x(ap.get("elbow", 0.0)) @ rot_y(ap.get("fore_twist", 0.0))
    d_fo = R_fo @ np.array([0, -1.0, 0], F32)
    wrist = elbow + d_fo * FORE
    out.append(seg(sh - d_up * 0.045, sh + d_up * 0.09, 0.0500, 0.0620, nu=5, nv=14,
                   squash=0.92, alb=JACKET, rough=0.76, mid=M_JACKET))
    out.append(seg(sh - d_up * 0.03, elbow, 0.0600, 0.0425, nu=7, nv=14, squash=0.94,
                   bulge=0.15, bulge_at=0.32, fold=0.030, seed=side * 3.1,
                   alb=JACKET, rough=0.75, mid=M_JACKET))
    out.append(seg(elbow, wrist - d_fo * 0.012, 0.0405, 0.0278, nu=7, nv=12, squash=0.92,
                   bulge=0.11, bulge_at=0.26, fold=0.028, seed=side * 5.7,
                   alb=JACKET, rough=0.75, mid=M_JACKET))
    cuff = wrist - d_fo * 0.020
    out.append(seg(cuff - d_fo * 0.009, cuff + d_fo * 0.013, 0.0292, 0.0284, nu=4, nv=12,
                   alb=(0.032, 0.035, 0.041), rough=0.82, mid=M_JACKET))
    return out, elbow, wrist, R_fo, d_fo


def build_hand(wrist, R_h, d_h, curl, spread=0.0, is_right=True):
    out = []
    ux = norm(R_h @ np.array([1.0, 0, 0], F32))
    uz = norm(R_h @ np.array([0, 0, 1.0], F32))
    knuck = wrist + d_h * PALM
    cen = np.array([wrist, wrist + d_h * 0.030, wrist + d_h * 0.062, knuck + d_h * 0.004], F32)
    rx = np.array([0.0250, 0.0292, 0.0300, 0.0272], F32)
    rz = np.array([0.0142, 0.0150, 0.0140, 0.0108], F32)
    frames = [(ux, uz)] * 4
    ang = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    out.append(loft(cen, rx, rz, ang, profile_pow=2.7, alb=SKIN, rough=0.50, mid=M_SKIN,
                    frames=frames))
    finger_x = np.array([-0.0250, -0.0085, 0.0085, 0.0245], F32)
    finger_len = np.array([0.083, 0.092, 0.086, 0.072], F32)
    sgn = 1.0 if is_right else -1.0
    for i in range(4):
        base = knuck + ux * (finger_x[i] * sgn) - d_h * 0.004
        dirv = norm(d_h + ux * (finger_x[i] * 0.9) - uz * 0.05)
        lengths = finger_len[i] * np.array([0.42, 0.33, 0.25], F32)
        radii = np.array([0.0102, 0.0090, 0.0078, 0.0058], F32) * (1.0 - 0.035 * abs(i - 1.5))
        p = base
        dd = dirv
        for k in range(3):
            ang_b = curl * (0.92 + 0.10 * k) + spread * 0.06 * (i - 1.5)
            dd = norm(rot_about(dd, ux, -ang_b))
            nxt = p + dd * lengths[k]
            out.append(seg(p - dd * 0.003, nxt, radii[k], radii[k + 1], nu=4, nv=8,
                           squash=0.92, alb=SKIN, rough=0.50, mid=M_SKIN))
            p = nxt
    th_base = wrist + d_h * 0.024 + ux * (-0.024 * sgn) - uz * 0.005
    p = th_base
    dd = norm(d_h * 0.62 - ux * (0.66 * sgn) - uz * 0.20)
    tl = np.array([0.036, 0.029], F32)
    tr = np.array([0.0120, 0.0098, 0.0074], F32)
    for k in range(2):
        dd = norm(rot_about(dd, uz, -0.50 * curl * (1 + 0.25 * k) * sgn))
        nxt = p + dd * tl[k]
        out.append(seg(p, nxt, tr[k], tr[k + 1], nu=4, nv=8, squash=0.94, alb=SKIN,
                       rough=0.50, mid=M_SKIN))
        p = nxt
    return out


def build_leg(side, hip, R_root, pose):
    out = []
    R_th = R_root @ rot_x(pose.get("hip", 0.0)) @ rot_z(side * pose.get("leg_out", 0.02))
    d_th = R_th @ np.array([0, -1.0, 0], F32)
    knee = hip + d_th * THIGH
    R_sh = R_th @ rot_x(-pose.get("knee", 0.06))
    d_sh = R_sh @ np.array([0, -1.0, 0], F32)
    ankle = knee + d_sh * SHANK
    out.append(seg(hip + d_th * -0.02, knee, 0.096, 0.066, nu=6, nv=14, squash=0.94,
                   bulge=0.09, bulge_at=0.36, fold=0.055, seed=side * 2.3,
                   alb=PANTS, rough=0.82, mid=M_PANTS))
    out.append(seg(knee, ankle, 0.066, 0.046, nu=6, nv=14, squash=0.92, bulge=0.12,
                   bulge_at=0.30, fold=0.060, seed=side * 4.9,
                   alb=PANTS, rough=0.82, mid=M_PANTS))
    foot_dir = norm(R_sh @ np.array([0, 0, -1.0], F32))
    heel = ankle - foot_dir * 0.030 + np.array([0, -0.062, 0], F32)
    toe = heel + foot_dir * 0.250
    out.append(seg(heel, toe, 0.046, 0.034, nu=5, nv=10, squash=1.30,
                   alb=(0.032, 0.033, 0.037), rough=0.52, mid=M_PANTS))
    return out, ankle, foot_dir


def build_torso(R_sp, R_ch, p_pel, p_chest, p_neck):
    out = []
    s = np.linspace(0, 1, 13)
    cen = p_pel[None, :] * (1 - s)[:, None] + p_neck[None, :] * s[:, None]
    rx = np.interp(s, [0, 0.18, 0.42, 0.62, 0.82, 1.0],
                   [0.146, 0.132, 0.140, 0.166, 0.176, 0.122])
    rz = np.interp(s, [0, 0.18, 0.42, 0.62, 0.82, 1.0],
                   [0.108, 0.098, 0.102, 0.112, 0.116, 0.088])
    ang = np.linspace(0, 2 * np.pi, 30, endpoint=False)
    out.append(loft(cen, rx, rz, ang, profile_pow=2.0, alb=SHIRT, rough=0.86, mid=M_SHIRT))
    gap = 0.40
    angs = np.linspace(gap, 2 * np.pi - gap, 32, endpoint=False)
    out.append(loft(cen + np.array([0, 0.004, 0.006], F32), rx * 1.04 + 0.014,
                    rz * 1.04 + 0.014, angs, profile_pow=2.05, alb=JACKET, rough=0.78,
                    mid=M_JACKET, fold=0.018, seed=7.0))
    # quadril / fecho inferior
    out.append(seg(p_pel + np.array([0, 0.055, 0], F32), p_pel - np.array([0, 0.075, 0.005], F32),
                   0.150, 0.128, nu=4, nv=18, squash=0.78, alb=PANTS, rough=0.82,
                   mid=M_PANTS, caps=(False, True)))
    # gola
    for side in (-1, 1):
        a0 = p_neck + np.array([side * 0.050, 0.050, -0.040], F32)
        a1 = p_neck + np.array([side * 0.090, -0.055, -0.006], F32)
        out.append(seg(a0, a1, 0.0180, 0.0160, nu=4, nv=8, squash=0.60, alb=JACKET,
                       rough=0.76, mid=M_JACKET))
    # zíper
    pts = np.array([p_chest + np.array([0.030 - 0.016 * f, 0.090 - f * 0.19,
                                        -0.100 - 0.008 * f], F32) for f in np.linspace(0, 1, 5)], F32)
    for i in range(4):
        out.append(seg(pts[i], pts[i + 1], 0.0034, 0.0032, nu=3, nv=6, squash=0.7,
                       alb=(0.17, 0.18, 0.19), rough=0.38, metal=0.65, mid=M_METAL,
                       caps=(i == 0, i == 3)))
    # pescoço
    out.append(seg(p_neck - np.array([0, 0.045, 0], F32),
                   p_neck + np.array([0, 0.085, 0.006], F32), 0.0445, 0.0380,
                   nu=4, nv=12, squash=0.94, alb=SKIN, rough=0.50, mid=M_SKIN, caps=(False, True)))
    return out


def build_wrist_marks(wrist, R_h, d_h, power=0.0, seq=(1,) * 7):
    out = []
    ux = norm(R_h @ np.array([1.0, 0, 0], F32))
    uz = norm(R_h @ np.array([0, 0, 1.0], F32))
    axis = norm(d_h)
    R = np.stack([ux, axis, uz], 1)
    for i in range(4):
        c = wrist - axis * (0.012 + i * 0.0072)
        e = float(np.clip(power * seq[i], 0, 1)) * 3.2
        m = torus(0.0286 + i * 0.0007, 0.0010, 36, 4, alb=(0.10, 0.14, 0.16), rough=0.30,
                  metal=0.2, emis=tuple(MARKC * e), mid=M_MARK, cull=False)
        out.append(xform(m, R=R, t=c))
    for i in range(3):
        c = wrist + axis * (0.028 + i * 0.019)
        e = float(np.clip(power * seq[4 + i], 0, 1)) * 2.4
        m = torus(0.055 + i * 0.015, 0.0008, 40, 4, alb=(0.09, 0.11, 0.13), rough=0.30,
                  emis=tuple(MARKC * e), mid=M_MARK, cull=False)
        out.append(xform(m, R=R, t=c))
    return out


def build(pose):
    root = np.asarray(pose.get("root", (0, 0, 0)), F32)
    Rr = rot_y(pose.get("yaw", 0.0))
    p_pel = root + Rr @ np.array([0, HIP_Y, 0], F32)
    R_sp = Rr @ rot_x(pose.get("spine_bend", 0.02)) @ rot_y(pose.get("spine_twist", 0.0)) \
        @ rot_z(pose.get("spine_side", 0.0))
    p_chest = p_pel + R_sp @ np.array([0, 0.300, 0], F32)
    R_ch = R_sp @ rot_x(pose.get("chest_bend", 0.0)) @ rot_y(pose.get("chest_twist", 0.0))
    p_neck = p_chest + R_ch @ np.array([0, 0.155, 0.002], F32)
    R_nk = R_ch @ rot_x(pose.get("neck_pitch", 0.0)) @ rot_y(pose.get("neck_yaw", 0.0)) \
        @ rot_z(pose.get("neck_roll", 0.0))
    p_head = p_neck + R_nk @ np.array([0, 0.062, 0.004], F32)
    R_hd = R_nk @ rot_x(pose.get("head_pitch", 0.0)) @ rot_y(pose.get("head_yaw", 0.0)) \
        @ rot_z(pose.get("head_roll", 0.0))

    meshes = []
    meshes += build_torso(R_sp, R_ch, p_pel, p_chest, p_neck)
    off = p_head - HEAD_C @ R_hd.T
    for m in build_head(pose):
        meshes.append(xform(m, R=R_hd, t=off))
    arms = {}
    for side, key in ((1, "armR"), (-1, "armL")):
        ap = pose.get(key, {})
        sh = p_chest + R_ch @ np.array([side * SHOULDER_X, 0.070, 0.004], F32)
        R_up = R_ch @ rot_z(side * ap.get("abduct", 0.10)) @ rot_x(ap.get("flex", 0.0)) \
            @ rot_y(ap.get("twist", 0.0))
        ams, elbow, wrist, R_fo, d_fo = build_arm(sh, R_up, ap, side)
        meshes += ams
        R_h = R_fo @ rot_z(ap.get("wrist_roll", 0.0)) @ rot_x(ap.get("wrist_pitch", 0.0))
        d_h = norm(R_h @ np.array([0, -1.0, 0], F32))
        meshes += build_hand(wrist, R_h, d_h, ap.get("curl", 0.35),
                            ap.get("spread", 0.0), is_right=(side > 0))
        arms[key] = dict(sh=sh, elbow=elbow, wrist=wrist, hand_dir=d_h, R_h=R_h)
    for side, key in ((1, "legR"), (-1, "legL")):
        lp = pose.get(key, {})
        hip = root + Rr @ np.array([side * HIP_X, HIP_Y - 0.015, 0], F32)
        lms, ankle, fdir = build_leg(side, hip, Rr, {**pose.get("legs", {}), **lp})
        meshes += lms
    pw = pose.get("marks_power", 0.0)
    meshes += build_wrist_marks(arms["armR"]["wrist"], arms["armR"]["R_h"],
                                arms["armR"]["hand_dir"], pw, pose.get("seq", (1,) * 7))
    anchors = dict(head=p_head, head_R=R_hd, chest=p_chest, neck=p_neck,
                   wristL=arms["armL"]["wrist"], wristR=arms["armR"]["wrist"],
                   handR=arms["armR"]["wrist"] + arms["armR"]["hand_dir"] * 0.11,
                   handL=arms["armL"]["wrist"] + arms["armL"]["hand_dir"] * 0.11,
                   pelvis=p_pel)
    return meshes, anchors
