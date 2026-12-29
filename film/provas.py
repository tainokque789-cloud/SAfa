"""Extrai as provas visuais do MP4 final: 1 imagem-chave por cena, folhas de
contato de ações e dos cortes, e comparação do quadro 600 com o quadro 1."""
import io, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FF = ".venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2"
SRC = "out/final_1080x1920_30fps.mp4"


def frame(idx, w=None, h=None):
    vf = f"select=eq(n\\,{idx})"
    if w:
        vf += f",scale={w}:{h}"
    o = subprocess.run([FF, '-v', 'quiet', '-i', SRC, '-vf', vf, '-frames:v', '1',
                        '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True).stdout
    return np.array(Image.open(io.BytesIO(o)))


def label(img, txt):
    im = Image.fromarray(img)
    dr = ImageDraw.Draw(im)
    f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 22)
    dr.rectangle([0, 0, 300, 30], fill=(0, 0, 0))
    dr.text((6, 5), txt, font=f, fill=(255, 235, 190))
    return np.array(im)


def sheet(idxs, path, w=270, h=480, labels=None):
    ims = [label(frame(i - 1, w, h), (labels[k] if labels else f"q{i}")) for k, i in enumerate(idxs)]
    Image.fromarray(np.concatenate(ims, axis=1)).save(path)
    return path


if __name__ == '__main__':
    # 1 imagem-chave por cena (resolução cheia)
    keys = [(100, 'cena1'), (190, 'cena2a'), (270, 'cena2b'), (380, 'cena3'), (520, 'cena4')]
    for i, n in keys:
        Image.fromarray(frame(i - 1)).save(f'provas/chave_{n}_q{i}.png')
    # folha com as 5 chaves
    ims = [np.array(Image.fromarray(frame(i - 1)).resize((324, 576))) for i, _ in keys]
    Image.fromarray(np.concatenate(ims, axis=1)).save('provas/folha_chaves.png')
    # cortes secos
    sheet([148, 149, 150, 151, 152], 'provas/corte_q150.png')
    sheet([298, 299, 300, 301, 302], 'provas/corte_q300.png')
    sheet([448, 449, 450, 451, 452], 'provas/corte_q450.png')
    # emenda do loop
    sheet([595, 597, 599, 600, 2, 4], 'provas/emenda_loop.png',
          labels=['q595', 'q597', 'q599', 'q600', 'q2', 'q4'])
    # ação: passada e plantio do pé (cena 1)
    sheet(list(range(24, 32)), 'provas/passada_cena1.png')
    # ação: mão na esfera e na borda do anel
    sheet([250, 258, 266, 274], 'provas/esfera_trinca.png')
    sheet([400, 415, 430, 445], 'provas/mao_no_anel.png')
    print('provas geradas')
