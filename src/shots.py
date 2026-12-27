"""Roteiro de câmera + animação v2 (MODO_TESTE_10S).

4 planos, cortes reais em 0.0 / 2.2 / 4.8 / 7.6 s (30 fps -> frames 0, 66, 144, 228).
Cada personagem tem trilhas de keyframes INDEPENDENTES (nunca espelhadas).
"""
import numpy as np
from mathutil import lerp, clamp01
import rig

FPS = 30
DUR = 10.0
SHOTS = [(0.00, 2.20), (2.20, 4.80), (4.80, 7.60), (7.60, 10.00)]
LUCAS_POS = (-0.58, 0.0, 0.44)
BIA_POS = (0.66, 0.0, 0.66)


# ----------------------------------------------------------------- utilidades
def ease(u):
    u = clamp01(u)
    return u * u * (3.0 - 2.0 * u)


def track(keys, t):
    """keys = [(tempo, dict_de_overrides), ...] -> dict interpolado (smoothstep)."""
    if t <= keys[0][0]:
        return dict(keys[0][1])
    if t >= keys[-1][0]:
        return dict(keys[-1][1])
    for i in range(len(keys) - 1):
        t0, a = keys[i]
        t1, b = keys[i + 1]
        if t0 <= t <= t1:
            u = ease((t - t0) / max(t1 - t0, 1e-6))
            out = {}
            for k in set(list(a.keys()) + list(b.keys())):
                va = a.get(k, b.get(k))
                vb = b.get(k, va)
                out[k] = lerp(va, vb, u)
            return out
    return dict(keys[-1][1])


def walk(t, freq=1.85, amp=1.0, bob=0.028):
    """Ciclo de caminhada: quadril balança, braços contralaterais, sobe/desce."""
    ph = 2.0 * np.pi * freq * t
    out = dict(
        hip_L_pitch=0.55 * amp * np.sin(ph),
        hip_R_pitch=0.55 * amp * np.sin(ph + np.pi),
        kn_L=0.34 * amp * (1.0 - np.cos(ph)) * 0.85,
        kn_R=0.34 * amp * (1.0 - np.cos(ph + np.pi)) * 0.85,
        sh_L_pitch=0.42 * amp * np.sin(ph + np.pi),
        sh_R_pitch=0.42 * amp * np.sin(ph),
        el_L=0.26 + 0.16 * amp * (0.5 + 0.5 * np.sin(ph)),
        el_R=0.26 + 0.16 * amp * (0.5 + 0.5 * np.sin(ph + np.pi)),
        root_y=bob * (0.5 - 0.5 * np.cos(2 * ph)),
        spine_roll=0.035 * amp * np.sin(ph),
        squash_sy=1.0 - 0.012 * (0.5 - 0.5 * np.cos(2 * ph)),
        squash_sx=1.0 + 0.010 * (0.5 - 0.5 * np.cos(2 * ph)),
    )
    return out


def breath(t, phase=0.0, amp=1.0):
    s = np.sin(2.0 * np.pi * 0.28 * t + phase)
    return dict(spine_pitch=0.012 * amp * s, squash_sy=1.0 + 0.006 * amp * s,
                sh_L_yaw=0.10 + 0.012 * amp * s, sh_R_yaw=0.10 - 0.010 * amp * s)


def blink(t, times, dur=0.14):
    v = 0.0
    for bt in times:
        d = t - bt
        if 0.0 <= d <= dur:
            v = max(v, 1.0 - abs(d / dur * 2.0 - 1.0))
    return v


# ----------------------------------------------------------------- LUCAS
def lucas_pose(t):
    """0.0-1.15 caminha rápido; 1.15-1.75 freia; 1.75-2.2 olha o celular (supresa).
       2.2-4.8 mostra a tela, gesticula; 4.8-7.6 recua meio passo, cruza os braços, ri.
       7.6-10.0 conversa e se inclina para frente no fim (fecha o loop do olhar)."""
    base = dict(rig.DEFAULT_POSE)
    base.update(rig.EXPR_NEUTRAL)
    base["root_x"], base["root_z"] = LUCAS_POS[0], LUCAS_POS[2]
    base["root_yaw"] = -1.36

    # ---- caminhada (0 a 1.15) com frenagem
    if t < 1.30:
        w = walk(t, freq=1.95, amp=1.0 if t < 0.85 else 0.55)
        base.update(w)
        # derrapagem/frenagem: inclina para trás e abre os braços
        if t > 0.85:
            u = ease((t - 0.85) / 0.45)
            base["spine_pitch"] = lerp(base["spine_pitch"], -0.16, u)
            base["sh_L_pitch"] = lerp(base["sh_L_pitch"], 0.62, u)
            base["sh_R_pitch"] = lerp(base["sh_R_pitch"], 0.62, u)
            base["sh_L_yaw"] = lerp(base["sh_L_yaw"], 0.45, u)
            base["sh_R_yaw"] = lerp(base["sh_R_yaw"], 0.45, u)
            base["el_L"] = lerp(base["el_L"], 0.62, u)
            base["el_R"] = lerp(base["el_R"], 0.62, u)
            base["root_y"] = lerp(base["root_y"], 0.0, u)
        base["root_x"] = LUCAS_POS[0] + 0.22 * min(t / 1.15, 1.0)
        base["head_pitch"] = 0.03
    else:
        base["root_x"] = LUCAS_POS[0] + 0.22
    # ---- pega o celular no bolso e olha (1.3 - 2.2)
    if 1.15 <= t < 2.4:
        u = ease((t - 1.15) / 0.55)
        base.update(rig.EXPR_SURPRISE if t < 1.95 else rig.EXPR_CURIOUS)
        base["sh_R_pitch"] = lerp(0.62, 0.28, u)
        base["sh_R_yaw"] = lerp(0.45, 0.18, u)
        base["el_R"] = lerp(0.62, 2.15, u)
        base["el_yaw_R"] = lerp(0.0, 1.01, u)
        base["sh_L_pitch"] = lerp(0.62, 0.26, u)
        base["sh_L_yaw"] = lerp(0.45, 0.20, u)
        base["el_L"] = lerp(0.62, 0.42, u)
        base["head_pitch"] = lerp(0.03, -0.30, ease((t - 1.35) / 0.5))
        base["spine_pitch"] = lerp(0.0, 0.14, u)
        base["root_y"] = 0.0
        base["mouth_open"] = 0.55 if 1.5 < t < 1.8 else 0.16
        base["phone_vis"] = 1.0 if t > 1.22 else 0.0
        base["brow_lift"] = 0.012 if t < 1.9 else 0.004

    # ---- plano 2: vira para a Bia, mostra a tela, aponte
    if 2.4 <= t < 4.8:
        u2 = ease((t - 2.4) / 0.7)
        base["phone_vis"] = 1.0
        base.update(rig.EXPR_TALK)
        base["root_yaw"] = lerp(-1.36, -1.52, u2)
        base["head_yaw"] = lerp(0.05, 0.22, u2)
        base["head_pitch"] = 0.05
        base["sh_R_pitch"] = 0.28
        base["sh_R_yaw"] = 0.18
        base["el_R"] = 1.75
        base["el_yaw_R"] = 0.80
        # braço esquerdo gesticula em ritmo próprio (assimétrico)
        gest = np.sin(2.0 * np.pi * 1.35 * (t - 2.4))
        base["sh_L_pitch"] = 0.62 + 0.30 * gest
        base["sh_L_yaw"] = 0.52 + 0.16 * gest
        base["el_L"] = 0.85 + 0.35 * gest
        base["wr_L"] = 0.2 * gest
        base["spine_pitch"] = 0.06
        base["spine_yaw"] = -0.10 * u2
        base["mouth_open"] = 0.18 + 0.20 * max(0.0, np.sin(2.0 * np.pi * 1.9 * (t - 2.6)))

    # ---- plano 3: recua meio passo, cruza os braços, ri balançando a cabeça
    if 4.8 <= t < 7.65:
        u3 = ease((t - 4.8) / 0.55)
        base.update(rig.EXPR_LAUGH)
        base["root_yaw"] = lerp(-1.52, -1.28, u3)
        base["root_z"] = LUCAS_POS[2] + 0.16 * u3          # meio passo para trás
        base["root_y"] = 0.0
        base["phone_vis"] = 0.0 if t > 5.2 else 1.0
        cross = ease((t - 5.15) / 0.45)
        shrug = 1.0 + 0.20 * np.sin(2.0 * np.pi * 1.9 * (t - 5.1))
        base["sh_L_pitch"] = lerp(0.42, 0.30 * shrug, cross)
        base["sh_L_yaw"] = lerp(0.30, 0.34 * shrug, cross)
        base["el_L"] = lerp(0.85, 1.05 * shrug, cross)
        base["el_yaw_L"] = lerp(0.10, 0.22, cross)
        base["sh_R_pitch"] = lerp(0.42, 0.30 * shrug, cross)
        base["sh_R_yaw"] = lerp(0.30, 0.34 * shrug, cross)
        base["el_R"] = lerp(0.85, 1.05 * shrug, cross)
        base["el_yaw_R"] = lerp(0.10, 0.22, cross)
        shake = np.sin(2.0 * np.pi * 2.25 * (t - 5.2)) * 0.16 * ease((t - 5.2) / 0.3)
        base["head_yaw"] = lerp(0.10, 0.34, u3) + shake
        base["head_roll"] = 0.10 * shake
        base["head_pitch"] = -0.05 + 0.05 * abs(shake)
        base["spine_pitch"] = -0.06 + 0.05 * np.sin(2.0 * np.pi * 1.9 * (t - 5.0))
        base["mouth_open"] = 0.34 + 0.22 * abs(np.sin(2.0 * np.pi * 1.9 * (t - 5.0)))

    # ---- plano 4: conversa relaxada, inclina-se para frente no fim
    if t >= 7.65:
        u4 = ease((t - 7.65) / 1.2)
        base.update(rig.EXPR_SMILE)
        base["root_yaw"] = lerp(-1.28, -1.20, u4)
        base["root_z"] = LUCAS_POS[2] + 0.16
        # braço esquerdo desce, direito faz um gesto curto
        base["sh_L_pitch"] = lerp(0.34, 0.34, u4)
        base["sh_L_yaw"] = lerp(0.34, 0.26, u4)
        base["el_L"] = lerp(1.05, 0.55, u4)
        base["sh_R_pitch"] = lerp(0.42, 0.62 + 0.26 * np.sin(2.0 * np.pi * 0.9 * (t - 7.8)), u4)
        base["sh_R_yaw"] = 0.42
        base["el_R"] = 0.75 + 0.28 * np.sin(2.0 * np.pi * 0.9 * (t - 7.8) + 0.7)
        base["el_yaw_R"] = lerp(0.22, 0.55, u4)
        base["head_yaw"] = 0.20 + 0.08 * np.sin(2.0 * np.pi * 0.55 * (t - 7.7))
        base["head_pitch"] = 0.05
        base["spine_pitch"] = 0.05
        base["mouth_open"] = 0.12 + 0.16 * max(0.0, np.sin(2.0 * np.pi * 0.8 * (t - 7.9)))
        # inclinação final (fecha o loop de leitura)
        lean = ease((t - 9.15) / 0.85)
        base["spine_pitch"] = lerp(base["spine_pitch"], 0.20, lean)
        base["head_pitch"] = lerp(base["head_pitch"], -0.10, lean)
        base["root_x"] = LUCAS_POS[0] + 0.05 * lean
        base["sh_L_pitch"] = lerp(base["sh_L_pitch"], 0.55, lean)

    # respiração sempre presente (fase própria, independente da Bia)
    s_br = np.sin(2.0 * np.pi * 0.28 * t)
    base["spine_pitch"] = base.get("spine_pitch", 0.0) + 0.011 * s_br
    base["squash_sy"] = base.get("squash_sy", 1.0) + 0.005 * s_br
    base["sh_L_yaw"] = base.get("sh_L_yaw", 0.1) + 0.008 * s_br
    base["blink"] = blink(t, (0.62, 2.05, 3.35, 4.15, 5.75, 7.15, 8.45, 9.55))
    base["pupil_scale"] = 1.0
    return base


# ----------------------------------------------------------------- BIA
def bia_pose(t):
    """Entra da direita no plano 2, aponta para o celular, depois mão no queixo e sorriso;
       no plano 4 conversa com ritmo próprio (mais contido que o Lucas)."""
    base = dict(rig.DEFAULT_POSE)
    base.update(rig.EXPR_NEUTRAL)
    base["root_x"], base["root_z"] = BIA_POS[0], BIA_POS[2]
    base["root_yaw"] = 1.30

    # ---- plano 1: fora de quadro (entra só no plano 2)
    if t < 2.2:
        base["root_x"] = BIA_POS[0] + 1.55
        base["root_z"] = BIA_POS[2] + 3.10
        base.update(walk(t, freq=1.75, amp=0.95, bob=0.024))
        base.update(rig.EXPR_SMILE)

    # ---- plano 2: aproxima-se da direita, para, aponta para o celular
    if 2.2 <= t < 4.8:
        u = ease((t - 2.2) / 1.05)
        base["root_x"] = lerp(BIA_POS[0] + 1.55, BIA_POS[0] + 0.12, u)
        base["root_z"] = lerp(BIA_POS[2] + 3.10, BIA_POS[2] - 0.04, u)
        if u < 0.98:
            base.update(walk(t, freq=1.75, amp=0.85, bob=0.024))
        base["root_yaw"] = lerp(1.30, 1.56, u)
        base["head_yaw"] = lerp(-0.06, 0.16, u)
        base.update(rig.EXPR_CURIOUS)
        ap = ease((t - 3.30) / 0.40)
        base["sh_L_pitch"] = lerp(0.25, 1.48, ap)
        base["sh_L_yaw"] = lerp(0.20, -0.34, ap)
        base["el_L"] = lerp(0.35, 0.42, ap)
        base["wr_L"] = lerp(0.0, 0.30, ap)
        base["sh_R_pitch"] = 0.20 + 0.05 * np.sin(2.0 * np.pi * 0.7 * t)
        base["el_R"] = 0.30
        base["head_pitch"] = lerp(0.02, -0.14, ap)
        base["mouth_open"] = 0.10 + 0.22 * max(0.0, np.sin(2.0 * np.pi * 1.6 * (t - 3.4)))
        # leve inclinação de tronco para o lado (postura própria)
        base["spine_roll"] = 0.05 * np.sin(2.0 * np.pi * 0.5 * t)

    # ---- plano 3: mão no queixo, sorriso, escuta o Lucas
    if 4.8 <= t < 7.65:
        u = ease((t - 4.8) / 0.6)
        base.update(rig.EXPR_SMILE)
        base["root_yaw"] = lerp(1.56, 1.44, u)
        base["head_yaw"] = lerp(0.16, 0.20, u)
        chin = ease((t - 5.05) / 0.5)
        # escuta com as maos soltas a frente (ficam abaixo da linha do rosto do Lucas)
        base["sh_L_pitch"] = lerp(1.48, 0.60, chin)
        base["sh_L_yaw"] = lerp(-0.34, 0.10, chin)
        base["el_L"] = lerp(0.42, 1.30, chin)
        base["el_yaw_L"] = lerp(0.0, 0.35, chin)
        base["wr_L"] = lerp(0.30, 0.18, chin)
        base["sh_R_pitch"] = 0.30 + 0.10 * np.sin(2.0 * np.pi * 0.7 * (t - 4.8))
        base["el_R"] = 0.42
        base["head_pitch"] = -0.04
        base["head_roll"] = 0.06 * np.sin(2.0 * np.pi * 0.6 * (t - 4.9))
        base["mouth_smile"] = 0.9
        base["mouth_open"] = 0.06 + 0.10 * max(0.0, np.sin(2.0 * np.pi * 0.55 * (t - 5.0)))
        base["spine_roll"] = 0.04 * np.sin(2.0 * np.pi * 0.45 * (t - 4.8) + 1.1)
        base["spine_pitch"] = 0.03

    # ---- plano 4: conversa, aponta para a rua, ri
    if t >= 7.65:
        u = ease((t - 7.65) / 1.0)
        base.update(rig.EXPR_SMILE)
        base["root_yaw"] = lerp(1.44, 1.34, u)
        base["head_yaw"] = 0.12 + 0.10 * np.sin(2.0 * np.pi * 0.5 * (t - 7.7))
        base["head_pitch"] = 0.02
        base["sh_L_pitch"] = lerp(0.60, 0.55, u) + 0.35 * np.sin(2.0 * np.pi * 0.75 * (t - 7.9))
        base["sh_L_yaw"] = -0.10
        base["el_L"] = 0.90 + 0.45 * np.sin(2.0 * np.pi * 0.75 * (t - 7.9) + 0.9)
        base["sh_R_pitch"] = 0.32
        base["el_R"] = 0.40
        base["mouth_open"] = 0.10 + 0.20 * max(0.0, np.sin(2.0 * np.pi * 0.65 * (t - 8.0)))
        base["mouth_smile"] = 0.85

    # respiração com fase diferente da do Lucas
    bs = np.sin(2.0 * np.pi * 0.31 * t + 2.1)
    base["spine_pitch"] = base.get("spine_pitch", 0.0) + 0.011 * bs
    base["squash_sy"] = base.get("squash_sy", 1.0) + 0.005 * bs
    base["blink"] = blink(t, (1.15, 2.85, 4.05, 5.45, 6.65, 7.95, 9.15))
    return base


# ----------------------------------------------------------------- câmera
def camera(t):
    """Câmera por plano; dentro do plano faz um movimento lento (nunca estático)."""
    if t < 2.2:                                        # S1 gancho: rua aberta ao fundo (céu)
        u = ease(t / 2.2)
        eye = np.array([1.62 - 0.16 * u, 1.24 + 0.04 * u, 2.95 - 0.35 * u])
        tgt = np.array([-0.52 - 0.04 * u, 1.02 + 0.02 * u, 0.30])
        return eye, tgt, 42.0
    if t < 4.8:                                        # S2 dois personagens, médio
        u = ease((t - 2.2) / 2.6)
        eye = np.array([0.10 + 0.14 * u, 1.28 + 0.03 * u, -3.45 + 0.18 * u])
        tgt = np.array([0.16, 1.04, 0.62])
        return eye, tgt, 40.0
    if t < 7.6:                                        # S3 contra-plano sobre o ombro
        u = ease((t - 4.8) / 2.8)
        eye = np.array([2.72 - 0.12 * u, 1.58 - 0.03 * u, 1.92 + 0.16 * u])
        tgt = np.array([-0.58 + 0.10 * u, 1.14, 0.42])
        return eye, tgt, 41.0
    u = ease((t - 7.6) / 2.4)                          # S4 plano geral, órbita suave
    ang = -0.34 + 0.20 * u
    rad = 3.35 - 0.18 * u
    cx, cz = 0.10, 0.58
    eye = np.array([cx + rad * np.sin(ang), 1.14 + 0.10 * u, cz - rad * np.cos(ang)])
    tgt = np.array([cx - 0.06, 1.06, cz + 0.02])
    return eye, tgt, 43.0


def shot_index(t):
    for i, (a, b) in enumerate(SHOTS):
        if a <= t < b:
            return i
    return len(SHOTS) - 1


# legendas: 4-6 palavras, fora do rosto, y em [1320,1520] (terço inferior)
CAPTIONS = [
    (0.10, 2.10, "Olha o que ele achou!", 1430),
    (2.30, 4.70, "Ninguém acreditou na hora.", 1410),
    (4.90, 7.50, "Dois estilos, uma cidade.", 1445),
    (7.70, 9.92, "Agora manda o seu roteiro.", 1420),
]
