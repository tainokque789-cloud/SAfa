"""Animação: poses por plano, movimento real de câmera, legendas, névoa.
Todas as oscilações usam fase 2*pi*t/10 para o loop fechar matematicamente."""
import numpy as np
from ..engine.mat3 import norm, F32, smoothstep, ease_in_out, ease_out, ease_in

T_TOTAL = 10.0
TAU = 2 * np.pi / T_TOTAL

AC_GRILLE = np.array([-0.48, 1.905, -1.66], F32)
CHAR_ROOT = np.array([0.85, 0.0, -0.72], F32)


def _p(**kw):
    base = dict(root=tuple(CHAR_ROOT), yaw=3.24, spine_bend=0.03, spine_twist=-0.04,
                spine_side=0.0, chest_bend=0.02, chest_twist=-0.05, neck_pitch=-0.04,
                neck_yaw=0.05, neck_roll=0.0, head_pitch=-0.10, head_yaw=0.08,
                head_roll=0.02, brow=0.30, brow_up=0.20, lids=1.0, mouth=0.05, jaw=0.0,
                gaze=(0.0, 0.0), marks_power=0.0, seq=(1,) * 7)
    base.update(kw)
    return base


ARM_IDLE_R = dict(abduct=0.13, flex=0.06, twist=0.0, elbow=0.30, fore_twist=0.10,
                  wrist_roll=0.0, wrist_pitch=0.06, curl=0.32, spread=0.0)
ARM_IDLE_L = dict(abduct=0.12, flex=0.03, twist=0.0, elbow=0.22, fore_twist=-0.08,
                  wrist_roll=0.0, wrist_pitch=0.02, curl=0.28, spread=0.0)

# ---- poses-chave -----------------------------------------------------------
P_LOOP = _p(armR=dict(ARM_IDLE_R), armL=dict(ARM_IDLE_L), legs=dict(knee=0.05),
            head_pitch=-0.16, head_yaw=0.16, brow=0.42, brow_up=0.30, mouth=0.10,
            neck_pitch=-0.05)

P_TENSE = _p(spine_bend=0.10, chest_bend=0.06, chest_twist=0.10, yaw=3.20,
             neck_pitch=-0.10, head_pitch=-0.22, head_yaw=0.22, head_roll=0.05,
             brow=0.95, brow_up=0.55, lids=0.80, mouth=0.35, jaw=0.10,
             armR=dict(abduct=0.26, flex=0.62, twist=0.10, elbow=1.55, fore_twist=0.22,
                       wrist_roll=0.10, wrist_pitch=0.18, curl=0.62, spread=0.15),
             armL=dict(abduct=0.16, flex=0.10, twist=0.0, elbow=0.30, fore_twist=-0.08,
                       wrist_roll=0.0, wrist_pitch=0.04, curl=0.35, spread=0.0),
             legs=dict(knee=0.09), marks_power=0.22)

P_ACT = _p(spine_bend=0.06, chest_bend=0.04, chest_twist=0.14, yaw=3.16,
           neck_pitch=0.02, head_pitch=0.16, head_yaw=-0.10, head_roll=-0.04,
           brow=0.30, brow_up=0.45, lids=1.0, mouth=0.15, jaw=0.14, gaze=(-0.2, -0.6),
           armR=dict(abduct=0.30, flex=0.52, twist=0.14, elbow=1.70, fore_twist=0.25,
                     wrist_roll=0.14, wrist_pitch=0.10, curl=0.22, spread=0.20),
           armL=dict(abduct=0.14, flex=0.06, twist=0.0, elbow=0.34, fore_twist=-0.08,
                     wrist_roll=0.0, wrist_pitch=0.04, curl=0.30, spread=0.0),
           legs=dict(knee=0.07), marks_power=1.0)

P_RELIEF = _p(spine_bend=0.02, chest_bend=0.0, chest_twist=0.02, yaw=3.26,
              neck_pitch=-0.02, head_pitch=-0.24, head_yaw=0.10, head_roll=0.0,
              brow=0.10, brow_up=0.15, lids=0.55, mouth=-0.10, jaw=0.06,
              armR=dict(abduct=0.22, flex=0.30, twist=0.05, elbow=0.85, fore_twist=0.15,
                        wrist_roll=0.05, wrist_pitch=0.10, curl=0.30, spread=0.05),
              armL=dict(ARM_IDLE_L), legs=dict(knee=0.04), marks_power=0.75)


def lerp_pose(a, b, t):
    out = {}
    for k in a:
        va, vb = a[k], b.get(k, a[k])
        if isinstance(va, dict):
            out[k] = {}
            for kk in va:
                vv = vb.get(kk, va[kk]) if isinstance(vb, dict) else va[kk]
                out[k][kk] = va[kk] + (vv - va[kk]) * t
        elif isinstance(va, tuple):
            out[k] = tuple(np.asarray(va, float) + (np.asarray(vb, float) - np.asarray(va, float)) * t)
        elif isinstance(va, (int, float)):
            out[k] = va + (vb - va) * t
        else:
            out[k] = vb if t > 0.5 else va
    return out


def _arm_raise(pose, amt):
    """mistura armR para a pose erguida (usada no plano B)."""
    return pose


def character_pose(t):
    # A: 0 -> 2.5 (loop -> tenso)
    if t < 2.5:
        f = ease_in_out(smoothstep(0.55, 2.30, t))
        pose = lerp_pose(P_LOOP, P_TENSE, f)
        blink = _blink(t, [1.35])
        breath = np.sin(TAU * t * 2.0)
        pose["chest_bend"] += 0.012 * breath
        pose["spine_bend"] += 0.010 * breath
        pose["marks_power"] = 0.0
    elif t < 5.0:
        f = ease_in_out(smoothstep(2.55, 3.35, t))
        pose = lerp_pose(P_TENSE, P_TENSE, 0.0)
        pose = dict(P_TENSE)
        for k, v in P_TENSE.items():
            pose[k] = v
        add = 0.03 * np.sin(TAU * t * 3.0)
        pose["head_yaw"] = P_TENSE["head_yaw"] + 0.02 * np.sin(TAU * t * 2.0)
        pose["chest_bend"] = P_TENSE["chest_bend"] + 0.012 * np.sin(TAU * t * 2.0)
        pulse = 0.22 + 0.10 * (0.5 + 0.5 * np.sin(TAU * t * 5.0))
        pose["marks_power"] = pulse
        blink = _blink(t, [3.05, 4.35])
        breath = 0.0
    elif t < 7.5:
        f = ease_in_out(smoothstep(5.1, 5.9, t))
        pose = lerp_pose(P_TENSE, P_ACT, f)
        # sequência de acendimento dos anéis
        seq = []
        for i in range(7):
            t0 = 5.25 + i * 0.16
            seq.append(float(smoothstep(t0, t0 + 0.10, t)))
        pose["seq"] = tuple(seq)
        pose["marks_power"] = 0.25 + 0.85 * smoothstep(5.2, 7.2, t)
        pose["chest_bend"] = pose["chest_bend"] + 0.014 * np.sin(TAU * t * 2.0)
        blink = _blink(t, [6.55])
        breath = 0.0
    else:
        f = ease_in_out(smoothstep(7.6, 8.7, t))
        pose = lerp_pose(P_ACT, P_RELIEF, f)
        g = ease_in_out(smoothstep(8.9, 9.95, t))
        pose = lerp_pose(pose, P_LOOP, g)
        pose["seq"] = tuple([1.0] * 7)
        pose["marks_power"] = 0.9 * (1 - smoothstep(8.7, 9.6, t))
        blink = _blink(t, [8.45, 9.55])
        breath = np.sin(TAU * t * 2.0)
    pose["lids"] = min(pose.get("lids", 1.0), blink) if blink < 1 else pose.get("lids", 1.0)
    if blink < 1.0:
        pose["lids"] = blink
    return pose


def _blink(t, times, dur=0.16):
    v = 1.0
    for bt in times:
        d = abs(t - bt)
        if d < dur:
            v = min(v, 0.08 + 0.92 * (d / dur) ** 0.8)
    return v


def grille_state(t):
    """(abertura 0..1, flap 0..1, led, led_power, jitter)"""
    if t < 2.5:
        grille = 0.0
        flap = 0.02 + 0.02 * np.sin(TAU * t * 6)
        jit = 0.0
        for ts in (0.10, 0.62, 1.18, 1.86):
            d = t - ts
            if 0 <= d < 0.22:
                jit = 1.0 - d / 0.22
        led = (1.0, 0.42, 0.13)
        lp = 1.5 + 0.9 * (0.5 + 0.5 * np.sin(TAU * t * 4))
    elif t < 5.0:
        grille = 0.0
        flap = 0.03
        jit = 0.0
        led = (1.0, 0.40, 0.12)
        lp = 1.2 + 0.5 * np.sin(TAU * t * 3)
    elif t < 7.5:
        grille = float(smoothstep(5.15, 6.9, t))
        flap = float(smoothstep(5.05, 6.2, t)) * 0.95
        jit = 0.0
        led = (0.42, 0.86, 1.0)
        lp = 1.6 + 1.6 * smoothstep(5.2, 6.6, t)
    else:
        g_close = smoothstep(9.30, 9.85, t)
        grille = float(1.0 - g_close)
        flap = float((1.0 - smoothstep(9.25, 9.75, t)) * 0.95)
        jit = 1.0 if 9.84 < t < 9.97 else 0.0
        led = tuple(np.array([0.42, 0.86, 1.0]) * (1 - smoothstep(9.55, 9.9, t))
                    + np.array([1.0, 0.42, 0.13]) * smoothstep(9.55, 9.9, t))
        lp = 2.2 * (1 - smoothstep(9.6, 9.95, t)) + 1.6 * smoothstep(9.6, 9.95, t)
    return grille, flap, led, lp, jit


def camera(t):
    """Retorna (eye, target, fpx) com movimentos reais por plano."""
    sway = np.array([0.012 * np.sin(TAU * t), 0.008 * np.sin(TAU * t * 2 + 1.1), 0.0], F32)
    if t < 2.5:
        f = ease_in_out(t / 2.5)
        eye = np.array([0.10, 1.12, 0.58], F32) * (1 - f) + np.array([0.06, 1.135, 0.14], F32) * f
        tgt = np.array([-0.40, 1.66, -1.75], F32) * (1 - f) + np.array([-0.48, 1.78, -1.75], F32) * f
        eye = eye + sway * 0.5
    elif t < 5.0:
        u = (t - 2.5) / 2.5
        f = ease_in_out(u)
        eye = np.array([1.47, 1.60, 0.20], F32) * (1 - f) + np.array([1.18, 1.575, 0.22], F32) * f
        tgt = np.array([0.85, 1.575, -0.72], F32) * (1 - f) + np.array([0.80, 1.570, -0.70], F32) * f
        eye = eye + sway * 0.8
    elif t < 7.5:
        u = ease_in_out((t - 5.0) / 2.5)
        az = 0.58 - 0.26 * u          # 15 graus de órbita em torno do pulso
        r = 1.02 - 0.03 * u
        wr = np.array([0.719, 1.252, -0.383], F32)
        eye = wr + np.array([np.sin(az) * r, 0.13 - 0.03 * u, np.cos(az) * r], F32)
        tgt = wr + np.array([-0.005, 0.235, -0.22], F32)
        eye = eye + sway * 0.6
        FPX_C = 1660.0            # lente um pouco mais aberta no plano do pulso
    else:
        u = (t - 7.5) / 2.5
        # fechado na grelha -> recuo até a pose exata de A em t=0
        eye0 = np.array([-0.05, 1.53, -0.42], F32)
        tgt0 = np.array([-0.47, 1.90, -1.70], F32)
        breathe = 0.006 * np.sin(TAU * t * 2.0)
        eye = eye0 + np.array([0, breathe, 0.010 * np.sin(TAU * t * 2.0)], F32)
        tgt = tgt0
        g = ease_in_out(smoothstep(9.02, 9.9667, t))
        eyeA = np.array([0.10, 1.12, 0.58], F32)
        tgtA = np.array([-0.40, 1.66, -1.75], F32)
        eye = eye * (1 - g) + (eyeA + sway * 0.5) * g
        tgt = tgt * (1 - g) + tgtA * g
    fpx = FPX_C if 5.0 <= t < 7.5 else 1782.0
    return eye, tgt, fpx


def mist_state(t):
    """Névoa periódica: densidade, camadas e halo frio."""
    ph = TAU * t
    # densidade: 0,55 no loop
    if t < 2.5:
        dens = 0.30 + 0.16 * smoothstep(0.0, 1.4, t) - 0.03 * smoothstep(2.0, 2.5, t)
        halo = 0.0
    elif t < 5.0:
        dens = 0.34
        halo = 0.0
    elif t < 7.5:
        dens = 0.34 + 0.10 * smoothstep(5.2, 7.4, t)
        halo = 1.5 * smoothstep(5.6, 7.3, t)
    else:
        dens = 0.44 + 0.30 * smoothstep(7.6, 9.0, t) - 0.44 * smoothstep(9.1, 9.95, t)
        halo = 1.5 + 2.6 * smoothstep(7.6, 9.1, t) - 4.1 * smoothstep(9.15, 9.96, t)
    return dict(
        density=dens,
        halo=dict(pos=AC_GRILLE + np.array([0, -0.02, 0.10], F32),
                  axis=(0.02, -0.34, 1.0), sigma=0.42 + 0.12 * np.sin(ph),
                  falloff=0.45, power=max(halo, 0.0) * 0.55,
                  color=(0.55, 0.80, 1.0)),
        layers=[
            dict(z=-1.25, density=dens * 1.15, freq=1.6, falloff=2.4, far=7.0,
                 seed=1.7, sx=0.05, sy=0.28),
            dict(z=-0.35, density=dens * 0.70, freq=2.1, falloff=2.8, far=5.5,
                 seed=4.2, sx=-0.04, sy=0.22),
            dict(z=0.55, density=dens * 0.34, freq=2.7, falloff=3.2, far=4.0,
                 seed=8.9, sx=0.06, sy=0.18),
        ])


CAPTIONS = [
    (0.18, 2.42, ["CALOR EXTREMO", "O AR FALHOU"]),
    (2.68, 4.88, ["O CALOR NÃO CEDE"]),
    (5.14, 7.42, ["UM TOQUE", "ACENDE O PULSO"]),
    (7.66, 9.86, ["O AMBIENTE ESFRIA"]),
]


def caption_at(t):
    for t0, t1, lines in CAPTIONS:
        if t0 <= t <= t1:
            fin = smoothstep(t0, t0 + 0.14, t)
            fout = 1.0 - smoothstep(t1 - 0.16, t1, t)
            return lines, float(min(fin, fout))
    return None, 0.0


def shot_index(t):
    return 0 if t < 2.5 else 1 if t < 5.0 else 2 if t < 7.5 else 3
