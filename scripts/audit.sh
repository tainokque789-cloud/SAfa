#!/usr/bin/env bash
# Auditoria determinística: contact sheet, áudio (LUFS/pico), freezedetect e resolução.
set -uo pipefail
FF=$(python3 -c "import imageio_ffmpeg as i;print(i.get_ffmpeg_exe())")
V=output/final_tiktok.mp4
mkdir -p audit
"$FF" -y -loglevel error -i "$V" -vf "fps=2,scale=180:320,tile=6x5:padding=4:color=black" -frames:v 1 audit/contact_sheet.jpg
{
  echo "== stream info (ffmpeg -i) =="
  "$FF" -hide_banner -i "$V" 2>&1 | grep -E "Duration|Stream" 
  echo "== ebur128 (LUFS integrado / true peak) =="
  "$FF" -hide_banner -nostats -i "$V" -filter_complex "[0:a]ebur128=peak=true[o]" -map "[o]" -f null - 2>&1 | grep -E "^ +(I|LRA|Peak):" 
  echo "== volumedetect =="
  "$FF" -hide_banner -nostats -i "$V" -af volumedetect -vn -f null - 2>&1 | grep -E "max_volume|mean_volume"
  echo "== freezedetect (vídeo) =="
  "$FF" -hide_banner -nostats -i "$V" -vf "freezedetect=n=-60dB:d=0.5" -map 0:v -f null - 2>&1 | grep -E "freeze_(start|end|duration)" || echo "nenhum frame congelado >= 0,5 s"
} > audit/audit_raw.txt 2>&1
cat audit/audit_raw.txt
