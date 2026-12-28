#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""contact_sheet.py — grade 3x4 (3 cenas x 4 quadros-chave) extraida do ARQUIVO FINAL."""
import os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
FF = os.path.join(ROOT, "bin", "ffmpeg"); OUT = os.path.join(ROOT, "entrega")
FINAL = os.path.join(OUT, "final_10s.mp4")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

COLS = [("CENA 1 · GANCHO (0-3 s)", [0, 24, 48, 72]),
        ("CENA 2 · TENSÃO (3-7 s)", [84, 120, 144, 160]),
        ("CENA 3 · VIRADA/LOOP (7-10 s)", [168, 192, 216, 239])]

def grab(idx, path):
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", FINAL,
                    "-vf", f"select=eq(n\\,{idx})", "-fps_mode", "passthrough",
                    "-frames:v", "1", path], check=True)

def main():
    TW, TH = 360, 640
    pad, hdr, lbl = 16, 64, 34
    W = pad + 3 * (TW + pad)
    H = hdr + pad + 4 * (TH + lbl + pad)
    sheet = Image.new("RGB", (W, H), (10, 10, 14))
    d = ImageDraw.Draw(sheet)
    f_h = ImageFont.truetype(FONT, 30); f_l = ImageFont.truetype(FONT, 20)
    d.text((pad, 16), "CONTACT SHEET — final_10s.mp4 (1080x1920 · 24 fps · 240 quadros)", font=f_h,
           fill=(240, 240, 245))
    for c, (title, idxs) in enumerate(COLS):
        x = pad + c * (TW + pad)
        d.text((x + 4, hdr + 18), title, font=f_l, fill=(255, 200, 90))
        for r, idx in enumerate(idxs):
            tmp = os.path.join(OUT, "_cs_frame.png")
            grab(idx, tmp)
            im = Image.open(tmp).convert("RGB").resize((TW, TH), Image.LANCZOS)
            y = hdr + pad + r * (TH + lbl + pad)
            sheet.paste(im, (x, y))
            d.rectangle([x, y, x + TW - 1, y + TH - 1], outline=(60, 60, 70))
            d.text((x + 4, y + TH + 6), f"q{idx:03d} · {idx/24:.2f}s", font=f_l, fill=(200, 205, 215))
    p = os.path.join(ROOT, "contact_sheet.jpg")
    sheet.save(p, quality=92)
    print("contato:", p, sheet.size)

if __name__ == "__main__":
    main()
