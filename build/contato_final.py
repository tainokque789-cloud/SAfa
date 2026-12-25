"""contato_final.py — folha de contato do crítico: início/meio/fim de cada plano
a partir dos quadros renderizados (frames/Sxx), 12 colunas x 3 linhas (1080x1920 -> células 180x320).
Saída: out/contato_critico.png (2160 x 960) + out/contato_critico_legenda.txt
"""
import glob, os
from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/user/SAfa"
SHOTS = [("S01", 57), ("S02", 45), ("S03", 66), ("S04", 69), ("S05", 60), ("S06", 51),
         ("S07", 36), ("S08", 42), ("S09", 84), ("S10", 48), ("S11", 90), ("S12", 36)]
CW, CH = 180, 320

def pick(sid, idx):
    cands = sorted(glob.glob(f"{ROOT}/frames/{sid}/f*.png"))
    if not cands:
        return None
    by = {int(os.path.basename(p)[1:5]): p for p in cands}
    k = min(by, key=lambda x: abs(x - idx))
    return by[k]

sheet = Image.new("RGB", (CW * 12, CH * 3 + 30), (18, 18, 18))
d = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
except Exception:
    font = ImageFont.load_default()
lines = []
for si, (sid, n) in enumerate(SHOTS):
    bx, by = (si % 4) * 3 * CW, (si // 4) * CH
    for j, idx in enumerate([0, n // 2, n - 1]):
        p = pick(sid, idx)
        if p:
            im = Image.open(p).convert("RGB").resize((CW, CH))
            sheet.paste(im, (bx + j * CW, by))
    lines.append(f"{sid}  quadros 0-{n-1} (inicio/meio/fim)")
    d.text((bx + 8, by + 8), f"{sid}", fill=(255, 220, 80), font=font)
sheet.save(f"{ROOT}/out/contato_critico.png")
with open(f"{ROOT}/out/contato_critico_legenda.txt", "w") as f:
    f.write("\n".join(lines))
print("ok -> out/contato_critico.png", sheet.size)
