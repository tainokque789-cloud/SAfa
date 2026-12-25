# Plano técnico

## Arquitetura de scripts (diretório `scripts/`)
- `scripts/scene_skeleton.py` — esqueleto: IDs de cena, tempos, posições (X,Y,Z), câmera, props. Fonte única (JSON em `specs/skeleton.json`).
- `scripts/render_blender.py` — motor 3D Método A (Blender/bpy headless, Cycles CPU, denoise). Gera PNG por frame em `tmp/frames/`.
- `scripts/render_numpy.py` — motor Método D (raymarcher/rasterizer procedural NumPy). Usado somente se o Método A falhar.
- `scripts/make_sfx.py` — SFX procedurais (whoosh, impacto, tique, glitch, pouso) em WAV 48 kHz.
- `scripts/mix_audio.py` — mixagem: voz + SFX com ducking, normalização e limitador de pico.
- `scripts/assemble.sh` — ffmpeg: frames -> H.264, áudio -> AAC, mux em `output/final_tiktok.mp4`.
- `scripts/audit.sh` — contact sheet, audio_check.txt, freezedetect, ffprobe.

## Motor 3D escolhido
- Tentativa A: Blender 4.x via pacote `bpy` (PyPI), Cycles CPU, 1080x1920 renderizado em 720x1280 e escalado, samples baixas + denoise.
- Fallback D: rasterizador procedural em NumPy com z-buffer e sombreamento Blinn-Phong, com camadas de profundidade e neblina por distância.

## Estratégia de render CPU-safe
- Máquina: 2 vCPU, 3,8 GiB RAM, sem GPU.
- Render em passes por cena (5 cenas); PNG por frame; retomada se já existir frame (idempotente).
- Paralelismo: no máximo 2 processos.

## TTS
- Voz neural via ferramenta de voz do Arena (add_voice + generate_speech) em pt-BR. edge-tts (Microsoft) e HuggingFace (piper) estão bloqueados no sandbox -> Métodos B e C falharam (ver memory-bank/progress.md).
