"""Pós-processamento: bloom, tonemap ACES, grade da paleta, grão, FXAA e legendas."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

F32 = np.float32
SHADOW = np.array([0x05, 0x07, 0x0C], F32) / 255.0
BG = np.array([0x0B, 0x10, 0x1B], F32) / 255.0
KEYC = np.array([0xFF, 0xE4, 0xB5], F32) / 255.0
RIMC = np.array([0x38, 0xBD, 0xF8], F32) / 255.0
ACC = np.array([0x7D, 0xD3, 0xFC], F32) / 255.0


def _blur(a, r=1):
    """Blur separável por média (rápido, em float32)."""
    for _ in range(r):
        p = np.pad(a, ((1, 1), (1, 1)) + ((0, 0),) * (a.ndim - 2), mode="edge")
        a = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + a * 1.0) / 5.0
    return a


def _resize(a, W, H, resample):
    if a.ndim == 3:
        out = np.empty((H, W, 3), F32)
        for c in range(3):
            im = Image.fromarray(np.ascontiguousarray(a[..., c], F32), mode="F")
            out[..., c] = np.asarray(im.resize((W, H), resample), F32)
        return out
    im = Image.fromarray(np.ascontiguousarray(a, F32), mode="F")
    return np.asarray(im.resize((W, H), resample), F32)


def _down(a, f=4):
    H, W = a.shape[:2]
    return _resize(a, max(W // f, 1), max(H // f, 1), Image.BOX)


def _up(a, shape, f=4):
    H, W = shape
    return _resize(a, W, H, Image.BILINEAR)


def bloom(hdr, thr=0.72, strength=0.55, radius=3):
    lum = hdr[..., 0] * 0.2126 + hdr[..., 1] * 0.7152 + hdr[..., 2] * 0.0722
    w = np.clip((lum - thr) / np.maximum(lum, 1e-3), 0, 1)[..., None]
    bright = hdr * w
    small = _down(bright, 4)
    small = _blur(_blur(small, radius), radius + 1)
    big = _up(small, hdr.shape[:2], 4)
    wide = _up(_blur(_down(bright, 8), radius), hdr.shape[:2], 8)
    return bright * 0.0 + (big * 0.65 + wide * 0.45) * strength


def aces(x):
    a = 2.51; b = 0.03; c = 2.43; d = 0.59; e = 0.14
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0)


def grade_to_u8(hdr, glow, exposure=1.05, grain_seed=0, vignette=0.35):
    x = (hdr + glow) * exposure
    x = aces(x)
    x = np.power(np.clip(x, 0, 1), 1.0 / 2.2)
    lum = x[..., 0] * 0.299 + x[..., 1] * 0.587 + x[..., 2] * 0.114
    lo = np.clip(1.0 - lum * 2.2, 0, 1)[..., None]
    hi = np.clip(lum * 1.85 - 0.42, 0, 1)[..., None]
    sub = np.array([0.020, 0.036, 0.082], F32)
    x = x * (1 - lo * 0.10) + sub * (lo ** 1.3)
    x = x * (1 + hi * np.array([0.115, 0.052, -0.055], F32))
    x = x + RIMC * np.clip(x[..., 2] - x[..., 0], 0, 1)[..., None] * 0.05
    # saturação leve
    g = lum[..., None]
    x = g + (x - g) * 1.06
    # curva S de contraste
    x = np.clip((x - 0.5) * 1.16 + 0.5, 0, 1)
    H, W = x.shape[:2]
    yy = (np.arange(H, dtype=F32) - H * 0.5) / (H * 0.5)
    xx = (np.arange(W, dtype=F32) - W * 0.5) / (W * 0.5)
    r = np.sqrt(xx[None, :] ** 2 * 0.62 + yy[:, None] ** 2)
    v = np.clip(1.0 - vignette * np.clip(r - 0.35, 0, 2) ** 1.6, 0, 1)[..., None]
    x = x * v
    rng = np.random.default_rng(1000 + grain_seed)
    n = rng.standard_normal((H, W, 1)).astype(F32) * 0.013
    x = x + n * (0.35 + 0.65 * (1 - lum[..., None]))
    return np.clip(x * 255.0 + 0.5, 0, 255).astype(np.uint8)


def fxaa(img):
    f = img.astype(F32) / 255.0
    lum = f[..., 0] * 0.299 + f[..., 1] * 0.587 + f[..., 2] * 0.114
    p = np.pad(lum, 1, mode="edge")
    l = p[1:-1, :-2]; r = p[1:-1, 2:]; u = p[:-2, 1:-1]; d = p[2:, 1:-1]
    nw = p[:-2, :-2]; ne = p[:-2, 2:]; sw = p[2:, :-2]; se = p[2:, 2:]
    grad = np.abs(l - r) + np.abs(u - d)
    edge = (grad > 0.055) & (np.maximum.reduce([l, r, u, d]) - np.minimum.reduce([l, r, u, d]) > 0.09)
    horiz = np.abs(l - r) > np.abs(u - d)
    avg = (l + r + u + d + nw + ne + sw + se) * 0.125
    w = np.where(edge, np.clip(grad * 6.0, 0, 0.55), 0.0)[..., None]
    out = f * (1 - w) + avg[..., None] * w
    return np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)


FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_FONTS = {}


def font(size):
    if size not in _FONTS:
        _FONTS[size] = ImageFont.truetype(FONT_PATH, size)
    return _FONTS[size]


def draw_caption(pil, lines, y_top=300, size=64, alpha=1.0, tracking=3, accent=True,
                 width=1080):
    if alpha <= 0.01 or not lines:
        return pil
    fnt = font(size)
    layer = Image.new("RGBA", pil.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = y_top
    for i, line in enumerate(lines):
        # largura com tracking
        widths = [d.textlength(ch, font=fnt) for ch in line]
        total = sum(widths) + tracking * (len(line) - 1)
        x = (width - total) / 2
        shadow_off = 3
        for ch, w in zip(line, widths):
            d.text((x + shadow_off, y + shadow_off), ch, font=fnt,
                   fill=(3, 5, 10, int(150 * alpha)))
            d.text((x, y), ch, font=fnt, fill=(246, 248, 252, int(255 * alpha)))
            x += w + tracking
        if i == len(lines) - 1 and accent:
            lw = min(total * 0.55, 260)
            cx = width / 2
            yy = y + size + 26
            d.rectangle([cx - lw / 2, yy, cx + lw / 2, yy + 4],
                        fill=(125, 211, 252, int(220 * alpha)))
        y += size + 18
    out = pil.convert("RGBA")
    out.alpha_composite(layer)
    return out.convert("RGB")
