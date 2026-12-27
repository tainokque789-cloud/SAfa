"""Roteiro v3: 4 planos, pose por personagem + cabeca com LOOK-AT real
(a cabeca aponta para o alvo: o celular na mao ou o rosto do outro).

As trilhas de corpo vem de `shots` (v2) e sao reescritas aqui: posicao no mundo,
olhar e expressao (tile do atlas de rosto).
"""
import numpy as np

import body
import rig
import shots as S2

LUCAS_POS = (-0.58, 0.0, 1.32)
BIA_POS = (0.42, 0.0, 1.06)
CUTS = (0.0, 2.2, 4.8, 7.6, 10.0)

CAPTIONS = [
    (0.10, 2.10, "Olha o que ele achou!", 1430),
    (2.30, 4.70, "Ninguém acreditou na hora.", 1410),
    (4.90, 7.50, "Dois estilos, uma cidade.", 1445),
    (7.70, 9.92, "Agora manda o seu roteiro.", 1420),
]


def camera(t):
    """4 planos de corpo inteiro (legenda sempre sobre as pernas/chao, nunca rosto/torso)."""
    if t < 2.2:                                   # S1: Lucas 3/4, corpo inteiro
        k = S2.ease(t / 2.2)
        eye = np.array([1.62 - 0.12 * k, 1.22 + 0.05 * k, 4.45 - 0.20 * k])
        tgt = np.array([-0.50 - 0.04 * k, 1.02, 1.30])
        return eye, tgt, 40.0
    if t < 4.8:                                   # S2: dois-shot
        k = S2.ease((t - 2.2) / 2.6)
        eye = np.array([-0.10 + 0.12 * k, 1.30 + 0.02 * k, 4.85 + 0.20 * k])
        tgt = np.array([-0.10, 1.02, 1.16])
        return eye, tgt, 40.0
    if t < 7.6:                                   # S3: Bia sozinha, angulo baixo
        k = S2.ease((t - 4.8) / 2.8)
        eye = np.array([2.05 - 0.22 * k, 1.20 + 0.04 * k, 4.75 - 0.16 * k])
        tgt = np.array([0.40, 1.02, 1.06])
        return eye, tgt, 38.0
    k = S2.ease((t - 7.6) / 2.4)                  # S4: plano geral orbitando
    ang = 0.14 + 0.18 * k
    cx, cz, r = -0.05, 1.20, 5.90
    eye = np.array([cx + np.sin(ang) * r, 1.42 + 0.05 * k, cz + np.cos(ang) * r])
    tgt = np.array([-0.08, 1.05, 1.20])
    return eye, tgt, 40.0


def _expr(pose):
    """Mapeia o estado dos olhos/boca para um tile do atlas de expressao."""
    if pose.get("blink", 0.0) > 0.55:
        return "piscando"
    if pose.get("brow_lift", 0.0) > 0.009 and pose.get("mouth_open", 0.0) > 0.35:
        return "surpresa"
    if pose.get("mouth_open", 0.0) > 0.22:
        return "falando"
    if pose.get("mouth_smile", 0.0) > 0.55:
        return "sorriso"
    return "neutro"


def _head_of(pose):
    c, _ = body.head_frame(pose)
    return c


def _look(pose, target, weight=0.9, clamp_pitch=0.55):
    """LOOK-AT: aponta a cabeca para o alvo no mundo (constraint real, nao keyframe)."""
    head = _head_of(pose)
    d = np.asarray(target, dtype=np.float64) - head
    n = np.linalg.norm(d)
    if n < 1e-6:
        return pose
    d /= n
    # volta para o espaco local do personagem (root_yaw)
    yaw_root = pose.get("root_yaw", 0.0)
    ca, sa = np.cos(-yaw_root), np.sin(-yaw_root)
    dl = np.array([ca * d[0] + sa * d[2], d[1], -sa * d[0] + ca * d[2]])
    yaw = np.arctan2(-dl[0], -dl[2])
    pitch = np.arcsin(np.clip(dl[1], -1.0, 1.0))
    # desconta o que a coluna ja gira (a cabeca nao precisa compensar tudo)
    yaw -= pose.get("spine_yaw", 0.0)
    pitch -= pose.get("spine_pitch", 0.0)
    pitch = float(np.clip(pitch, -clamp_pitch, clamp_pitch))
    yaw = float(np.clip(yaw, -0.95, 0.95))
    pose["head_yaw"] = (1 - weight) * pose.get("head_yaw", 0.0) + weight * yaw
    pose["head_pitch"] = (1 - weight) * pose.get("head_pitch", 0.0) + weight * pitch
    return pose


def poses(t):
    """Devolve (pose_lucas, pose_bia, expr_lucas, expr_bia)."""
    lucas = S2.lucas_pose(t)
    bia = S2.bia_pose(t)
    lucas["root_x"], lucas["root_z"] = LUCAS_POS[0], LUCAS_POS[2]
    bia["root_x"], bia["root_z"] = BIA_POS[0], BIA_POS[2]
    if 2.4 <= t < 7.6:
        lucas["root_x"] += 0.22
        bia["root_x"] -= 0.10

    # ---- alvos do olhar (celular na mao / rosto do outro)
    hand = body.bone_point(lucas, "hand_R", 0.75)
    if t < 1.15:
        pass
    elif t < 2.2:
        _look(lucas, hand, weight=0.85)
    elif t < 4.8:
        _look(lucas, _head_of(bia), weight=0.75)
        _look(bia, hand, weight=0.80)
    elif t < 7.6:
        _look(lucas, _head_of(bia), weight=0.80)
        _look(bia, _head_of(lucas), weight=0.80)
    else:
        _look(lucas, _head_of(bia), weight=0.70)
        _look(bia, _head_of(lucas), weight=0.72)
    return lucas, bia, _expr(lucas), _expr(bia)
