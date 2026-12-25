"""Cena 2 (6-12s): jarro suspenso sobre o fosso de fogo a direita; imperador reage a esquerda."""
import math
from stickman3d import lerp, smooth, clamp

JAR_POS = (0.85, 1.15, 3.0)

def get_state(t, tg):
    cam_pos = [lerp(0.1, -0.7, t/6), lerp(2.4, 1.7, t/6), lerp(-9.0, -7.6, t/6)]
    fall = smooth(3.5, 5.0, t)  # local: global 9.5-11.0s
    ball_y = lerp(3.43, 3.18, fall)
    ball_r = lerp(0.17, 0.07, fall)
    glow = 1.2 * math.exp(-((t - 5.0) ** 2) / 0.35)
    top = JAR_POS[1] + 2.20
    return {
        "camera_pos": cam_pos, "camera_look": [0.15, 1.3, 1.8], "fov": 46, "variant": "pit",
        "characters": [
            {"pos": (-1.35, -0.4), "yaw": 12, "role": "imperador", "robe": (126, 58, 242),
             "expr": "tenso", "bob": 0.02 * math.sin(t * 5),
             "hand_r": (0.75, 1.70, 0.15), "hand_l": (-0.75, 1.70, 0.15)},
            {"pos": (-1.85, 1.5), "yaw": 35, "role": "corte", "robe": (40, 120, 200),
             "expr": "medo", "bend": 0.35, "tilt": 5, "scale": 0.94,
             "hand_r": (0.35, 0.80, 0.25), "hand_l": (-0.35, 0.80, 0.25),
             "foot_r_f": 0.25 * smooth(0, 3, t)},
            {"pos": (1.85, 0.9), "yaw": -35, "role": "corte", "robe": (180, 140, 40),
             "expr": "medo", "bend": 0.3, "tilt": -5, "scale": 0.94,
             "hand_r": (0.80, 1.55, 0.30), "hand_l": (-0.38, 0.85, 0.05)},
        ],
        "chains": [((JAR_POS[0]-2.3, 5.9, 3.0), (JAR_POS[0]-0.62, top - 0.15, 3.0)),
                   ((JAR_POS[0]+2.3, 5.9, 3.0), (JAR_POS[0]+0.62, top - 0.15, 3.0))],
        "boxes": [{"center": (JAR_POS[0], 5.85, 3.0), "size": (4.6, 0.16, 0.22), "color": (74, 60, 66)}],
        "jar": {"base": JAR_POS, "height": 2.2, "radius": 0.78, "dragons": 8},
        "ball": {"pos": (JAR_POS[0], ball_y, 2.62), "r": ball_r, "glow": glow},
        "caption_idx": int(tg // 3),
    }
