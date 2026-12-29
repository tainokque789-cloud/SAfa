#!/usr/bin/env bash
# Concatena os 4 segmentos e muxa o áudio final.
set -e
FF=".venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2"
ls -l out/seg_*.mp4
printf "file 'seg_0.mp4'\nfile 'seg_1.mp4'\nfile 'seg_2.mp4'\nfile 'seg_3.mp4'\n" > out/list.txt
$FF -y -v error -f concat -safe 0 -i out/list.txt -i audio/mix/mix.wav \
   -map 0:v:0 -map 1:a:0 -c:v libx264 -preset medium -crf 17 -pix_fmt yuv420p \
   -r 30 -c:a aac -b:a 192k -ar 48000 -ac 2 -shortest -movflags +faststart \
   -metadata title="O Túnel — mini-filme 3D em loop (9:16)" out/final_1080x1920_30fps.mp4
echo "--- final ---"
$FF -hide_banner -i out/final_1080x1920_30fps.mp4 2>&1 | grep -E "Duration|Stream"
