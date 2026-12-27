# SAfa — estúdio 3D stickman urbano TikTok (CPU-only) · v2

Pipeline 3D real **sem GPU e sem OpenGL** (este host não tem Blender/libGL instaláveis):
rasterizador próprio em C + gerador procedural de cena, personagens, animação, legendas e SFX.
Entrega: `output/video_final.mp4` — 1080×1920, 30 fps, 300 frames, 10,000 s, 4,0 MB.

```
specs/spec.md        parâmetros numéricos exatos + os 4 planos
src/raster.c         rasterizador 3D por software (z-buffer, shadow map 1536², PBR-ish fosco,
                     bloom, ACES, 2 amostras rotacionadas por pixel)
src/mathutil.py      matrizes / easing
src/mesh.py          primitivas (esfera, cápsula, caixa chanfrada, toro, tubo, plano)
src/rig.py           stickman 1,70 m (6,8 cabeças) com roupa, cabelo, rosto, mãos, tênis, celular
src/world.py         rua golden hour: >=18 elementos urbanos + domo de céu em gradiente
src/shots.py         4 planos / 3 cortes: câmera e trilhas de keyframe independentes
src/overlay.py       legendas brancas com contorno fino + sombra (sem caixa, safe zone 1080x1920)
src/audio.py         SFX procedurais (passos, ambiência, whoosh, notificação, tap, sino) + reverb
src/build_frames.py  driver (paralelo por frame)   src/mux.py  encode + loudnorm 2-pass
verify.sh            gates de máquina (ffprobe, scene detect, black/freeze, volume, contato)
REPORT.md            relatório técnico com saídas brutas e desvios declarados
site/                vitrine com player (python3 site/serve.py -> 0.0.0.0:8000)
```

Reproduzir tudo: `bash scripts/build_all.sh`

Estado: `state/progress.json` · regras aprendidas: `state/learned_rules.md` ·
aquisição de motores: `state/install_log.txt` (bloco `[V2]`).
