#!/bin/bash
# Tentativas C (espelhos npm/PyPI) + sondagem final da voz piper pt_BR. Loga tudo.
cd /home/user/SAfa/studio_3d || exit 1
L=build_install.log
{
echo ""
echo "===== TENTATIVA C (npm registry: ffmpeg/ffprobe/fontes com binario embutido no tarball) ====="
for pkg in "@ffmpeg-installer/linux-x64" "@ffprobe-installer/linux-x64" "@fontsource/lilita-one" "@fontsource/montserrat"; do
  name=$(echo "$pkg" | sed 's#@##; s#/#-#g')
  url=$(curl -s --max-time 30 "https://registry.npmjs.org/$(echo $pkg | sed 's#/#%2f#')/latest" | grep -oE '"tarball":"[^"]+"' | head -1 | cut -d'"' -f4)
  echo "[$pkg] tarball=$url"
  [ -n "$url" ] && curl -fSL --max-time 300 -o "work/${name}.tgz" "$url" 2>&1 | tail -1
done
mkdir -p work/npm-ffmpeg work/npm-ffprobe work/npm-lilita work/npm-montserrat
tar -xzf work/ffmpeg-installer-linux-x64.tgz -C work/npm-ffmpeg 2>/dev/null
tar -xzf work/ffprobe-installer-linux-x64.tgz -C work/npm-ffprobe 2>/dev/null
tar -xzf work/fontsource-lilita-one.tgz -C work/npm-lilita 2>/dev/null
tar -xzf work/fontsource-montserrat.tgz -C work/npm-montserrat 2>/dev/null
echo "-- binarios encontrados:"; find work/npm-ffmpeg work/npm-ffprobe -type f | head -10
FF=$(find work/npm-ffmpeg -type f -name ffmpeg | head -1); FP=$(find work/npm-ffprobe -type f -name ffprobe | head -1)
[ -n "$FF" ] && { chmod +x "$FF"; "$FF" -version 2>/dev/null | head -1; "$FF" -encoders 2>/dev/null | grep -E "libx264| aac " | head -3; }
[ -n "$FP" ] && { chmod +x "$FP"; "$FP" -version 2>/dev/null | head -1; }
echo "-- fontes fontsource:"; find work/npm-lilita work/npm-montserrat -name "*.woff2" | grep -E "latin-(400|600|700)-normal" | head -12

echo ""
echo "===== CONVERSAO WOFF2 -> TTF (fonttools) ====="
python3 - <<'PY'
import glob
from fontTools.ttLib import TTFont
jobs = [
 ("work/npm-lilita/package/files/lilita-one-latin-400-normal.woff2", "assets/fonts/LilitaOne-Regular.ttf"),
 ("work/npm-montserrat/package/files/montserrat-latin-400-normal.woff2", "assets/fonts/Montserrat-Regular.ttf"),
 ("work/npm-montserrat/package/files/montserrat-latin-600-normal.woff2", "assets/fonts/Montserrat-SemiBold.ttf"),
 ("work/npm-montserrat/package/files/montserrat-latin-700-normal.woff2", "assets/fonts/Montserrat-Bold.ttf"),
]
for src, dst in jobs:
    try:
        f = TTFont(src); f.flavor = None; f.save(dst); print("OK", dst)
    except Exception as e:
        print("FALHOU", src, "->", dst, e)
PY
ls -la assets/fonts/

echo ""
echo "===== VOZ PIPER pt_BR: testando download do asset GitHub (sherpa-onnx) ====="
curl -fL --max-time 120 -o work/voice-faber-int8.tar.bz2 -w "http=%{http_code} size=%{size_download}\n" \
  "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-pt_BR-faber-medium-int8.tar.bz2" 2>&1 | tail -2
ls -la work/voice-faber-int8.tar.bz2 2>/dev/null

echo "===== VOZ: teste HF (huggingface.co) verbose curto ====="
curl -sI --max-time 20 -w "http=%{http_code}\n" "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx" 2>&1 | tail -3

echo "===== VOZ: busca de repos espelho via api.github.com ====="
curl -s --max-time 30 "https://api.github.com/search/repositories?q=piper-voices+in:name&per_page=8" | grep -oE '"full_name": "[^"]+"' | head -8
echo "node: $(node --version 2>/dev/null || echo AUSENTE) npm: $(npm --version 2>/dev/null || echo AUSENTE)"
echo "[C2-RESULT] fim"
} >> "$L" 2>&1
echo "install_c2 done"
