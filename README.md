# SAfa
## Skill: `tiktok-3d-sem-desistir`

Geração de vídeos 3D verticais para TikTok (1080×1920, 30 fps) por código, com cenário em 3 planos, iluminação de 3 pontos, neblina `FogExp2`, ACES e animação pura de `t` — executando até o `.mp4` final sem desistir. A skill completa está em [`skills/tiktok-3d-sem-desistir/SKILL.md`](skills/tiktok-3d-sem-desistir/SKILL.md).

## Vídeo teste (15s)

[`output/final.mp4`](output/final.mp4) — robô NIPO numa ilha flutuante ao pôr do sol: entra girando (frame 0), dança no ritmo, aponta para o cristal (explosão de brilho), salta para a mesa do portal e volta para a pose final com confete. Trilha sintetizada por código (126 BPM). Folha de contato em [`output/contact_sheet.jpg`](output/contact_sheet.jpg).

## Pipeline (headless, sem Blender/GPU)

Renderer 3D em software (NumPy) com shadow map PCF, texturas PBR procedurais e áudio sintetizado — fallback oficial da skill para ambientes sem GPU:

```bash
python3 -m venv /tmp/venv
/tmp/venv/bin/pip install numpy Pillow imageio imageio-ffmpeg
/tmp/venv/bin/python pipeline/render.py --scale 0.25 --frames 0,90,270,449 --out-dir /tmp/preview  # prévia
/tmp/venv/bin/python pipeline/render.py --start 0 --end 450 --workers 2 --out-dir /tmp/frames      # full
/tmp/venv/bin/python pipeline/encode.py /tmp/frames                                                # mp4 final
```
