"""Cena 4 (18-24s): jarro arremessado as muralhas; flash-loop recompõe EXATO frame 0 da cena 1."""
import math
from stickman3d import lerp, smooth, clamp
import scene_01

def bez(p0, p1, p2, u):
    return tuple((1-u)**2*p0[i] + 2*(1-u)*u*p1[i] + u*u*p2[i] for i in range(3))

def get_state(t, tg):
    # camera: wide nas muralhas -> retorna exatamente a camera inicial da cena 1 ([0.2,1.75,-9.2], look [0.2,1.35,1.2])
    back = smooth(4.8, 5.35, t)
    push = smooth(3.5, 4.8, t)  # push-in durante o hold 21.5-22.8s (anti-freeze)
    cam_pos = [lerp(lerp(0.1, 0.28, push), 0.2, back), lerp(1.9, 1.75, back), lerp(lerp(-8.6, -8.0, push), -9.2, back)]
    look = [lerp(0.1, 0.2, back), lerp(1.3, 1.35, back), lerp(1.8, 1.2, back)]
    variant = "hall" if t >= 5.0 else "walls"
    if t < 3.5:
        u = smooth(0.4, 3.5, t)
        jb = bez((-0.45, 0.85, 0.9), (1.3, 4.15, 4.2), (0.2, 0.5, 7.3), u)
        tilt = 38 * u
        ball = {"pos": (jb[0], jb[1] + 1.88, jb[2] - 0.35), "r": 0.16, "glow": 0.0}
    elif t < 5.0:
        jb = (0.2, 0.45, 7.3); tilt = 38
        u = smooth(3.5, 4.9, t)  # bola rola/quica do portao p/ o primeiro plano
        ball = {"pos": (lerp(0.2, 2.25, u), 0.38 + abs(math.sin(u * math.pi * 3)) * (1-u) * 0.45, lerp(6.35, 2.1, u)), "r": 0.16, "glow": 0.0}
    else:
        jb = scene_01.JAR_POS; tilt = 0.0
        u = smooth(5.0, 6.0, t)
        b0 = scene_01.BALL_T0
        ball = {"pos": (lerp(2.6, b0[0], u), lerp(1.1, b0[1], u), lerp(1.1, b0[2], u)), "r": 0.17, "glow": 0.5 * u}
    throw = smooth(0.5, 1.4, t)
    point = smooth(5.2, 6.0, t)
    hr = (lerp(0.95, 0.55, throw), lerp(1.0, 2.25, throw), lerp(0.1, 0.55, throw))
    relax = smooth(3.5, 4.8, t)  # braço abaixa apos o arremesso (fecha o hold sem estatua)
    hr = (lerp(hr[0], 0.52, relax), lerp(hr[1], 1.18, relax), lerp(hr[2], 0.18, relax))
    hr = (lerp(hr[0], 0.98, point), lerp(hr[1], 1.98, point), lerp(hr[2], 0.38, point))
    expr = "surpreso" if point > 0.5 else ("tenso" if throw > 0.5 else "serio")
    flash = math.exp(-((t - 5.0) ** 2) / 0.018) if t > 4.6 else 0.0
    return {
        "camera_pos": cam_pos, "camera_look": look, "fov": 42, "variant": variant,
        "characters": [
            {"pos": (-1.25, 0.4), "yaw": 25, "role": "imperador", "robe": (126, 58, 242),
             "expr": expr, "tilt": -6 * point,
             "hand_r": hr, "hand_l": (-0.48, 0.82, 0.02),
             "foot_l_f": lerp(0.0, 0.15, point), "foot_r_f": lerp(0.0, -0.12, point)},
            {"pos": (-1.85, 2.8), "yaw": 55, "role": "guarda", "robe": (150, 60, 60),
             "expr": "serio", "hand_r": (0.40, 0.95, 0.05), "hand_l": (-0.40, 0.95, 0.05)},
            {"pos": (1.95, 0.4), "yaw": -45, "role": "guarda", "robe": (150, 60, 60),
             "expr": "serio", "hand_r": (0.75, 1.45, 0.20), "hand_l": (-0.40, 0.92, 0.05)},
        ],
        "boxes": [{"center": (1.35, 0.27, 2.4), "size": (1.9, 0.54, 1.9), "color": (150, 128, 112)}] if t >= 5.0 else [],
        "jar": {"base": jb, "height": 2.0, "radius": 0.72, "dragons": 13, "tilt": tilt},
        "ball": ball,
        "flash": clamp(flash, 0, 1),
        "hook_text": "13º DRAGÃO?!" if t >= 5.5 else None,
        "caption_idx": int(tg // 3),
    }
