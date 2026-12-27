# SAfa — estúdio 3D stickman TikTok (CPU-only)

Pipeline 3D real **sem GPU e sem OpenGL** (este host não tem Blender/libGL instaláveis):
rasterizador próprio em C + gerador procedural de cena, animação, legendas e SFX.

```
specs/spec.md      parâmetros numéricos exatos + lista de cenas
src/raster.c       rasterizador 3D por software (z-buffer, shadow map, PBR-ish, bloom, 2x SSAA)
src/mathutil.py    matrizes / easing
src/mesh.py        primitivas (esfera, cápsula, caixa chanfrada, toro, tubo, plano)
src/rig.py         stickman articulado + rosto expressivo + squash & stretch
src/world.py       cenário neon (3 planos, 20 tipos de objeto), drones, orbe, partículas
src/shots.py       5 planos / 4 cortes: câmera e timelines de pose
src/overlay.py     legendas bold com contorno e placa (safe zone 1080x1920)
src/audio.py       quem diria: whoosh/impact/pop/chime/riser/steps + reverb + loudness
src/build_frames.py  driver (paralelo por frame)  src/mux.py  encode + loudnorm 2-pass
verify.sh          gates de máquina (ffprobe, scene detect, black/freeze, volume, contato)
REPORT.md          relatório técnico com saídas brutas e desvios declarados
```

Reproduzir tudo: `bash scripts/build_all.sh`  (precisa de `.venv` com numpy/scipy/pillow e
de `ffmpeg`/`ffprobe` em `bin/` — ver `state/install_log.txt`).
