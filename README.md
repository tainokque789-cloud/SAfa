# SAfa — Av. Paulista: o ar-condicionado (20s, 3D procedural)

Recriação por código dos primeiros 20 segundos do vídeo-alvo: stickmen 3D,
Av. Paulista ao pôr do sol, narração PT-BR e edição TikTok — 100% CPU, sem GPU.

- **Vídeo final:** `web/video_final.mp4` (1080x1920, H.264/AAC, 20s) · site em `web/index.html`
- **Cena interativa Three.js:** `web/scene3d.html`
- **SDD:** `specs/spec.md` (AC-1..AC-8) · `specs/plan.md` · `specs/tasks.md`
- **Memory Bank:** `memory-bank/learned-rules.md` · `memory-bank/progress.md`

## Rebuild (CPU-only)
```bash
python3 -m venv .venv && .venv/bin/pip install imageio imageio-ffmpeg edge-tts pillow numpy piper-tts
cp .venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2 bin/ffmpeg
# voz neural pt_BR-faber-medium: git sparse-clone de repo com o .onnx em árvore (ver specs/plan.md) -> models/tts/
.venv/bin/python src/make_audio.py     # narração + SFX + mix -14 LUFS
.venv/bin/python src/render3d.py --mode preview   # 540x960
.venv/bin/python src/render3d.py --mode final     # 1080x1920 -> web/video_final.mp4
cd web && python3 -m http.server 8080 --bind 0.0.0.0
```
