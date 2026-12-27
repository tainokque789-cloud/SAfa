"""Legendas v2 — sans bold branca com contorno fino preto + sombra suave.
Sem caixa opaca gigante, 4-6 palavras, altura <= 10% do quadro, fora do rosto.
"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
MAX_TEXT_W = 0.90          # fração da largura
MAX_FONT = 74
MIN_FONT = 46


def _font(size):
    for p in FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def build_captions(spec):
    """spec: [(t0, t1, texto, y_centro), ...] -> lista pronta para desenhar."""
    out = []
    for (t0, t1, text, y) in spec:
        size = MAX_FONT
        while size > MIN_FONT:
            f = _font(size)
            w = f.getbbox(text)[2] - f.getbbox(text)[0]
            if w <= MAX_TEXT_W * 1080:
                break
            size -= 2
        out.append(dict(t0=t0, t1=t1, text=text, y=y, size=size))
    return out


def _alpha(t, t0, t1, fade_in=0.22, fade_out=0.20):
    if t < t0 or t > t1:
        return 0.0
    a = 1.0
    if t - t0 < fade_in:
        a = (t - t0) / fade_in
    if t1 - t < fade_out:
        a = min(a, (t1 - t) / fade_out)
    return max(0.0, min(1.0, a))


def apply_captions(img, t, captions):
    """Desenha as legendas ativas no quadro (RGB PIL)."""
    draw = None
    for cap in captions:
        a = _alpha(t, cap["t0"], cap["t1"])
        if a <= 0.01:
            continue
        text = cap["text"]
        size = cap["size"]
        font = _font(size)
        bbox = font.getbbox(text)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        x = (img.width - w) / 2.0 - bbox[0]
        y = cap["y"] - h / 2.0 - bbox[1]

        # sombra suave (texto preto borrado)
        shadow = Image.new("L", img.size, 0)
        sd = ImageDraw.Draw(shadow)
        sd.text((x + 3, y + 5), text, font=font, fill=int(150 * a))
        shadow = shadow.filter(ImageFilter.GaussianBlur(6))
        img.paste(Image.new("RGB", img.size, (0, 0, 0)), (0, 0), shadow)

        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        # contorno fino preto + preenchimento branco
        ld.text((x, y), text, font=font, fill=(255, 255, 255, int(255 * a)),
                stroke_width=max(2, size // 26), stroke_fill=(0, 0, 0, int(235 * a)))
        img.paste(layer, (0, 0), layer)
    return img
