#!/usr/bin/env bash
set -u
V="output/video_final.mp4"
test -s "$V" && echo "FILE_OK=1" || echo "FILE_OK=0"
ls -lh "$V"
echo "--- FFPROBE VIDEO ---"
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_frames,duration -of default=noprint_wrappers=1 "$V"
echo "--- FFPROBE AUDIO ---"
ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate,channels,duration -of default=noprint_wrappers=1 "$V"
echo "--- SCENE CUTS ---"
ffprobe -v error -f lavfi -i "movie=$V,select='gt(scene,0.3)'" -show_entries frame=pts_time -of csv=p=0
echo "--- BLACK DETECT ---"
ffmpeg -hide_banner -i "$V" -vf "blackdetect=d=0.1:pix_th=0.05" -an -f null - 2>&1 | grep "black_start" || echo "BLACK_FRAMES=0"
echo "--- FREEZE DETECT ---"
ffmpeg -hide_banner -i "$V" -vf "freezedetect=n=0.003:d=0.5" -an -f null - 2>&1 | grep "freeze_start" || echo "FREEZE_SEGMENTS=0"
echo "--- AUDIO VOLUME ---"
ffmpeg -hide_banner -i "$V" -af "volumedetect" -vn -f null - 2>&1 | grep -E "mean_volume|max_volume"
echo "--- CONTACT SHEET (4x3 = 12 frames) ---"
timeout 60 ffmpeg -y -hide_banner -i "$V" -vf "fps=1.2,scale=270:480,tile=4x3" -frames:v 1 output/contact_sheet.jpg
ls -lh output/contact_sheet.jpg
