"""Composição, bloom, grade filmico, grão e legendas fora da área da UI do TikTok."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .core import box_blur, downsample, upscale

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# área segura TikTok: UI embaixo (~340 px) e coluna de botões à direita (~200 px)
CAPTION_CENTER = (500, 1562)   # 82% da altura: dentro da faixa 78%-86% (1497-1651 px)   # px em 1080x1920 (acima da UI do TikTok)
CAPTION_MAXW = 860


def aces(x):
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1)


def bloom_add(hdr, strength=0.32, threshold=1.05, radius=9):
    emis = np.clip(hdr - threshold, 0, None)
    small = downsample(emis, 4)
    b = box_blur(small, radius, passes=2)
    b2 = box_blur(downsample(emis, 8), radius, passes=2)
    g = upscale(b, hdr.shape[1], hdr.shape[0]) * 0.6 + upscale(b2, hdr.shape[1], hdr.shape[0]) * 0.7
    return hdr + g * strength


def grade(hdr, exposure=1.0, contrast=1.06, tint=None, vignette=0.42, grain=0.012,
          seed=0, chroma=0.7, lift=0.012):
    x = np.clip(hdr * exposure, 0, 60)
    x = aces(x)
    # equilíbrio de cor: sombras frias, altas luzes quentes
    lum = (0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2])[..., None]
    shadow = np.clip(1.0 - lum * 2.2, 0, 1)
    high = np.clip(lum * 1.6 - 0.35, 0, 1)
    x = x + shadow * np.array([0.008, 0.016, 0.034]) - high * np.array([0.006, 0.014, 0.030]) * 0.4
    if tint is not None:
        x = x * np.asarray(tint)
    x = (x - 0.5) * contrast + 0.5 + lift
    # vinheta
    H, W = x.shape[:2]
    yy = (np.arange(H, dtype=np.float32) / H - 0.5)[:, None]
    xx = (np.arange(W, dtype=np.float32) / W - 0.5)[None, :]
    r = np.sqrt((xx * 1.05) ** 2 + (yy * 1.0) ** 2) / 0.62
    v = 1.0 - vignette * np.clip(r, 0, 1.6) ** 2
    x = x * v[..., None]
    # aberração cromática leve nas bordas
    if chroma > 0:
        k = int(2 if W > 900 else 1)
        x[..., 0] = np.roll(x[..., 0], k, axis=1) * 0.5 + x[..., 0] * 0.5
        x[..., 2] = np.roll(x[..., 2], -k, axis=1) * 0.5 + x[..., 2] * 0.5
    x = np.clip(x, 0, 1) ** (1 / 2.2)
    if grain > 0:
        rng = np.random.default_rng(seed)
        g = rng.normal(0, grain, (x.shape[0] // 2, x.shape[1] // 2, 1)).astype(np.float32)
        g = upscale(g, x.shape[1], x.shape[0])
        x = np.clip(x + g * (0.6 + 0.4 * (1 - np.clip(x.mean(axis=2, keepdims=True), 0, 1))), 0, 1)
    return (x * 255.0 + 0.5).astype(np.uint8)


def draw_caption(img, text, alpha=1.0, size=44, y=None, maxw=None, ref_h=1920):
    """Legenda embaixo do centro, na faixa segura. Fade real por alfa composto."""
    if not text or alpha <= 0.004:
        return img
    k = img.shape[0] / float(ref_h)
    size = max(10, int(round(size * k)))
    maxw = int((CAPTION_MAXW if maxw is None else maxw) * k)
    cy = int(round((CAPTION_CENTER[1] if y is None else y) * k))
    cx = int(round(CAPTION_CENTER[0] * (img.shape[1] / 1080.0)))
    base = Image.fromarray(img).convert('RGBA')
    layer = Image.new('RGBA', base.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    f = ImageFont.truetype(FONT_BOLD, size)
    words = text.split()
    lines, cur = [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        bb = dr.textbbox((0, 0), t, font=f)
        if bb[2] - bb[0] > maxw and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    lh = int(size * 1.22)
    yy = cy - (len(lines) - 1) * lh // 2
    for i, line in enumerate(lines):
        bb = dr.textbbox((0, 0), line, font=f)
        w = bb[2] - bb[0]
        x = cx - w // 2
        dr.text((x + 2, yy + i * lh + 3), line, font=f, fill=(0, 0, 0, 175),
                stroke_width=3, stroke_fill=(0, 0, 0, 130))
        dr.text((x, yy + i * lh), line, font=f, fill=(247, 243, 236, 255),
                stroke_width=2, stroke_fill=(8, 8, 10, 215))
    if alpha < 1.0:
        a = layer.split()[3].point(lambda v: int(v * alpha))
        layer.putalpha(a)
    return np.array(Image.alpha_composite(base, layer).convert('RGB'))


def add_flash(img, amount):
    if amount <= 0:
        return img
    x = img.astype(np.float32) / 255.0
    x = x + (1 - x) * amount * 0.85
    return (np.clip(x, 0, 1) * 255).astype(np.uint8)
