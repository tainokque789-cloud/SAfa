"""PROVA (antes da produção): 8 quadros-chave em 1080x1920 com o personagem pronto.

Gera check/prova_8.png (folha de contatos), mede s/quadro e projeta 600 quadros.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image
from film.frame import FrameRenderer, USE_PRONTO
from film import pronto as PR

FRAMES = [1, 90, 165, 245, 360, 450, 480, 540]
LABELS = ["q1 corrida (costas)", "q90 olhando de lado", "q165 close", "q245 mão na esfera",
          "q360 corpo no anel", "q450 mão na borda", "q480 de frente", "q540 giro"]


def main():
    assert USE_PRONTO, "PROVA REPROVADA: personagem procedural (ver SKILL §1)"
    ch = PR.load()
    print(f"asset: Soldier.glb | {ch['nverts']} vértices | {len(ch['tris'])} triângulos | "
          f"{ch['nframes']} quadros de ciclo")
    fr = FrameRenderer(W=1080, H=1920, env_scale=3)
    ims, times = [], []
    os.makedirs("check", exist_ok=True)
    for n, lab in zip(FRAMES, LABELS):
        fr.reset_temporal()
        t = time.time()
        img, st, _ = fr.render(n - 1)
        times.append(time.time() - t)
        a = img if img.dtype == np.uint8 else (np.clip(img, 0, 1) * 255).astype(np.uint8)
        ims.append(a)
        Image.fromarray(a).save(f"check/prova_q{n:03d}.png")
        print(f"  {lab:22s} q{n:3d}: {times[-1]:.2f} s")
    sheet = np.concatenate([np.concatenate(ims[:4], 1), np.concatenate(ims[4:], 1)], 0)
    Image.fromarray(sheet).save("check/prova_8.png")
    m = sum(times) / len(times)
    print(f"\nmédia {m:.2f} s/quadro (1080x1920) -> 600 quadros = {600*m/60:.1f} min "
          f"(1 processo) / {600*m/60/2:.1f} min (2 processos)")


if __name__ == "__main__":
    main()
