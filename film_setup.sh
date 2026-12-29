#!/usr/bin/env bash
# Recria o ambiente de render (CPU) do mini-filme.
set -e
python3 -m venv .venv 2>/dev/null || true
. .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet numpy pillow imageio-ffmpeg
python -c "import numpy,PIL,imageio_ffmpeg;print('ok',numpy.__version__,PIL.__version__,imageio_ffmpeg.get_ffmpeg_exe())"
