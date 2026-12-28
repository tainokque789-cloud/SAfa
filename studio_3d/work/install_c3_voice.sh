#!/bin/bash
# VOZ pt_BR neural: espelhos GitHub via codeload (host permitido) + validacao anti-LFS.
cd /home/user/SAfa/studio_3d || exit 1
L=build_install.log
{
echo ""
echo "===== VOZ pt_BR (tentativa C2: espelhos via codeload.github.com) ====="
for repo in Code-Genious/Piper-voices TheGB0077/piper-voices Zehlewi/piper-voices; do
  echo "-- arvore de $repo (paths pt_BR .onnx):"
  curl -s --max-time 30 "https://api.github.com/repos/$repo/git/trees/HEAD?recursive=1" \
    | grep -oE '"path": "[^"]*pt_BR[^"]*"' | head -10
done
for repo in Code-Genious/Piper-voices TheGB0077/piper-voices Zehlewi/piper-voices; do
  name=$(echo "$repo" | tr '/' '-')
  ok=0
  for br in main master; do
    if curl -fsSL --max-time 300 -o "work/mirror-$name.tar.gz" "https://codeload.github.com/$repo/tar.gz/refs/heads/$br" 2>/dev/null; then ok=1; break; fi
  done
  echo "-- $repo download_ok=$ok tamanho=$(stat -c%s work/mirror-$name.tar.gz 2>/dev/null || echo 0)"
  [ "$ok" = 1 ] || continue
  mkdir -p "work/mirror-$name" && tar -xzf "work/mirror-$name.tar.gz" -C "work/mirror-$name" 2>/dev/null
  find "work/mirror-$name" -name "*.onnx" -path "*pt_BR*" -exec ls -la {} \; | head -8
done
python3 - <<'PY'
import glob, os, shutil
cands = []
for p in sorted(glob.glob("work/mirror-*/*/**/*.onnx", recursive=True) + glob.glob("work/mirror-*/*/*.onnx")):
    if "pt_BR" not in p: continue
    try:
        with open(p,'rb') as f: head = f.read(64)
    except Exception: continue
    real = os.path.getsize(p) > 3_000_000 and not head.startswith(b"version https://git-lfs")
    cands.append((p, os.path.getsize(p), real))
for p, sz, real in cands: print("CAND", p, sz, "REAL" if real else "LFS/pointer")
# prefere medium do faber/cadu/jeff; senao qualquer pt_BR real
pref = [c for c in cands if c[2] and any(k in c[0] for k in ("faber","cadu","jeff")) and "medium" in c[0]]
pick = (pref or [c for c in cands if c[2]] or [None])[0]
if pick:
    src = pick[0]
    shutil.copy(src, "assets/voice/pt_BR.onnx")
    js = src + ".json"
    if os.path.exists(js): shutil.copy(js, "assets/voice/pt_BR.onnx.json")
    print("VOICE_OK", src, "-> assets/voice/pt_BR.onnx")
else:
    print("VOICE_FAIL: nenhum .onnx pt_BR real nos espelhos")
PY
ls -la assets/voice/ 2>/dev/null
echo "[C3-RESULT] fim da tentativa de voz"
} >> "$L" 2>&1
echo "install_c3 done"
