#!/usr/bin/env bash
# Monta output/final_tiktok.mp4 a partir dos frames PNG (30 fps, 1080x1920) e da mixagem 48 kHz.
set -euo pipefail
FF=$(python3 -c "import imageio_ffmpeg as i;print(i.get_ffmpeg_exe())")
mkdir -p output
"$FF" -y -loglevel error -framerate 30 -i tmp/frames/f%05d.png -i tmp/mix_48k.wav \
  -map 0:v:0 -map 1:a:0 \
  -c:v libx264 -preset slow -crf 17 -profile:v high -pix_fmt yuv420p -r 30 -g 60 \
  -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -af "loudnorm=I=-14:TP=-2.0:LRA=11" \
  -t 15 -movflags +faststart output/final_tiktok.mp4
echo "assembled output/final_tiktok.mp4"
