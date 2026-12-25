"""Global constants for the TikTok 3D pipeline (step 1 of the skill)."""

WIDTH = 1080
HEIGHT = 1920
FPS = 30
DURATION = 15.0
FRAMES = int(FPS * DURATION)  # 450
BPM = 126.0

FOV_DEG = 42.0          # vertical FOV (skill range: 38-50)
NEAR = 0.25
FAR = 140.0

# Palette (sRGB)
PALETTE = {
    "sky_top": (96, 84, 168),
    "sky_mid": (255, 156, 118),
    "sky_bot": (255, 205, 150),
    "fog": (255, 190, 140),
    "sun": (255, 190, 120),
    "robot_teal": (46, 196, 182),
    "robot_dark": (31, 122, 131),
    "cream": (255, 243, 224),
    "visor": (38, 48, 59),
    "orange": (255, 140, 66),
    "eye_glow": (110, 240, 255),
    "cheek": (255, 150, 150),
    "crystal_cyan": (77, 227, 255),
    "crystal_magenta": (255, 92, 225),
    "gold": (255, 205, 80),
    "leaf": (92, 184, 92),
    "leaf_dark": (58, 140, 74),
    "trunk": (139, 90, 43),
}
