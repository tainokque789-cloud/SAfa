#!/usr/bin/env bash
# FASE 2 - Aquisição resiliente multi-método. Registra cada tentativa + exit code.
set -u
REPO="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$REPO/state/install_log.txt"
export PATH="$PWD/bin:$PATH"
: > "$LOG"
log() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

log "===== HOST ====="
log "whoami=$(whoami) nproc=$(nproc) kernel=$(uname -r) mem=$(free -m | awk '/Mem:/{print $2}')MB"
log "network_allowlist=github.com,codeload.github.com,api.github.com,registry.npmjs.org,pypi.org,files.pythonhosted.org"

log "===== 2.1 MOTOR 3D REAL ====="
log "--- Método A: Blender headless (apt) ---"
which blender >>"$LOG" 2>&1; log "which blender exit=$?"
timeout 180 apt-get update >>"$LOG" 2>&1; log "apt-get update exit=$?"
timeout 180 apt-get install -y blender >>"$LOG" 2>&1; log "apt-get install blender exit=$?"

log "--- Método B: Blender binário oficial / bpy wheel ---"
curl -fsSL -o /dev/null -w "%{http_code}\n" --max-time 25 https://download.blender.org/release/ >>"$LOG" 2>&1
log "download.blender.org exit=$? (host fora da allowlist => bloqueado)"
timeout 300 .venv/bin/pip download --no-deps -d /tmp/bpy_dl bpy >>"$LOG" 2>&1
log "pip download bpy exit=$?"
ls -lh /tmp/bpy_dl 2>/dev/null | tail -3 >>"$LOG"

log "--- Método C: Three.js + Playwright/Puppeteer (chromium) ---"
which chromium chromium-browser google-chrome >>"$LOG" 2>&1; log "which chromium exit=$?"
timeout 120 .venv/bin/pip download --no-deps -d /tmp/pw python-playwright >>"$LOG" 2>&1; log "pip download playwright exit=$?"
curl -fsSL -o /dev/null -w "%{http_code}\n" --max-time 20 https://cdn.playwright.dev/ >>"$LOG" 2>&1; log "cdn.playwright.dev exit=$? (fora da allowlist)"

log "--- Método D: Python 3D real por software (GL bindings) ---"
timeout 180 .venv/bin/pip install moderngl pyrender >>"$LOG" 2>&1; log "pip install moderngl pyrender exit=$?"
.venv/bin/python - >>"$LOG" 2>&1 <<'PY'
try:
    import moderngl
    ctx = moderngl.create_standalone_context(backend='egl')
    print("moderngl EGL OK", ctx)
    ec = 0
except Exception as e:
    print("moderngl FAIL:", type(e).__name__, e)
    ec = 1
raise SystemExit(ec)
PY
log "moderngl standalone_context exit=$?"
.venv/bin/python - >>"$LOG" 2>&1 <<'PY'
import ctypes.util
for lib in ("OpenGL", "EGL", "OSMesa", "GLX"):
    print(f"lib{lib}: {ctypes.util.find_library(lib)}")
PY
log "libGL/EGL/OSMesa lookup exit=$? (todos None => sem driver GL no host)"

log "===== 2.2 FFMPEG / FFPROBE ====="
log "--- Método A: which ---"
which ffmpeg ffprobe >>"$LOG" 2>&1; log "which ffmpeg/ffprobe exit=$?"
log "--- Método B: gerenciador do SO ---"
timeout 120 apt-get install -y ffmpeg >>"$LOG" 2>&1; log "apt-get install ffmpeg exit=$?"
log "--- Método C: pip imageio-ffmpeg + npm @ffprobe-installer ---"
.venv/bin/pip install imageio-ffmpeg >>"$LOG" 2>&1; log "pip imageio-ffmpeg exit=$?"
FF=$(.venv/bin/python -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())" 2>>"$LOG")
log "imageio-ffmpeg binary: $FF"
cp -f "$FF" tools/ffmpeg/ffmpeg && chmod +x tools/ffmpeg/ffmpeg; log "install tools/ffmpeg/ffmpeg exit=$?"
cd /tmp && timeout 120 curl -fsSL -o ffprobe.tgz https://registry.npmjs.org/@ffprobe-installer/linux-x64/-/linux-x64-5.2.0.tgz >>"$LOG" 2>&1
log "curl ffprobe npm tarball exit=$?"
tar xzf ffprobe.tgz >>"$LOG" 2>&1 && cp -f package/ffprobe /home/user/SAfa/tools/ffmpeg/ffprobe && chmod +x /home/user/SAfa/tools/ffmpeg/ffprobe
log "extract+install tools/ffmpeg/ffprobe exit=$?"
cd /home/user/SAfa
ffmpeg -hide_banner -version | head -1 | tee -a "$LOG"
ffprobe -hide_banner -version | head -1 | tee -a "$LOG"
ffmpeg -hide_banner -encoders 2>/dev/null | grep -E "libx264 | aac " | tee -a "$LOG"
ffmpeg -hide_banner -filters 2>/dev/null | grep -E " (blackdetect|freezedetect|volumedetect|loudnorm|drawtext|scdet|tile) " | tee -a "$LOG"

log "===== 2.3 TTS NEURAL ====="
log "--- Método A: edge-tts ---"
timeout 120 .venv/bin/pip install edge-tts >>"$LOG" 2>&1; log "pip edge-tts exit=$?"
timeout 45 .venv/bin/edge-tts --voice pt-BR-AntonioNeural --text "teste" --write-media /tmp/tts_test.mp3 >>"$LOG" 2>&1
log "edge-tts synth exit=$? (speech.platform.bing.com fora da allowlist)"
log "--- Método B: piper-tts ---"
timeout 120 .venv/bin/pip download --no-deps -d /tmp/piper piper-tts >>"$LOG" 2>&1; log "pip download piper-tts exit=$?"
curl -fsSL -o /dev/null -w "%{http_code}\n" --max-time 20 https://huggingface.co/ >>"$LOG" 2>&1; log "huggingface.co exit=$? (fora da allowlist => modelo ONNX indisponível)"
log "--- Método C: API/voz do ambiente ---"
log "env TTS keys: $(env | grep -ciE 'ELEVEN|AZURE|GOOGLE_APPLICATION|OPENAI|AWS_ACCESS')  (0 = nenhuma)"
log "===== FIM ====="
