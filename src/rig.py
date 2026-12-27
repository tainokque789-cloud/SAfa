"""Rig humano estilizado v2 — "stickman 3D de alta qualidade" com roupa, cabelo e face encaixada.

Regras da SKILL v2 implementadas aqui:
- altura 1,70 m, ~6,9 cabeças; pescoço fino visível; ombros > cintura;
- membros delgados com afunilamento (braço > antebraço > punho; coxa > panturrilha > tornozelo);
- juntas = esferas de raio >= segmento adjacente centradas no joint  -> vão zero em qualquer ângulo;
- materiais foscos: pele 0.62, tecido 0.85-0.88, metal <= 0.10 (zero brilho de plástico);
- rosto encaixado: olhos calculados na superfície da cabeça (offset <= 0.01 m), sobrancelha em arco
  sobre a testa, boca em cápsula curva (sem dentes);
- figurino e cabelo geométricos distintos por personagem (Lucas / Bia).

Espaço local: y para cima, personagem olha para -Z, sola do pé em y = 0.
"""
import numpy as np
from mathutil import (translate, rot_x, rot_y, rot_z, scale, compose, euler, rv, lerp,
                      clamp01)
from mesh import Mesh, merge, sphere, dome, capsule, box, cylinder, torus, disc_path, quad

# ---------------------------------------------------------------- proporções
HEIGHT = 1.70
ANKLE_Y = 0.085
KNEE_Y = 0.445
HIP_Y = 0.845
CHEST_Y = 1.262
SHOULDER_Y = 1.350
NECK_Y = 1.400
HEAD_C = 1.585
HEAD_R = 0.110
HEAD_YS = 1.15
SHOULDER_X = 0.168
HIP_X = 0.088
UPPER_ARM, FOREARM, HAND_L = 0.28, 0.25, 0.10
THIGH, SHIN = 0.40, 0.36
R_SHO, R_ELBOW, R_WRIST = 0.043, 0.036, 0.028
R_HIP, R_KNEE, R_ANKLE = 0.058, 0.049, 0.034
R_UARM, R_FARM = 0.037, 0.031
R_THIGH, R_SHIN = 0.056, 0.043

SKIN = dict(albedo=(0.66, 0.47, 0.36), rough=0.62, metal=0.0)

CHARACTERS = {
    "lucas": dict(
        skin=(0.66, 0.47, 0.36),
        hair=(0.215, 0.135, 0.085),            # castanho escuro
        top=(0.086, 0.098, 0.125),             # moletom cinza-chumbo/azul-marinho fosco
        top_alt=(0.055, 0.065, 0.088),         # capuz/gola
        shirt=(0.86, 0.86, 0.84),              # camiseta branca
        pants=(0.075, 0.086, 0.115),           # jeans escuro
        shoe=(0.88, 0.88, 0.86),               # tênis branco
        sole=(0.20, 0.20, 0.22),
        accent=(0.30, 0.19, 0.10),             # mochila
        hair_style="mop",
        accessory="backpack",
    ),
    "bia": dict(
        skin=(0.72, 0.53, 0.42),
        hair=(0.105, 0.068, 0.048),            # castanho quase preto
        top=(0.62, 0.31, 0.16),                # suéter terracota/mostarda fosco
        top_alt=(0.50, 0.24, 0.12),
        shirt=(0.90, 0.86, 0.78),
        pants=(0.66, 0.60, 0.48),              # calça bege
        shoe=(0.14, 0.14, 0.16),               # tênis escuro
        sole=(0.80, 0.78, 0.72),
        accent=(0.10, 0.11, 0.13),             # fone no pescoço
        hair_style="ponytail",
        accessory="headphones",
    ),
}

DEFAULT_POSE = dict(
    root_x=0.0, root_y=0.0, root_z=0.0, root_yaw=0.0,
    squash_sy=1.0, squash_sx=1.0,
    spine_pitch=0.0, spine_yaw=0.0, spine_roll=0.0,
    head_pitch=0.0, head_yaw=0.0, head_roll=0.0,
    sh_L_pitch=0.06, sh_L_yaw=0.10, sh_L_roll=0.0,
    sh_R_pitch=0.06, sh_R_yaw=0.10, sh_R_roll=0.0,
    el_L=0.14, el_R=0.14,
    wr_L=0.0, wr_R=0.0,
    hip_L_pitch=0.0, hip_L_yaw=0.03, hip_L_roll=0.0,
    hip_R_pitch=0.0, hip_R_yaw=0.03, hip_R_roll=0.0,
    kn_L=0.06, kn_R=0.06,
    an_L=0.0, an_R=0.0,
    eye_open=1.0, pupil_scale=1.0,
    brow_lift=0.0, brow_ang=0.0,
    mouth_open=0.0, mouth_width=1.0, mouth_smile=0.25,
    blink=0.0,
)

# presets de expressão (limpos, sem dentes)
EXPR_NEUTRAL = dict(eye_open=1.0, brow_lift=0.0, brow_ang=0.0, mouth_open=0.0,
                    mouth_width=1.0, mouth_smile=0.22)
EXPR_SURPRISE = dict(eye_open=1.22, brow_lift=0.012, brow_ang=0.30, mouth_open=1.0,
                     mouth_width=0.92, mouth_smile=0.0)
EXPR_CURIOUS = dict(eye_open=1.02, brow_lift=0.008, brow_ang=0.16, mouth_open=0.12,
                    mouth_width=0.95, mouth_smile=0.16)
EXPR_SMILE = dict(eye_open=0.9, brow_lift=0.006, brow_ang=-0.10, mouth_open=0.10,
                  mouth_width=1.18, mouth_smile=0.95)
EXPR_LAUGH = dict(eye_open=0.66, brow_lift=0.01, brow_ang=-0.14, mouth_open=0.62,
                  mouth_width=1.2, mouth_smile=1.0)
EXPR_FOCUS = dict(eye_open=0.86, brow_lift=-0.004, brow_ang=-0.14, mouth_open=0.0,
                  mouth_width=0.94, mouth_smile=0.06)
EXPR_TALK = dict(eye_open=0.98, brow_lift=0.004, brow_ang=0.04, mouth_open=0.34,
                 mouth_width=1.04, mouth_smile=0.4)


def _dir(pitch, yaw, roll=0.0):
    """0 = para baixo, pi/2 = para frente (-Z), pi = para cima."""
    d = np.array([0.0, -1.0, 0.0])
    d = rv(rot_x(pitch), d)
    d = rv(rot_z(yaw), d)
    d = rv(rot_y(roll), d)
    return d / (np.linalg.norm(d) + 1e-12)


def _head_surface(x, dy, out=0.004):
    """Ponto na superfície frontal do elipsoide da cabeça (local, antes da rotação)."""
    r = HEAD_R
    ys = HEAD_YS
    k = 1.0 - (x / r) ** 2 - (dy / (r * ys)) ** 2
    k = max(k, 0.02)
    return np.array([x, HEAD_C + dy, -r * np.sqrt(k) - out])



def _hair_cap(radius, y_scale, seg=30, rings=10, theta_front=1.02, theta_back=1.78,
              wave=0.030, z_shift=0.006, phi_shift=0.0):
    """Calota de cabelo com hairline assimétrico: alta na frente (testa visível),
    baixa na nuca. A borda ondula (mechas) em vez de ser um corte circular."""
    verts, normals, tris = [], [], []
    for i in range(rings + 1):
        v = i / rings
        for j in range(seg):
            phi = j / seg * 2 * np.pi + phi_shift
            sp, cp = np.sin(phi), np.cos(phi)
            w = 0.5 * (1.0 + sp)              # 1 na nuca (+Z), 0 na frente (-Z)
            theta_max = theta_front + (theta_back - theta_front) * (w ** 2.2)
            theta = v * theta_max
            st, ct = np.sin(theta), np.cos(theta)
            n = np.array([st * cp, ct, st * sp])
            k = radius * (1.0 + wave * 0.5 * (1.0 + np.sin(5.0 * phi + 1.1)) * v)
            verts.append([n[0] * k, n[1] * k * y_scale + z_shift * 0.0, n[2] * k])
            normals.append(n)
    for i in range(rings):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            tris.append([a, c, b])
            tris.append([b, c, d])
    return Mesh(np.array(verts), np.array(normals), np.array(tris))


def _face(pose, ch):
    """Olhos, íris, sobrancelhas e boca — todos colados na curvatura da cabeça."""
    parts = []
    eye_open = pose["eye_open"] * (1.0 - 0.92 * clamp01(pose["blink"]))
    for side in (-1, 1):
        cx = side * 0.041
        cy = -0.004
        p = _head_surface(cx, cy, out=0.002)
        # esclera: elipsoide achatado colado na superfície
        white = sphere(1.0, 16, 12)
        white.transform(compose(t=tuple(p), s=(0.026, 0.019 * eye_open, 0.012)))
        white.paint(albedo=(0.94, 0.94, 0.93), rough=0.45, metal=0.0)
        parts.append(white)
        # íris/pupila: disco escuro na frente da esclera, na mesma curvatura
        pc = _head_surface(cx + side * 0.002, cy - 0.002, out=0.010)
        iris = sphere(1.0, 14, 10)
        iris.transform(compose(t=tuple(pc), s=(0.0138 * pose["pupil_scale"],
                                               0.0138 * pose["pupil_scale"] * eye_open,
                                               0.007)))
        iris.paint(albedo=(0.055, 0.042, 0.035), rough=0.30, metal=0.0)
        parts.append(iris)
        # sobrancelha em arco fino, acompanhando a testa
        bi = np.array([side * 0.016, 0.026 + pose["brow_lift"], 0.0])
        bo = np.array([side * 0.063, 0.022 + pose["brow_lift"], 0.0])
        pts = []
        for k in range(5):
            u = k / 4.0
            x = lerp(bi[0], bo[0], u)
            dy = lerp(bi[1], bo[1], u) + pose["brow_ang"] * 0.012 * (0.5 - u)
            pts.append(_head_surface(x, dy, out=0.006))
        brow = disc_path(pts, 0.0042, seg=6)
        brow.paint(albedo=ch["hair"], rough=0.72, metal=0.0)
        parts.append(brow)

    # nariz discreto (dá leitura de rosto)
    nose = sphere(1.0, 12, 10)
    np_pos = _head_surface(0.0, -0.030, out=0.004)
    nose.transform(compose(t=tuple(np_pos), s=(0.011, 0.013, 0.016)))
    nose.paint(albedo=(0.62, 0.44, 0.34), rough=0.62, metal=0.0)
    parts.append(nose)

    # boca: cápsula curva (sorriso) ou pequeno "O" suave
    open_amt = clamp01(pose["mouth_open"])
    width = 0.030 * pose["mouth_width"]
    smile = pose["mouth_smile"]
    if open_amt < 0.18:
        pts = []
        for k in range(7):
            u = k / 6.0
            x = (u - 0.5) * 2 * width
            dy = -0.064 + (x * x) * (2.6 * smile) / max(width, 1e-6)
            pts.append(_head_surface(x, dy, out=0.005))
        mouth = disc_path(pts, 0.0048, seg=6)
    else:
        m = sphere(1.0, 16, 12)
        p = _head_surface(0.0, -0.062 - 0.004 * open_amt, out=0.004)
        m.transform(compose(t=tuple(p), s=(width,
                                          0.010 + 0.016 * open_amt,
                                          0.010)))
        mouth = m
    mouth.paint(albedo=(0.28, 0.10, 0.09), rough=0.45, metal=0.0)
    parts.append(mouth)
    return parts


def _hair_shell(r_out, r_in, y_scale, seg=28, rings=9, theta_front=1.00,
                theta_back=1.72, wave=0.055, phase=1.1):
    """Volume fechado de cabelo: calota externa + calota interna + aba (espessura real
    na linha do cabelo). A face interna fica DENTRO do crânio, então nunca há
    z-fighting; a aba dá a espessura visível ~ (r_out - r_in)."""
    def theta_of(phi):
        w = 0.5 * (1.0 + np.sin(phi))
        t = theta_front + (theta_back - theta_front) * (w ** 2.2)
        return t + wave * 0.5 * (1.0 + np.sin(5.0 * phi + phase))

    verts, normals, tris = [], [], []
    shell_rings = rings
    # 0..shell_rings: superficie externa ; shell_rings+1..2*: interna
    for layer, (rad, flip) in enumerate(((r_out, 1.0), (r_in, -1.0))):
        for i in range(shell_rings + 1):
            v = i / shell_rings
            for j in range(seg):
                phi = j / seg * 2 * np.pi
                sp, cp = np.sin(phi), np.cos(phi)
                theta = v * theta_of(phi)
                st, ct = np.sin(theta), np.cos(theta)
                n = np.array([st * cp, ct, st * sp])
                verts.append([n[0] * rad, n[1] * rad * y_scale, n[2] * rad])
                normals.append(n * flip)
    base_out = 0
    base_in = (shell_rings + 1) * seg
    for i in range(shell_rings):
        for j in range(seg):
            j2 = (j + 1) % seg
            for base, flip in ((base_out, False), (base_in, True)):
                a = base + i * seg + j
                b = base + i * seg + j2
                c = base + (i + 1) * seg + j
                d = base + (i + 1) * seg + j2
                if not flip:
                    tris += [[a, c, b], [b, c, d]]
                else:
                    tris += [[a, b, c], [b, d, c]]
    # aba conectando as bordas externa e interna
    for j in range(seg):
        j2 = (j + 1) % seg
        ao = base_out + shell_rings * seg + j
        bo = base_out + shell_rings * seg + j2
        ai = base_in + shell_rings * seg + j
        bi = base_in + shell_rings * seg + j2
        tris += [[ao, ai, bo], [bo, ai, bi]]
    m = Mesh(np.array(verts), np.array(normals), np.array(tris))
    # normais suavizadas da aba (aponta para fora/baixo)
    return m


def _hair(ch, pose):
    """Cabelo com volume real (calota com espessura) + mechas/franja/rabo."""
    parts = []
    col = ch["hair"]
    mop = ch["hair_style"] == "mop"
    cap = _hair_shell(HEAD_R * 1.115, HEAD_R * 0.985, HEAD_YS,
                      seg=28, rings=8,
                      theta_front=0.98 if mop else 1.02,
                      theta_back=1.62 if mop else 2.35,
                      wave=0.05 if mop else 0.035)
    cap.transform(translate(0.0, HEAD_C + 0.004, 0.002))
    cap.paint(albedo=col, rough=0.72, metal=0.0)
    parts.append(cap)

    if mop:
        for (x, dy, dz, sx, sy, sz, roll) in [
                (0.000, 0.092, -0.014, 0.058, 0.028, 0.052, 0.00),
                (-0.050, 0.084, 0.002, 0.044, 0.026, 0.048, 0.30),
                (0.050, 0.086, 0.004, 0.044, 0.026, 0.048, -0.30),
                (-0.028, 0.096, 0.040, 0.048, 0.028, 0.050, 0.18),
                (0.032, 0.094, 0.042, 0.048, 0.028, 0.050, -0.18),
                (0.000, 0.076, 0.070, 0.052, 0.030, 0.044, 0.00)]:
            st = sphere(1.0, 12, 9)
            st.transform(compose(t=(x, HEAD_C + dy, dz), r=(0.0, 0.0, roll),
                                 s=(sx, sy, sz)))
            st.paint(albedo=col, rough=0.74, metal=0.0)
            parts.append(st)
        # franja: 4 mechas caídas na testa, logo acima das sobrancelhas
        for (x, dy, dz, sx, sy, sz, roll) in [
                (-0.052, 0.058, -0.078, 0.036, 0.028, 0.018, 0.34),
                (-0.014, 0.066, -0.086, 0.032, 0.026, 0.018, 0.10),
                (0.026, 0.064, -0.084, 0.030, 0.024, 0.017, -0.20),
                (0.056, 0.052, -0.066, 0.026, 0.022, 0.016, -0.42)]:
            fr = sphere(1.0, 12, 9)
            fr.transform(compose(t=(x, HEAD_C + dy, dz), r=(0.0, 0.0, roll),
                                 s=(sx, sy, sz)))
            fr.paint(albedo=col, rough=0.75, metal=0.0)
            parts.append(fr)
    else:
        knot = sphere(1.0, 12, 9)
        knot.transform(compose(t=(0.0, HEAD_C + 0.058, 0.100),
                               s=(0.031, 0.030, 0.031)))
        knot.paint(albedo=col, rough=0.70, metal=0.0)
        parts.append(knot)
        # rabo continuo: 4 lobulos sobrepostos (sem bolas soltas)
        for (dx, dy, dz, rx, r, sy) in [(0.000, 0.000, 0.026, 0.30, 0.030, 1.20),
                                        (0.002, -0.042, 0.038, 0.65, 0.026, 1.30),
                                        (-0.002, -0.080, 0.045, 0.95, 0.020, 1.30),
                                        (0.000, -0.112, 0.047, 1.15, 0.013, 1.20)]:
            tail = sphere(1.0, 12, 9)
            tail.transform(compose(t=(dx, HEAD_C + 0.058 + dy, 0.106 + dz),
                                   r=(rx, 0.0, 0.0), s=(r, r * sy, r * 0.88)))
            tail.paint(albedo=col, rough=0.72, metal=0.0)
            parts.append(tail)
        # franja lateral assimétrica (cobre só um lado da testa)
        for (x, dy, dz, sx, sy, sz, roll) in [
                (-0.058, 0.052, -0.078, 0.034, 0.030, 0.018, 0.50),
                (-0.022, 0.064, -0.088, 0.030, 0.024, 0.018, 0.22)]:
            fr = sphere(1.0, 12, 9)
            fr.transform(compose(t=(x, HEAD_C + dy, dz), r=(0.0, 0.0, roll),
                                 s=(sx, sy, sz)))
            fr.paint(albedo=col, rough=0.74, metal=0.0)
            parts.append(fr)
        for side in (-1, 1):
            st = capsule(np.array([side * 0.104, HEAD_C + 0.036, 0.006]),
                         np.array([side * 0.106, HEAD_C - 0.048, 0.020]),
                         0.014, seg=10, rings=3)
            st.paint(albedo=col, rough=0.72, metal=0.0)
            parts.append(st)
    return parts


def _foot(ankle, pitch, ch):
    """Tênis volumoso com solado no plano do chão (foot_bottom = 0.0)."""
    parts = []
    shoe = box((0.098, 0.072, 0.245), bevel=0.34, seg=4)
    shoe.transform(compose(t=(ankle[0], 0.043, ankle[2] - 0.058), r=(pitch, 0.0, 0.0)))
    shoe.paint(albedo=ch["shoe"], rough=0.72, metal=0.0)
    parts.append(shoe)
    sole = box((0.104, 0.026, 0.255), bevel=0.30, seg=3)
    sole.transform(compose(t=(ankle[0], 0.014, ankle[2] - 0.058), r=(pitch, 0.0, 0.0)))
    sole.paint(albedo=ch["sole"], rough=0.80, metal=0.0)
    parts.append(sole)
    # bico arredondado
    toe = sphere(1.0, 12, 8)
    toe.transform(compose(t=(ankle[0], 0.040, ankle[2] - 0.165), s=(0.048, 0.034, 0.030)))
    toe.paint(albedo=ch["shoe"], rough=0.72, metal=0.0)
    parts.append(toe)
    return parts


def _hand(wrist, direction, side, ch):
    """Palma + bloco de dedos + polegar (permite apontar/segurar)."""
    parts = []
    palm = box((0.058, 0.075, 0.032), bevel=0.36, seg=3)
    palm.transform(compose(t=tuple(wrist + direction * 0.042),
                           r=(np.arctan2(-direction[2], -direction[1]) * 0.4, 0.0, 0.0)))
    palm.paint(albedo=ch["skin"], rough=0.64, metal=0.0)
    parts.append(palm)
    fingers = box((0.052, 0.040, 0.026), bevel=0.42, seg=3)
    fingers.transform(compose(t=tuple(wrist + direction * 0.088),
                              r=(np.arctan2(-direction[2], -direction[1]) * 0.4, 0.0, 0.0)))
    fingers.paint(albedo=ch["skin"], rough=0.66, metal=0.0)
    parts.append(fingers)
    thumb = capsule(wrist + direction * 0.030 + np.array([side * 0.028, 0.0, 0.0]),
                    wrist + direction * 0.062 + np.array([side * 0.026, 0.0, -0.012]),
                    0.013, seg=8, rings=2)
    thumb.paint(albedo=ch["skin"], rough=0.64, metal=0.0)
    parts.append(thumb)
    return parts


def build(pose, character="lucas", with_face=True):
    ch = CHARACTERS[character]
    parts = []

    def paint_solid(m, key, rough, metal=0.0):
        m.paint(albedo=ch[key], rough=rough, metal=metal)
        return m

    # ---------------- cinemática direta (posições de junta em mundo local)
    pelvis = np.array([0.0, HIP_Y, 0.0])
    spine = euler(pose["spine_pitch"], pose["spine_yaw"], pose["spine_roll"])
    chest = pelvis + rv(spine, np.array([0.0, CHEST_Y - HIP_Y, 0.0]))
    neck = pelvis + rv(spine, np.array([0.0, NECK_Y - HIP_Y, 0.0]))
    head_c = pelvis + rv(spine, np.array([0.0, HEAD_C - HIP_Y, 0.0]))
    sh = {s: chest + rv(spine, np.array([s * SHOULDER_X, SHOULDER_Y - CHEST_Y, 0.0]))
          for s in (-1, 1)}
    hip = {s: pelvis + rv(spine, np.array([s * HIP_X, 0.0, 0.0])) for s in (-1, 1)}

    # ---------------- torso vestido (moletom/suéter)
    shoulder_mid = chest + np.array([0.0, SHOULDER_Y - CHEST_Y, 0.0])
    torso = cylinder(pelvis + np.array([0.0, 0.030, 0.0]), shoulder_mid,
                     R_UARM * 2.15, R_UARM * 2.55, seg=22)
    mid = (pelvis + shoulder_mid) / 2.0
    torso.transform(translate(*mid) @ scale(1.30, 1.0, 1.06) @ translate(*(-mid)))
    paint_solid(torso, "top", 0.86)
    parts.append(torso)
    # pelve (fecha o quadril sem bico de cone)
    pelv = sphere(1.0, 20, 14)
    pelv.transform(compose(t=tuple(pelvis + np.array([0.0, -0.006, 0.0])),
                           s=(0.105, 0.078, 0.086)))
    paint_solid(pelv, "pants", 0.88)
    parts.append(pelv)
    delts = capsule(sh[-1], sh[1], R_SHO * 0.96, seg=16, rings=4)
    paint_solid(delts, "top", 0.86)
    parts.append(delts)

    # camiseta aparecendo na gola em V
    tee = sphere(1.0, 16, 12)
    tee.transform(compose(t=tuple(chest + rv(spine, np.array([0.0, 0.086, -0.040]))),
                          s=(0.036, 0.030, 0.022)))
    paint_solid(tee, "shirt", 0.88)
    parts.append(tee)

    # quadril / cós
    waist = capsule(hip[-1], hip[1], R_HIP * 0.92, seg=16, rings=3)
    paint_solid(waist, "pants", 0.88)
    parts.append(waist)

    # pescoço fino visível
    neck_m = capsule(chest + rv(spine, np.array([0, 0.02, 0])),
                     neck + np.array([0, 0.075, 0]), 0.034, seg=14, rings=3)
    neck_m.paint(albedo=ch["skin"], rough=0.62, metal=0.0)
    parts.append(neck_m)

    # cabeça
    head = sphere(HEAD_R, 24, 18, exponent=0.97, y_scale=HEAD_YS)
    head.transform(compose(t=tuple(head_c), r=(pose["head_pitch"], pose["head_yaw"],
                                               pose["head_roll"])))
    head.paint(albedo=ch["skin"], rough=0.62, metal=0.0)
    parts.append(head)

    # gola do moletom/capuz
    collar = torus(0.062, 0.019, seg=20, sides=8)
    collar.transform(compose(t=tuple(chest + rv(spine, np.array([0.0, 0.052, 0.006]))),
                             r=(1.57 + pose["spine_pitch"], 0.0, 0.0)))
    paint_solid(collar, "top_alt", 0.87)
    parts.append(collar)
    if character == "lucas":
        hood = sphere(1.0, 18, 12)
        hood.transform(compose(t=tuple(chest + rv(spine, np.array([0.0, 0.010, 0.090]))),
                               s=(0.085, 0.060, 0.045)))
        paint_solid(hood, "top_alt", 0.87)
        parts.append(hood)

    # ---------------- braços (manga fina, juntas sobrepostas)
    for side in (-1, 1):
        pitch = pose["sh_L_pitch"] if side < 0 else pose["sh_R_pitch"]
        yaw = (pose["sh_L_yaw"] if side < 0 else pose["sh_R_yaw"]) * side
        roll = pose["sh_L_roll"] if side < 0 else pose["sh_R_roll"]
        el = pose["el_L"] if side < 0 else pose["el_R"]
        wr = pose["wr_L"] if side < 0 else pose["wr_R"]
        # yaw independente do antebraco: permite cruzar o braco na frente do peito
        eyaw = (pose.get("el_yaw_L", 0.0) if side < 0 else pose.get("el_yaw_R", 0.0)) * side
        d1 = _dir(pitch, yaw, roll)
        elbow = sh[side] + d1 * UPPER_ARM
        d2 = _dir(pitch + el, yaw + eyaw, roll)
        wrist = elbow + d2 * FOREARM
        # manga superior e inferior (tecidas, levemente maiores que o membro)
        sleeves = [cylinder(sh[side], elbow, R_SHO * 1.06, R_ELBOW * 1.10, seg=16),
                   cylinder(elbow, wrist, R_ELBOW * 1.12, R_WRIST * 1.06, seg=16)]
        for m in sleeves:
            paint_solid(m, "top", 0.86)
            parts.append(m)
        # juntas: esferas de raio >= segmento adjacente (vão zero em qualquer ângulo)
        for (pos, r, key, rough) in ((sh[side], R_SHO * 1.10, "top", 0.86),
                                     (elbow, R_ELBOW * 1.26, "top", 0.86),
                                     (wrist, R_WRIST * 1.16, "skin", 0.64)):
            j = sphere(r, 14, 10)
            j.transform(translate(*pos))
            if key == "skin":
                j.paint(albedo=ch["skin"], rough=rough, metal=0.0)
            else:
                paint_solid(j, key, rough)
            parts.append(j)
        parts.extend(_hand(wrist, d2, side, ch))
        if side > 0 and pose.get("phone_vis", 0.0) > 0.5:
            yaw_p = np.arctan2(-d2[0], -d2[2])
            pitch_p = np.arcsin(np.clip(d2[1], -1.0, 1.0))
            body = box((0.052, 0.104, 0.012), bevel=0.18, seg=2)
            body.transform(compose(t=tuple(wrist + d2 * 0.075 + np.array([0.0, 0.012, 0.0])),
                                   r=(pitch_p + 0.25, yaw_p, 0.0)))
            body.paint(albedo=(0.075, 0.080, 0.092), rough=0.22, metal=0.25)
            parts.append(body)
            scr = box((0.044, 0.088, 0.008), bevel=0.16, seg=2)
            scr.transform(compose(t=tuple(wrist + d2 * 0.075 + np.array([0.0, 0.012, -0.011])),
                                  r=(pitch_p + 0.25, yaw_p, 0.0)))
            scr.paint(albedo=(0.360, 0.520, 0.640), rough=0.10, metal=0.0,
                      emi=(0.30, 0.44, 0.55), emi_strength=0.55)
            parts.append(scr)

    # ---------------- pernas (calça fina, juntas sobrepostas, tênis no chão)
    for side in (-1, 1):
        pitch = pose["hip_L_pitch"] if side < 0 else pose["hip_R_pitch"]
        yaw = (pose["hip_L_yaw"] if side < 0 else pose["hip_R_yaw"]) * side
        roll = pose["hip_L_roll"] if side < 0 else pose["hip_R_roll"]
        kn = pose["kn_L"] if side < 0 else pose["kn_R"]
        an = pose["an_L"] if side < 0 else pose["an_R"]
        d1 = _dir(pitch, yaw, roll)
        knee = hip[side] + d1 * THIGH
        d2 = _dir(pitch - kn, yaw, roll)
        ankle = knee + d2 * SHIN
        ankle = np.array([ankle[0], max(ankle[1], ANKLE_Y), ankle[2]])
        for m in (cylinder(hip[side], knee, R_THIGH * 1.04, R_KNEE * 1.06, seg=18),
                  cylinder(knee, ankle, R_KNEE * 1.08, R_ANKLE * 1.10, seg=18)):
            paint_solid(m, "pants", 0.88)
            parts.append(m)
        for (pos, r) in ((hip[side], R_HIP * 1.06), (knee, R_KNEE * 1.18),
                         (ankle, R_ANKLE * 1.12)):
            j = sphere(r, 14, 10)
            j.transform(translate(*pos))
            paint_solid(j, "pants", 0.88)
            parts.append(j)
        parts.extend(_foot(ankle, an, ch))

    # ---------------- cabelo, face e acessórios
    if with_face:
        hair = merge(_hair(ch, pose))
        face = merge(_face(pose, ch))
        head_m = compose(t=tuple(head_c), r=(pose["head_pitch"], pose["head_yaw"],
                                             pose["head_roll"]))
        place = (translate(*head_c)
                 @ euler(pose["head_pitch"], pose["head_yaw"], pose["head_roll"])
                 @ translate(0.0, -HEAD_C, 0.0))
        hair.transform(place)
        face.transform(place)
        parts.extend([hair, face])

    if ch["accessory"] == "backpack":
        pack = box((0.185, 0.235, 0.115), bevel=0.35, seg=4)
        pack.transform(compose(t=tuple(chest + rv(spine, np.array([0.0, -0.055, 0.118]))),
                               r=(pose["spine_pitch"], pose["spine_yaw"], 0.0)))
        paint_solid(pack, "accent", 0.86)
        parts.append(pack)
        for side in (-1, 1):
            strap = capsule(
                chest + rv(spine, np.array([side * 0.075, 0.055, 0.055])),
                chest + rv(spine, np.array([side * 0.055, -0.075, -0.070])),
                0.014, seg=8, rings=2)
            paint_solid(strap, "accent", 0.86)
            parts.append(strap)
    elif ch["accessory"] == "headphones":
        band = torus(0.048, 0.008, seg=18, sides=6)
        band.transform(compose(t=tuple(chest + rv(spine, np.array([0.0, 0.098, 0.004]))),
                               r=(1.48, 0.0, 0.0)))
        paint_solid(band, "accent", 0.72)
        parts.append(band)
        for side in (-1, 1):
            cup = sphere(1.0, 12, 10)
            cup.transform(compose(t=tuple(chest + rv(spine, np.array(
                [side * 0.050, 0.072, 0.006]))), s=(0.014, 0.019, 0.013)))
            paint_solid(cup, "accent", 0.72)
            parts.append(cup)

    mesh = merge(parts)

    # ---------------- raiz + squash & stretch
    sy = pose["squash_sy"]
    sx = pose["squash_sx"]
    root = compose(t=(pose["root_x"], pose["root_y"], pose["root_z"]),
                   r=(0.0, pose["root_yaw"], 0.0))
    squash = np.diag([sx, sy, sx, 1.0]).astype(np.float64)
    mesh.transform(root @ squash)
    return mesh


def contact_shadow(pose, ch, radius=0.19, strength=0.55):
    """Mancha de contato sob o pé (garante sombra de contato mesmo no piso claro)."""
    parts = []
    lift = max(0.0, pose["root_y"])
    for side in (-1, 1):
        pitch = pose["hip_L_pitch"] if side < 0 else pose["hip_R_pitch"]
        kn = pose["kn_L"] if side < 0 else pose["kn_R"]
        hip = np.array([side * HIP_X, HIP_Y, 0.0])
        knee = hip + _dir(pitch, 0.0) * THIGH
        ankle = knee + _dir(pitch - kn, 0.0) * SHIN
        ankle = np.array([ankle[0], max(ankle[1], ANKLE_Y), ankle[2]])
        disc = sphere(1.0, 16, 10)
        sc = radius * max(0.35, 1.0 - lift * 0.7)
        disc.transform(compose(t=(ankle[0], 0.005, ankle[2] - 0.045),
                              s=(sc, 0.004, sc * 0.62)))
        disc.paint(albedo=(0.035, 0.032, 0.030), rough=0.9, metal=0.0)
        parts.append(disc)
    m = merge(parts)
    m.transform(compose(t=(pose["root_x"], 0.0, pose["root_z"]),
                        r=(0.0, pose["root_yaw"], 0.0)))
    return m
