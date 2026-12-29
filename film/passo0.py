"""Passo 0 (medição obrigatória): 6 quadros de amostra em 540x960 com tempo por quadro.

Quadros medidos: 1, 75, 150, 300, 450, 600. Mede o custo de render na CPU, decide se
as configurações econômicas devem entrar (regra: se 600 * s_por_quadro > 300 s, então
1 bounce de luz, sem sombras volumétricas secundárias e textura/irradiância pré-cozida)
e grava o resultado em check/passo0.json + check/passo0_sheet.png.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from PIL import Image

from film.frame import FrameRenderer

W, H = 540, 960
FRAMES = [1, 75, 150, 300, 450, 600]


def main():
    fr = FrameRenderer(W=W, H=H, env_scale=3)
    times, imgs = [], []
    for n in FRAMES:
        fr.reset_temporal()
        t = time.time()
        img, _st, _env = fr.render(n - 1)
        dt = time.time() - t
        times.append(dt)
        a = (np.clip(img, 0, 1) * 255).astype(np.uint8) if img.max() <= 1.5 else img.astype(np.uint8)
        imgs.append(a)
        print(f"  quadro {n:3d} @ {W}x{H}: {dt:.2f} s")

    media = sum(times) / len(times)
    total = 600 * media
    print(f"\nmédia {media:.2f} s/quadro  ->  600 quadros = {total:.0f} s "
          f"({total/60:.1f} min) em 1 processo")

    # regra do Passo 0
    reduzir = total > 300.0
    print(f"regra (600*s > 300 s)? {'SIM -> aplicar modo econômico' if reduzir else 'não'}")

    os.makedirs("check", exist_ok=True)
    sheet = np.concatenate(imgs, axis=1)
    Image.fromarray(sheet).save("check/passo0_sheet.png")
    with open("check/passo0.json", "w") as f:
        json.dump({"resolucao": f"{W}x{H}", "quadros": FRAMES,
                   "segundos": [round(t, 3) for t in times],
                   "media_s_por_quadro": round(media, 3),
                   "estimativa_600": round(total, 1),
                   "reduzir_custo": reduzir}, f, indent=2)
    print("salvo em check/passo0.json e check/passo0_sheet.png")


if __name__ == "__main__":
    main()
