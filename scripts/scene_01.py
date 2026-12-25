"""Cena 1 (0-6s): PAYOFF-FIRST. Imperador poe a bola na boca do 13o dragao. Frame0 = referencia do loop."""
import math
from stickman3d import lerp, smooth, clamp

JAR_POS = (1.35, 0.52, 2.4)
BALL_T0 = (1.35, 2.28, 2.12)

def get_state(t, tg):
    cam_pos = [lerp(0.2, 0.9, t/6), lerp(1.75, 1.9, t/6), lerp(-9.2, -8.2, t/6)]
    ball_y = 2.28 + 0.25 * smooth(0.8, 2.2, t)
    glow = 0.9 * smooth(0.8, 1.6, t) * (1 - smooth(2.4, 3.2, t))
    return {
        "camera_pos": cam_pos, "camera_look": [0.2, 1.35, 1.2], "fov": 42, "variant": "hall",
        "characters": [
            {"pos": (-1.25, 0.4), "yaw": 25, "role": "imperador", "robe": (126, 58, 242),
             "expr": "surpreso", "tilt": -6 * smooth(0.0, 1.5, t),
             "hand_r": (0.98, 1.98, 0.38), "hand_l": (-0.48, 0.82, 0.02),
             "foot_l_f": 0.15, "foot_r_f": -0.12},
            {"pos": (-1.85, 2.8), "yaw": 55, "role": "guarda", "robe": (150, 60, 60),
             "expr": "serio", "hand_r": (0.40, 0.95, 0.05), "hand_l": (-0.40, 0.95, 0.05)},
            {"pos": (1.95, 0.4), "yaw": -45, "role": "guarda", "robe": (150, 60, 60),
             "expr": "serio", "hand_r": (0.75, 1.45, 0.20), "hand_l": (-0.40, 0.92, 0.05)},
        ],
        "boxes": [{"center": (1.35, 0.27, 2.4), "size": (1.9, 0.54, 1.9), "color": (150, 128, 112)}],
        "jar": {"base": JAR_POS, "height": 2.0, "radius": 0.72, "dragons": 13},
        "ball": {"pos": (1.35, ball_y, 2.12), "r": 0.17, "glow": glow},
        "hook_text": "13º DRAGÃO?!" if t < 3.0 else None,
        "caption_idx": int(tg // 3),
    }
