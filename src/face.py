"""Atlas de expressoes faciais 1024x1024 (PNG, fundo transparente) + patch de
rosto que aplica o atlas na frente da cabeca por UV (material alpha blend).

Regra v3: nada de olho/sobrancelha/boca como esfera ou capsula saltando da cabeca.
O rosto e um desenho vetorial achatado, colado rente a face frontal.
"""
import os

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
ATLAS = os.path.join(ASSETS, "face_atlas.png")

TW, TH = 341, 512                      # tile (3x2 = 1024x1024 com 1 px de sobra)
EXPRS = ["neutro", "surpresa", "sorriso", "piscando", "falando"]
SS = 3                                 # supersample ao desenhar (antialiasing real)

INK = (38, 28, 24, 255)
IRIS = (74, 52, 34, 255)
WHITE = (250, 247, 242, 255)
LIP = (150, 78, 74, 255)
MOUTH_IN = (72, 34, 34, 255)


def _ellipse(d, cx, cy, rx, ry, fill):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill)


def _arc(d, cx, cy, rx, ry, a0, a1, fill, width):
    d.arc([cx - rx, cy - ry, cx + rx, cy + ry], a0, a1, fill=fill, width=width)


def _eye(d, cx, cy, rx, ry, iris_scale=0.62, lid=1.0, closed=False, look=0.0):
    """Olho limpo: amendoa branca, iris escura, pupila e brilho."""
    if closed:
        _arc(d, cx, cy, rx * 1.05, ry * 1.5, 20, 160, INK, max(3, int(rx * 0.16)))
        return
    _ellipse(d, cx, cy, rx, ry * lid, WHITE)
    # contorno fino
    d.ellipse([cx - rx, cy - ry * lid, cx + rx, cy + ry * lid],
              outline=INK, width=max(3, int(rx * 0.13)))
    ir = rx * iris_scale
    ix = cx + look * rx * 0.25
    _ellipse(d, ix, cy + ry * 0.05, ir, ir * min(1.0, lid), IRIS)
    _ellipse(d, ix, cy + ry * 0.05, ir * 0.52, ir * 0.52, INK)
    _ellipse(d, ix - ir * 0.30, cy - ir * 0.28, ir * 0.24, ir * 0.24, (255, 255, 255, 235))


def _brow(d, cx, cy, w, thick, tilt=0.0, curve=0.0):
    """Sobrancelha: traco grosso e curto, desenhado como polilinha arredondada."""
    pts = []
    for i in range(9):
        u = i / 8.0
        x = cx - w / 2 + w * u
        y = cy - curve * (1.0 - (2 * u - 1) ** 2) + tilt * (u - 0.5)
        pts.append((x, y))
    d.line(pts, fill=INK, width=thick, joint="curve")
    r = thick / 2
    for (x, y) in (pts[0], pts[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=INK)


def _mouth(d, cx, cy, w, h, smile, open_amt):
    if open_amt > 0.06:
        _ellipse(d, cx, cy + h * 0.15, w * 0.5, h * (0.5 + open_amt), MOUTH_IN)
        d.ellipse([cx - w * 0.5, cy + h * 0.15 - h * (0.5 + open_amt),
                   cx + w * 0.5, cy + h * 0.15 + h * (0.5 + open_amt)],
                  outline=INK, width=max(3, int(w * 0.045)))
        if open_amt > 0.35:                       # dica de lingua, sem exagero
            _ellipse(d, cx, cy + h * (0.35 + open_amt * 0.45), w * 0.22, h * 0.16, LIP)
    else:
        # linha de sorriso (arco) — sem dentes
        pts = []
        for i in range(11):
            u = i / 10.0
            x = cx - w / 2 + w * u
            y = cy + smile * h * (1.0 - (2 * u - 1) ** 2) * 1.4
            pts.append((x, y))
        d.line(pts, fill=INK, width=max(3, int(w * 0.075)), joint="curve")
        r = max(3, int(w * 0.0375))
        for (x, y) in (pts[0], pts[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=INK)


def _tile(expr, scale=SS):
    w, h = TW * scale, TH * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w * 0.5
    # proporcoes do rosto dentro do tile (o patch cobre testa->queixo)
    eye_y = h * 0.42
    eye_dx = w * 0.215
    eye_rx = w * 0.132
    eye_ry = h * 0.070
    brow_y = eye_y - h * 0.105
    mouth_y = h * 0.70
    if expr == "neutro":
        _eye(d, cx - eye_dx, eye_y, eye_rx, eye_ry)
        _eye(d, cx + eye_dx, eye_y, eye_rx, eye_ry)
        _brow(d, cx - eye_dx, brow_y, w * 0.30, int(h * 0.026), 0.0, h * 0.012)
        _brow(d, cx + eye_dx, brow_y, w * 0.30, int(h * 0.026), 0.0, h * 0.012)
        _mouth(d, cx, mouth_y, w * 0.30, h * 0.035, 0.10, 0.0)
    elif expr == "surpresa":
        _eye(d, cx - eye_dx, eye_y, eye_rx * 1.10, eye_ry * 1.22, iris_scale=0.55)
        _eye(d, cx + eye_dx, eye_y, eye_rx * 1.10, eye_ry * 1.22, iris_scale=0.55)
        _brow(d, cx - eye_dx, brow_y - h * 0.045, w * 0.31, int(h * 0.028), -0.02, h * 0.026)
        _brow(d, cx + eye_dx, brow_y - h * 0.045, w * 0.31, int(h * 0.028), 0.02, h * 0.026)
        _mouth(d, cx, mouth_y + h * 0.01, w * 0.17, h * 0.030, 0.0, 0.55)
    elif expr == "sorriso":
        _eye(d, cx - eye_dx, eye_y + h * 0.006, eye_rx, eye_ry * 0.86, iris_scale=0.66)
        _eye(d, cx + eye_dx, eye_y + h * 0.006, eye_rx, eye_ry * 0.86, iris_scale=0.66)
        _brow(d, cx - eye_dx, brow_y - h * 0.012, w * 0.30, int(h * 0.025), 0.012, h * 0.018)
        _brow(d, cx + eye_dx, brow_y - h * 0.012, w * 0.30, int(h * 0.025), -0.012, h * 0.018)
        _mouth(d, cx, mouth_y - h * 0.012, w * 0.34, h * 0.040, 0.85, 0.0)
    elif expr == "piscando":
        _eye(d, cx - eye_dx, eye_y, eye_rx, eye_ry, closed=True)
        _eye(d, cx + eye_dx, eye_y, eye_rx, eye_ry, closed=True)
        _brow(d, cx - eye_dx, brow_y, w * 0.30, int(h * 0.025), 0.0, h * 0.012)
        _brow(d, cx + eye_dx, brow_y, w * 0.30, int(h * 0.025), 0.0, h * 0.012)
        _mouth(d, cx, mouth_y, w * 0.28, h * 0.032, 0.25, 0.0)
    else:                                          # falando
        _eye(d, cx - eye_dx, eye_y, eye_rx, eye_ry * 0.95, iris_scale=0.62, look=0.3)
        _eye(d, cx + eye_dx, eye_y, eye_rx, eye_ry * 0.95, iris_scale=0.62, look=0.3)
        _brow(d, cx - eye_dx, brow_y - h * 0.008, w * 0.30, int(h * 0.026), 0.01, h * 0.020)
        _brow(d, cx + eye_dx, brow_y - h * 0.004, w * 0.30, int(h * 0.026), -0.01, h * 0.016)
        _mouth(d, cx, mouth_y, w * 0.26, h * 0.034, 0.0, 0.30)
    return img.resize((TW, TH), Image.LANCZOS)


def build_atlas(path=ATLAS):
    atlas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    for i, name in enumerate(EXPRS):
        col, row = i % 3, i // 3
        atlas.paste(_tile(name), (col * TW, row * TH))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    atlas.save(path)
    return path


def tile_uv(name):
    """UV (u0,v0,u1,v1) do tile da expressao no atlas (v cresce para baixo)."""
    i = EXPRS.index(name)
    col, row = i % 3, i // 3
    return (col * TW / 1024.0, row * TH / 1024.0,
            (col + 1) * TW / 1024.0, (row + 1) * TH / 1024.0)


def dump_raw(path, atlas_path=ATLAS):
    """Converte o atlas para o formato RGBA cru lido pelo rasterizador."""
    img = Image.open(atlas_path).convert("RGBA")
    w, h = img.size
    arr = np.asarray(img, dtype=np.uint8)
    with open(path, "wb") as f:
        f.write(np.array([w, h, 4], dtype=np.int32).tobytes())
        f.write(arr.tobytes())
    return path


if __name__ == "__main__":
    p = build_atlas()
    print("atlas", p, "tiles", EXPRS)
