"""Dynamic captions: bold sans-serif, heavy black stroke + translucent plate,
inside the TikTok safe zone (y 250..1450, x margin >= 100), with a pop animation."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
FONT_PATH = next((p for p in FONT_PATHS if os.path.exists(p)), None)
SS = 2                      # sprite supersample
FONT_SIZE = 66 * SS
STROKE = 9 * SS
LINE_GAP = 8 * SS
PAD_X = 34 * SS
PAD_Y = 22 * SS


def _font(size):
    if FONT_PATH:
        return ImageFont.truetype(FONT_PATH, size)
    return ImageFont.load_default()


def make_sprite(lines, accent):
    """Pre-render a caption block (2 lines) into an RGBA sprite."""
    font = _font(FONT_SIZE)
    tmp = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    widths, heights = [], []
    for ln in lines:
        box = tmp.textbbox((0, 0), ln, font=font, stroke_width=STROKE)
        widths.append(box[2] - box[0])
        heights.append(box[3] - box[1])
    w = max(widths) + PAD_X * 2
    h = sum(heights) + LINE_GAP * (len(lines) - 1) + PAD_Y * 2
    w = int(w)
    h = int(h)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # translucent high-contrast plate with accent border
    r = 18 * SS
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=(6, 10, 22, 132),
                        outline=(0, 0, 0, 190), width=3 * SS)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, outline=accent + (150,),
                        width=2 * SS)
    # accent underline
    d.rounded_rectangle([PAD_X, h - PAD_Y // 2 - 2 * SS, w - PAD_X, h - PAD_Y // 2 + 2 * SS],
                        radius=2 * SS, fill=accent + (230,))
    y = PAD_Y
    for ln, lh in zip(lines, heights):
        box = d.textbbox((0, 0), ln, font=font, stroke_width=STROKE)
        x = (w - (box[2] - box[0])) / 2 - box[0]
        d.text((x, y - box[1]), ln, font=font, fill=(255, 255, 255, 255),
               stroke_width=STROKE, stroke_fill=(0, 0, 0, 255))
        y += lh + LINE_GAP
    return img


class Caption:
    def __init__(self, lines, accent, y_center):
        self.sprite = make_sprite(lines, tuple(int(255 * c) for c in accent))
        self.y_center = y_center
        self.w, self.h = self.sprite.size

    def draw(self, frame, t_local, x_center=540):
        """frame: PIL RGB image at final resolution; t_local: seconds into the block."""
        # pop-in: overshoot scale then settle, plus a small vertical slide
        u = min(max((t_local + 1.0 / 30.0) / 0.24, 0.0), 1.0)
        back = 1 + 1.9 * (u - 1) ** 3 + 0.9 * (u - 1) ** 2
        scale = 0.86 + 0.14 * back
        slide = (1.0 - min(t_local / 0.20, 1.0)) * 20
        w = max(2, int(self.w * scale / SS))
        h = max(2, int(self.h * scale / SS))
        spr = self.sprite.resize((w, h), Image.LANCZOS)
        x = int(x_center - w / 2)
        y = int(self.y_center - h / 2 + slide)
        frame.paste(spr, (x, y), spr)


def build_captions(spec):
    """spec: list of (t0, t1, lines, accent_rgb, y_center)"""
    out = []
    for (t0, t1, lines, accent, y) in spec:
        out.append((t0, t1, Caption(lines, accent, y)))
    return out


def apply_captions(frame, t, captions):
    for (t0, t1, cap) in captions:
        if t0 <= t < t1:
            cap.draw(frame, t - t0)
