"""Cena 3 (12-18s): RE-GANCHO aos 12s. Choque -> nada acontece -> riso da corte."""
import math
from stickman3d import lerp, smooth, clamp

def get_state(t, tg):
    laugh = smooth(3.0, 3.8, t)  # local: global 15.0-15.8s
    shake = 0.07 * math.exp(-t * 2.2) * math.sin(t * 42) if t < 1.2 else 0.0
    cam_pos = [lerp(0.3, -0.5, t/6) + shake, 1.55 - 0.1 * (t/6), lerp(-4.8, -5.4, t/6)]
    bob = laugh * 0.055 * abs(math.sin(t * 6.0))
    return {
        "camera_pos": cam_pos, "camera_look": [0, 1.3, 0.4], "fov": 38, "variant": "close",
        "foreground": False,
        "characters": [
            {"pos": (0, 0), "yaw": 8, "role": "imperador", "robe": (126, 58, 242), "scale": 1.04,
             "expr": "riso" if laugh > 0.4 else "surpreso",
             "bend": 0.55 * laugh, "bob": bob, "tilt": 7 * math.sin(t * 3.0) * laugh,
             "hand_r": (0.62, 1.85, 0.15) if laugh < 0.4 else (0.30, 1.00, 0.34),
             "hand_l": (-0.62, 1.85, 0.15) if laugh < 0.4 else (-0.30, 1.00, 0.34)},
            {"pos": (-1.30, 1.35), "yaw": 30, "role": "corte", "robe": (200, 80, 80),
             "expr": "riso" if laugh > 0.4 else "medo", "scale": 0.90,
             "bend": 0.45 * laugh, "bob": laugh * 0.05 * abs(math.sin(t * 6.0 + 1.2)),
             "hand_r": (0.78, 1.60, 0.25), "hand_l": (-0.40, 0.90, 0.10)},
            {"pos": (1.30, 1.35), "yaw": -30, "role": "corte", "robe": (60, 160, 120),
             "expr": "riso" if laugh > 0.4 else "medo", "scale": 0.90,
             "bend": 0.5 * laugh, "bob": laugh * 0.05 * abs(math.sin(t * 6.0 + 2.4)),
             "hand_r": (0.40, 0.92, 0.10), "hand_l": (-0.78, 1.60, 0.25)},
        ],
        "jar": {"base": (-1.72, 0.0, 3.7), "height": 2.05, "radius": 0.62, "dragons": 13},
        "ball": {"pos": (-1.72, 1.92, 3.38), "r": 0.15, "glow": 1.1 * math.exp(-(t ** 2) / 0.8)},
        "caption_idx": int(tg // 3),
    }
