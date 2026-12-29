"""Roteiro técnico: estados por quadro (personagem, câmera, luz, cenário, FX).

Cortes secos exatos nos quadros 151, 301 e 451 (índices 150, 300, 450) e quadro
600 travado no mesmo estado do quadro 1 (índice 0) -> loop perfeito.
"""
import numpy as np
from .core import Camera, Ry3, normalize
from .rig import build_pose, hand_for_object

FPS_OUT = 30
FPS_BASE = 15          # simulação/base de movimento
NF = 600               # 20 s * 30 fps
SPHERE_R = 0.050
GATE_Z = 12.6
SPEED = 2.55           # m/s
TC = 0.52              # ciclo de passada (2 passos)
DUTY = 0.34


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def lerp(a, b, w):
    return a + (b - a) * w


def ease(a, b, x, e=None):
    if e is not None:
        x = e(x)
    return a + (b - a) * smooth(x)


# ---------------------------------------------------------------- corpo base
def body(run=True):
    return dict(
        pos=np.array([0.0, 0.0, 0.0]), yaw=0.0, lean=0.14, side=0.0, twist=0.0,
        head_yaw=0.0, head_pitch=0.0, head_roll=0.0,
        ankle_l=np.array([-0.11, 0.095, 0.0]), ankle_r=np.array([0.11, 0.095, 0.0]),
        foot_pitch_l=0.0, foot_pitch_r=0.0, foot_roll_l=0.0, foot_roll_r=0.0,
        wrist_l=np.array([-0.41, 0.90, 0.03]), wrist_r=np.array([0.41, 0.90, 0.03]),
        hand_dir_l=np.array([0.0, -1.0, 0.15]), hand_dir_r=np.array([0.0, -1.0, 0.15]),
        palm_l=np.array([1.0, 0.0, 0.1]), palm_r=np.array([-1.0, 0.0, 0.1]),
        elbow_pole_l=None, elbow_pole_r=None,
        pelvis_y=0.945,
    )


def foot_cycles(t, z_root, x_l=-0.11, x_r=0.11):
    """Pés com plantio rígido no chão durante o apoio (sem escorregar)."""
    out = {}
    for side, off, xx in (('l', 0.0, x_l), ('r', TC * 0.5, x_r)):
        tt = t - off
        k = np.floor(tt / TC)
        u = tt - k * TC
        t_td = k * TC + off
        plant = np.array([xx, 0.095, z_root(t_td) + 0.235])
        nxt = np.array([xx, 0.095, z_root(t_td + TC) + 0.235])
        if u < DUTY * TC:
            a = plant
            pitch = lerp(-0.30, 0.10, smooth(u / (DUTY * TC)))
            lift = 0.0
        else:
            w = (u - DUTY * TC) / (TC * (1 - DUTY))
            a = plant + (nxt - plant) * smooth(w)
            lift = 0.155 * np.sin(np.pi * w) ** 0.85
            pitch = lerp(0.45, -0.30, smooth(w))
        a = a.copy()
        a[1] += lift
        out[side] = (a, pitch)
    return out


def run_body(t, z_root, phase_look=0.0, lean=0.16, arm_swing=0.46, sphere_c=None):
    b = body()
    b['pos'] = np.array([0.0, 0.0, z_root(t)])
    b['yaw'] = 0.02 * np.sin(2 * np.pi * (t / TC) * 2.0)
    b['lean'] = lean + 0.03 * np.sin(2 * np.pi * (t / TC) * 2.0 + 0.7)
    b['side'] = 0.03 * np.sin(2 * np.pi * t / TC)
    b['twist'] = 0.16 * np.sin(2 * np.pi * t / TC + np.pi)
    fc = foot_cycles(t, z_root)
    b['ankle_l'], b['foot_pitch_l'] = fc['l']
    b['ankle_r'], b['foot_pitch_r'] = fc['r']
    b['pelvis_y'] = 0.945 - 0.012 + 0.035 * np.sin(2 * np.pi * (t / TC) * 2.0 + 1.2)
    # braço esquerdo balança; direito carrega a esfera
    sw = arm_swing * np.sin(2 * np.pi * t / TC)
    b['wrist_l'] = np.array([-0.30 - 0.03 * np.sin(2 * np.pi * t / TC), 0.95 + 0.10 * sw, 0.10 + sw * 0.42])
    b['hand_dir_l'] = normalize(np.array([-0.1, -1.0, 0.35 + 0.5 * sw]))
    b['palm_l'] = np.array([1.0, 0.0, 0.25])
    b['head_yaw'] = 0.05 * np.sin(2 * np.pi * t / TC) + phase_look
    b['head_pitch'] = -0.06 + 0.02 * np.sin(2 * np.pi * (t / TC) * 2)
    b['head_roll'] = 0.02 * np.sin(2 * np.pi * t / TC)
    if sphere_c is not None:
        hold_sphere(b, sphere_c, SPHERE_R, side='r')
    return b


def hold_sphere(b, C, r, side='r', approach=None):
    """Punho direito posicionado para a palma fechar na esfera (contato real)."""
    C = np.asarray(C, float)
    if approach is None:
        base = np.array([0.055, -0.075, -0.045])
        s = 1.0 if side == 'r' else -1.0
        base = base * np.array([s, 1.0, 1.0])
    else:
        base = np.asarray(approach, float)
    d = normalize(base)                 # do punho para a esfera
    b[f'hand_dir_{side}'] = d
    b[f'palm_{side}'] = d
    b[f'wrist_{side}'] = C - d * (0.048 + r * 0.92)
    # pole do cotovelo: para fora e para baixo
    s = 1.0 if side == 'r' else -1.0
    b[f'elbow_pole_{side}'] = Ry3(b['yaw']) @ np.array([s * 0.9, -0.55, -0.45])
    return b


def touch_point(b, Q, d, side='l', offset=0.006):
    """Palma esquerda encostada na borda do anel."""
    d = normalize(np.asarray(d, float))
    b[f'hand_dir_{side}'] = d
    b[f'palm_{side}'] = d
    b[f'wrist_{side}'] = np.asarray(Q, float) - d * (0.048 + offset)
    return b


def chest_of(b):
    """Posição do peito a partir dos parâmetros (para ancorar esfera/câmera)."""
    p = np.array([0.0, b['pelvis_y'], 0.0]) + b['pos']
    R = Ry3(b['yaw'])
    up = R @ np.array([0.0, 0.33, 0.0])
    lean = np.array([0.0, np.cos(b['lean']), -np.sin(b['lean']) * 0.0])
    fwd = R @ np.array([0.0, np.sin(b['lean']), np.cos(b['lean'])])
    return p + R @ np.array([0.0, 0.335 * np.cos(b['lean']), 0.335 * np.sin(b['lean'])])


def carry_sphere(b, fwd=0.24, right=0.10, down=0.10, side='r'):
    """Esfera carregada à frente do peito, na mão direita."""
    c = chest_of(b)
    R = Ry3(b['yaw'] + b['twist'])
    f = R @ np.array([0.0, 0.0, 1.0])
    rgt = R @ np.array([1.0, 0.0, 0.0])
    up = np.array([0.0, 1.0, 0.0])
    C = c + f * fwd + rgt * right - up * down
    hold_sphere(b, C, SPHERE_R, side=side)
    return C


# ---------------------------------------------------------------- câmera
def make_cam(anchor, az, rho, h, look_dy, look_ahead, fov=42.0, roll=0.0, shift=(0, 0), W=1080, H=1920,
             heading=0.0):
    a = np.asarray(anchor, float)
    off = Ry3(heading + az) @ np.array([0.0, 0.0, rho])
    eye = a + off + np.array([0.0, h, 0.0])
    tgt = a + np.array([0.0, look_dy, 0.0]) + Ry3(heading + az) @ np.array([0.0, 0.0, -look_ahead])
    return Camera(eye, tgt, fov_deg=fov, W=W, H=H, roll=np.radians(roll), shift=shift)


# ---------------------------------------------------------------- estados
def _base_state():
    return dict(
        body=body(), sphere=None, crack=0.0, sparks=None, flash=0.0,
        env=dict(wet=1.0, amber=1.0, top=0.0, gate_open=0.0, tube=0.0, ring=0.0,
                 ring_z=8.0, ring_r=1.35, fog=0.075, puddle_boost=1.0, glow_floor=0.0),
        cam=dict(anchor=np.array([0, 1.15, 0]), az=0.0, rho=2.0, h=0.05, look_dy=0.0,
                 look_ahead=1.0, fov=42.0, roll=0.0, shift=(0, 0), heading=0.0),
        light=dict(amber=1.0, top=0.0, gold=0.0, gold_pos=None, flash=0.0, fill=1.0,
                   ambient=1.0, ring=0.0),
        cap=("", 0.0), post=dict(smear=0.0, exposure=1.0, bloom=0.55, flash=0.0),
    )


def _z_root_const(z):
    return lambda t: z


# ---------------- cena 1: 0-5 s, corrida atrás do personagem
def scene1(t):
    st = _base_state()
    z = lambda tt: SPEED * tt
    look = ease(0.0, 2.15, (t - 2.55) / 0.75) if t > 2.55 else 0.0
    if t > 4.35:
        look = lerp(2.15, 1.75, smooth((t - 4.35) / 0.65))
    b = run_body(t, z, phase_look=look, lean=0.17)
    C = carry_sphere(b)
    st['body'] = b
    st['sphere'] = C
    st['env'].update(wet=1.0, amber=1.0, gate_open=0.0)
    st['light'].update(amber=1.0, top=0.0)
    tz = z(t)
    st['cam'].update(anchor=np.array([0.0, 1.16, tz]),
                     az=np.pi + 0.03 * np.sin(t * 0.9), rho=2.35 - 0.14 * np.sin(t * 0.7),
                     h=0.10 + 0.014 * np.sin(t * 2.1), look_dy=-0.02, look_ahead=0.55,
                     fov=42.0, roll=0.7 * np.sin(t * 0.8), heading=0.0)
    st['cap'] = ("Ele correu achando que o túnel tinha saída, mas errou.",
                 smooth(t / 0.35) * (1 - smooth((t - 3.9) / 0.5)))
    return st


# ---------------- cena 2a: 5-7,6 s, close 3/4 no rosto
def scene2a(t, u=0.0):
    """u: progresso 0..1 do shot."""
    st = _base_state()
    zc = SPEED * 5.0 - 0.15
    b = body()
    b['pos'] = np.array([0.0, 0.0, zc])
    b['pelvis_y'] = 0.945
    b['yaw'] = 0.06
    b['lean'] = 0.06 + 0.05 * np.sin(u * np.pi)
    b['twist'] = -0.10
    b['ankle_l'] = np.array([-0.12, 0.095, zc + 0.10])
    b['ankle_r'] = np.array([0.13, 0.095, zc - 0.14])
    b['foot_pitch_l'] = 0.05
    b['foot_pitch_r'] = -0.05
    b['head_yaw'] = 0.30 - 0.55 * smooth(u * 1.2)
    b['head_pitch'] = -0.10 + 0.10 * smooth((u - 0.3) / 0.7)
    b['head_roll'] = 0.06
    # esfera erguida perto do rosto, mão direita
    c = chest_of(b)
    C = c + np.array([0.10, 0.19 + 0.06 * smooth(u), 0.30])
    hold_sphere(b, C, SPHERE_R, side='r', approach=np.array([0.10, -0.85, -0.30]))
    b['wrist_l'] = np.array([-0.34, 0.86, zc + 0.14])
    b['hand_dir_l'] = normalize(np.array([-0.2, -1.0, 0.25]))
    b['palm_l'] = np.array([1.0, 0.0, 0.2])
    st['body'] = b
    st['sphere'] = C
    st['env'].update(wet=1.0, amber=0.55 - 0.25 * u, top=0.55 + 0.45 * u, gate_open=0.0,
                     tube=0.0, ring=0.0, fog=0.085)
    st['light'].update(amber=0.75, top=0.35 + 0.5 * u, fill=0.85, ambient=0.9)
    st['cam'].update(anchor=np.array([0.0, 1.42, zc + 0.05]), az=0.62 - 0.12 * u, rho=1.45,
                     h=0.04, look_dy=0.04, look_ahead=0.0, fov=42.0,
                     roll=1.6 - 0.8 * u, heading=0.0)
    st['cap'] = ("Um toque rachou o vidro e soltou a memória da sala.", smooth(u / 0.2))
    st['post']['exposure'] = 1.0
    return st


# ---------------- cena 2b: corte para o chão (perto das poças)
def scene2b(t, u=0.0):
    st = _base_state()
    zc = SPEED * 5.0 - 0.15
    b = body()
    b['pos'] = np.array([0.0, 0.0, zc])
    b['yaw'] = 0.10
    b['lean'] = 0.12 + 0.10 * smooth(u)
    b['head_pitch'] = -0.34 + 0.20 * smooth((u - 0.55) / 0.45)
    b['head_yaw'] = 0.10
    b['side'] = 0.04
    b['ankle_l'] = np.array([-0.13, 0.095, zc + 0.12])
    b['ankle_r'] = np.array([0.14, 0.095, zc - 0.16])
    # agacha levemente para a esfera descer ao nível do chão
    b['pelvis_y'] = 0.945 - 0.10 * smooth(u)
    C = np.array([0.05, 0.62 - 0.16 * smooth(u), zc + 0.42])
    hold_sphere(b, C, SPHERE_R, side='r', approach=np.array([0.35, -0.62, -0.70]))
    b['wrist_l'] = np.array([-0.16, 0.58, zc + 0.40])
    b['hand_dir_l'] = normalize(np.array([0.75, 0.35, -0.55]))
    b['palm_l'] = normalize(np.array([0.75, 0.35, -0.55]))
    st['body'] = b
    st['sphere'] = C if u < 1 else None
    st['env'].update(wet=1.0, amber=0.15, top=1.0, fog=0.09, puddle_boost=1.3)
    st['light'].update(amber=0.25, top=0.9, fill=0.7, ambient=0.85,
                       gold=3.2 * smooth((u - 0.25) / 0.5), gold_pos=C)
    # rachadura e estouro de faíscas
    cr = smooth((u - 0.30) / 0.42)
    st['crack'] = cr
    burst = smooth((u - 0.62) / 0.10) * (1 - smooth((u - 0.92) / 0.08))
    st['flash'] = burst
    st['light']['flash'] = burst * 1.6
    st['sparks'] = ((u - 0.62) * (72.0 / 30.0), C) if (u - 0.62) > 0 and burst > 0.001 else None
    st['cam'].update(anchor=np.array([0.0, 1.12, zc + 0.10]), az=0.62, rho=2.20, h=0.16,
                     look_dy=-0.06, look_ahead=0.0, fov=42.0, roll=-1.4, heading=0.0)
    st['cap'] = ("Um toque rachou o vidro e soltou a memória da sala.",
                 smooth(u / 0.2) * (1 - smooth((u - 0.82) / 0.15)))
    return st


# ---------------- cena 3: 10-15 s, tubo, flutuação, anel de luz
def scene3(t, u=0.0):
    st = _base_state()
    zc = SPEED * 5.0 - 0.15
    b = body()
    b['yaw'] = 0.06 + 0.10 * np.sin(u * 2.2)
    b['lean'] = 0.02 + 0.05 * np.sin(u * 3.1)
    b['pelvis_y'] = 0.945 + 0.50 + 0.03 * np.sin(u * 6.0)
    b['pos'] = np.array([0.0, 0.0, zc - 0.2 * u])
    b['twist'] = 0.10 * np.sin(u * 2.0) - 0.16 * smooth((u - 0.15) / 0.5)
    b['side'] = 0.05 + 0.07 * smooth((u - 0.15) / 0.5)
    b['head_pitch'] = -0.24 - 0.05 * np.sin(u * 2.6)
    b['head_yaw'] = -0.18 + 0.1 * np.sin(u * 1.7)
    b['head_roll'] = 0.10
    # joelhos dobrados, pés soltos para trás
    fl = 0.03 * np.sin(u * 6.0)
    b['ankle_l'] = np.array([-0.185, 0.700 + fl, zc - 0.06])
    b['ankle_r'] = np.array([0.195, 0.745 + 0.03 * np.sin(u * 6.0 + 2.1), zc - 0.22])
    b['foot_pitch_l'] = 0.85
    b['foot_pitch_r'] = 0.75
    # anel de luz: fecha ao fundo
    ring_r = lerp(1.30, 0.70, smooth(u))
    ring_z = zc - 0.40
    ring_cy = b['pelvis_y'] + 0.16
    st['env'].update(wet=0.5, amber=0.35, top=0.60, tube=1.0, ring=1.0, ring_z=ring_z,
                     ring_r=ring_r, ring_cy=ring_cy, fog=0.045, gate_open=1.0)
    st['light'].update(amber=0.75, top=0.85, fill=1.1, ambient=1.25, ring=1.15)
    # mão esquerda toca a borda do anel (contato exato)
    touch = smooth((u - 0.15) / 0.5)
    # ponto da borda do anel ao alcance do ombro esquerdo (contato real)
    sh_y = b['pelvis_y'] + 0.44
    dy = float(np.clip((sh_y - ring_cy) / max(ring_r, 1e-3), -0.92, 0.92))
    dx = -np.sqrt(max(1 - dy * dy, 0.0)) * ring_r * 0.985
    Q = np.array([dx, ring_cy + dy * ring_r, ring_z])
    rest_hand = np.array([-0.44, 1.05, zc + 0.05])
    if touch <= 0:
        b['wrist_l'] = rest_hand
        b['hand_dir_l'] = normalize(np.array([-0.5, -0.6, 0.2]))
        b['palm_l'] = normalize(np.array([-1.0, 0.0, 0.1]))
    else:
        Qa = rest_hand + np.array([-0.42, 0.36, -0.22])
        Qb = Q
        Qcur = Qa + (Qb - Qa) * touch
        dr = normalize(np.array([-1.0, 0.15, 0.0]))
        b['wrist_l'] = Qcur - dr * (0.048 - 0.042 * (1 - touch))
        b['hand_dir_l'] = dr
        b['palm_l'] = dr
    b['wrist_r'] = np.array([0.40, 1.15, zc + 0.12])
    b['hand_dir_r'] = normalize(np.array([0.2, -0.9, 0.35]))
    b['palm_r'] = normalize(np.array([-1.0, 0.0, 0.2]))
    st['body'] = b
    st['sphere'] = None
    st['cam'].update(anchor=np.array([0.0, 1.55, zc - 0.05]), az=0.42 + 0.55 * u, rho=1.62,
                     h=-0.72 + 0.08 * u, look_dy=0.12, look_ahead=0.02, fov=62.0,
                     roll=3.5 - 7.0 * u, heading=0.0)
    st['cap'] = ("Quando o anel virou, o tempo dobrou o próprio caminho.",
                 smooth((u - 0.10) / 0.2) * (1 - smooth((u - 0.80) / 0.2)))
    return st


# ---------------- cena 4: 15-20 s, frontal recuando -> fecha o loop
def scene4(t, u=0.0):
    st = _base_state()
    # ele corre no beco; a câmera recua à frente dele
    z = lambda tt: -0.35 + 1.58 * tt
    b = run_body(t, z, phase_look=0.0, lean=0.15)
    b['yaw'] = 0.0
    C = carry_sphere(b)
    st['body'] = b
    st['sphere'] = C
    gate = smooth((u - 0.50) / 0.30)
    st['env'].update(wet=lerp(0.22, 1.0, smooth((u - 0.04) / 0.5)),
                     amber=lerp(0.22, 1.0, smooth((u - 0.18) / 0.62)),
                     top=lerp(0.9, 0.0, smooth((u - 0.08) / 0.5)), gate_open=gate,
                     tube=0.0, ring=0.0, fog=0.075)
    st['light'].update(amber=lerp(0.30, 1.0, smooth((u - 0.14) / 0.6)),
                       top=lerp(0.75, 0.0, smooth(u / 0.45)), fill=1.0, ambient=1.0)
    tz = z(t)
    whip = smooth((u - 0.615) / 0.145)
    az = lerp(0.06, 0.0, smooth(u)) * (1 - whip) + np.pi * whip
    st['cam'].update(anchor=np.array([0.0, 1.16, tz]), az=az,
                     rho=lerp(3.15, 2.35, smooth((u - 0.55) / 0.45)),
                     h=lerp(0.05, 0.10, whip), look_dy=-0.02,
                     look_ahead=lerp(0.35, 0.55, whip),
                     fov=lerp(40.0, 42.0, whip),
                     roll=(0.7 * np.sin(t * 1.1)) * (1 - whip), heading=0.0)
    st['cap'] = ("Ele correu achando que o túnel tinha saída, mas errou.",
                 smooth((u - 0.02) / 0.10) * (1 - smooth((u - 0.74) / 0.12)))
    st['post']['smear'] = 0.9 * smooth((u - 0.60) / 0.05) * (1 - smooth((u - 0.985) / 0.018))
    st['post']['bloom'] = 0.32 + 0.55 * smooth((u - 0.62) / 0.06) * (1 - smooth((u - 0.9) / 0.06))
    return st


# ---------------------------------------------------------------- despacho
def state_at(f):
    """f: índice 0..599 -> estado completo do quadro."""
    st = _state_at(f)
    st['f'] = f
    return st


def _state_at(f):
    if f < 150:
        return scene1(f / FPS_OUT)
    if f < 228:
        return scene2a((f - 150) / FPS_OUT, u=(f - 150) / 78.0)
    if f < 300:
        return scene2b((f - 228) / FPS_OUT, u=(f - 228) / 72.0)
    if f < 450:
        return scene3((f - 300) / FPS_OUT, u=(f - 300) / 150.0)
    st = scene4((f - 450) / FPS_OUT, u=(f - 450) / 150.0)
    if f >= 583:
        # travamento do loop: converge exatamente para o estado do quadro 1
        w = smooth((f - 583) / 16.0)
        s0 = scene1(0.0)
        st = blend_state(st, s0, w)
        st['post']['smear'] = max(st['post']['smear'], 0.55 * (1 - abs(w - 0.5) * 2))
    return st


def blend_state(a, b, w):
    out = {}
    for k in a:
        va, vb = a[k], b.get(k)
        if isinstance(va, dict):
            out[k] = blend_state(va, vb, w)
        elif isinstance(va, np.ndarray):
            out[k] = va + (vb - va) * w
        elif isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            out[k] = va + (vb - va) * w
        elif isinstance(va, tuple) and vb is not None:
            if len(va) == 2 and isinstance(va[0], str):
                out[k] = (va[0] if w < 0.5 else vb[0], va[1] + (vb[1] - va[1]) * w)
            else:
                out[k] = tuple(np.asarray(va) + (np.asarray(vb) - np.asarray(va)) * w)
        elif va is None:
            out[k] = vb
        else:
            out[k] = va if w < 0.5 else vb
    return out


def pose_from_state(st):
    b = dict(st['body'])
    p = dict(pelvis=(b['pos'][0], b['pelvis_y'], b['pos'][2]),
             yaw=b['yaw'], lean=b['lean'], side=b['side'], twist=b['twist'],
             head_yaw=b['head_yaw'], head_pitch=b['head_pitch'], head_roll=b['head_roll'],
             ankle_l=tuple(b['ankle_l']), ankle_r=tuple(b['ankle_r']),
             foot_pitch_l=b['foot_pitch_l'], foot_pitch_r=b['foot_pitch_r'],
             foot_roll_l=b['foot_roll_l'], foot_roll_r=b['foot_roll_r'],
             wrist_l=tuple(b['wrist_l']), wrist_r=tuple(b['wrist_r']),
             hand_dir_l=tuple(b['hand_dir_l']), hand_dir_r=tuple(b['hand_dir_r']),
             palm_l=tuple(b['palm_l']), palm_r=tuple(b['palm_r']))
    if b.get('elbow_pole_l') is not None:
        p['elbow_pole_l'] = tuple(b['elbow_pole_l'])
    if b.get('elbow_pole_r') is not None:
        p['elbow_pole_r'] = tuple(b['elbow_pole_r'])
    return build_pose(p)
