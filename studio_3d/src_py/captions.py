# -*- coding: utf-8 -*-
"""Cartões de legenda 1080x1920 (PNG transparente) com Pillow.
Zona segura do TikTok: texto centralizado em X, bloco vertical centrado a
~69% da altura (18%-78%), margens laterais >= 100 px, contorno preto grosso
+ sombra suave para legibilidade sobre qualquer fundo."""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "..", "work")
FONTS = os.path.join(HERE, "..", "assets", "fonts")
FONT_DISPLAY = os.path.join(FONTS, "LilitaOne-Regular.ttf")
FONT_BODY = os.path.join(FONTS, "Montserrat-Bold.ttf")
W, H = 1080, 1920
CENTER_Y = int(H * 0.69)
MAXW = W - 200

with open(os.path.join(WORK, "captions.json"), encoding="utf-8") as f:
    CAPS = json.load(f)

outdir = os.path.join(WORK, "captions")
os.makedirs(outdir, exist_ok=True)

def wrap(draw, text, font):
    words = text.split()
    lines, cur = [], ""
    for w_ in words:
        trial = (cur + " " + w_).strip()
        if draw.textlength(trial, font=font) <= MAXW:
            cur = trial
        else:
            if cur: lines.append(cur)
            cur = w_
    if cur: lines.append(cur)
    return lines

def fit_font(draw, text):
    for size in range(76, 39, -2):
        font = ImageFont.truetype(FONT_DISPLAY, size)
        lines = wrap(draw, text, font)
        if len(lines) <= 2 and all(draw.textlength(x, font=font) <= MAXW for x in lines):
            return font, lines
    font = ImageFont.truetype(FONT_BODY, 44)
    return font, wrap(draw, text, font)

results = []
for c in CAPS:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font, lines = fit_font(draw, c["text"])
    ascent, descent = font.getmetrics()
    lh = int((ascent + descent) * 1.12)
    block_h = lh * len(lines)
    y = CENTER_Y - block_h // 2
    # sombra suave (camada separada com blur)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for ln in lines:
        wln = draw.textlength(ln, font=font)
        x = (W - wln) / 2
        sd.text((x + 3, y + 5), ln, font=font, fill=(0, 0, 0, 150))
        y += lh
    shadow = shadow.filter(ImageFilter.GaussianBlur(3))
    img.alpha_composite(shadow)
    draw = ImageDraw.Draw(img)
    y = CENTER_Y - block_h // 2
    bbox = [W, H, 0, 0]
    for ln in lines:
        wln = draw.textlength(ln, font=font)
        x = (W - wln) / 2
        draw.text((x, y), ln, font=font, fill=(255, 255, 255, 255),
                  stroke_width=7, stroke_fill=(10, 10, 14, 255))
        bbox[0] = min(bbox[0], x); bbox[1] = min(bbox[1], y)
        bbox[2] = max(bbox[2], x + wln); bbox[3] = max(bbox[3], y + lh)
        y += lh
    # checagem da zona segura
    top_pct, bot_pct = bbox[1] / H, bbox[3] / H
    ok = (0.18 <= top_pct) and (bot_pct <= 0.78) and bbox[0] >= 80 and bbox[2] <= W - 80
    path = os.path.join(outdir, f"cap_{c['index']:02d}.png")
    img.save(path)
    results.append(dict(index=c["index"], path=path, bbox=[round(v) for v in bbox],
                        top_pct=round(top_pct, 3), bot_pct=round(bot_pct, 3), safe=bool(ok)))
    print(f"[cap] {c['index']:02d} bbox={bbox} faixaY={top_pct:.0%}-{bot_pct:.0%} segura={ok} :: {c['text'][:46]}")

with open(os.path.join(WORK, "captions_rendered.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print(f"[cap] {len(results)} cartoes -> {outdir}")
