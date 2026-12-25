# Active Context (estado final desta rodada)

- **Entrega pronta**: `output/final_tiktok.mp4` (24,00s, 1080x1920, 30fps, 720 frames, H.264/AAC, 7,5 MB) + `audit/contact_sheet.jpg` (30 frames), `audit/audio_check.txt`, `audit/critic.json` (média 7,50; única lacuna = narração).
- **Pipeline reproduzível sem anexos**: `scenes/script.txt` → `scenes/skeleton.json` → `scripts/scene_01..04.py` (+ `scripts/stickman3d.py`) → `scripts/render_all.py` → `scripts/make_audio.py` → ffmpeg via `work/ffmpeg` (imageio-ffmpeg em `.venv`) → `scripts/audit.py`. Só dependem de `.venv` (pillow/numpy/imageio-ffmpeg/edge-tts/piper-tts).
- **Para trocar o roteiro**: editar `scenes/script.txt`, `scenes/skeleton.json` (legendas em `CAPTIONS` em `scripts/stickman3d.py`) e as poses em `scripts/scene_0N.py`; rerodar render+áudio+audit.
- **Para ter narração neural**: ambiente com rede p/ `speech.platform.bing.com` ou `huggingface.co` (ou chave de API) → `bash scripts/tts_chain.sh` → `scripts/make_audio.py` (mixa voz_piper.wav) → remux só-áudio (comando em `audit/critic.json:acao_corretiva_minima`). Não re-renderizar.
- **Pendências declaradas**: voz Método D (FALHA, não PASS); estilo low-poly chapado do Método D (Blender/Three.js indisponíveis na sandbox).
