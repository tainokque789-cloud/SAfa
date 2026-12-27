#!/usr/bin/env bash
# Reprodução completa: motor -> frames -> áudio -> mux -> verificação.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/bin:$PATH"
echo "[1/5] compilando rasterizador (C, sem GL)"
gcc -O3 -ffast-math -o tools/raster src/raster.c -lm
echo "[2/5] renderizando 300 frames (1080x1920, 2 amostras/pixel)"
.venv/bin/python src/build_frames.py --out frames --start 0 --end 300 --jobs "${JOBS:-2}"
echo "[3/5] sintetizando trilha/SFX procedurais"
.venv/bin/python src/audio.py output/sfx.wav
echo "[4/5] mux H.264 + AAC (loudnorm 2-pass)"
.venv/bin/python src/mux.py
echo "[5/5] verificação por máquina"
bash verify.sh | tee output/logs/verify_final.txt
