# Progresso

## Fase 1 — SDD & Memory Bank: concluída (specs/ e memory-bank/ criados).

## Fase 2 — Aquisição de ferramentas (logs reais)
- Ambiente: 2 vCPU, 3,8 GiB RAM, sem GPU, sem root, sem ffmpeg do sistema.
- ffmpeg: OK via `imageio-ffmpeg` (binário estático, PyPI) no `.venv`.
- TTS Método A (API neural configurada): OK — voz `voice-00` pt-BR escolhida pelo usuário via add_voice; 5 clipes via generate_speech.
- TTS Método B (edge-tts): instalado, endpoint speech.platform.speech.microsoft.com -> HTTP 000 (bloqueado). FALHOU.
- TTS Método C (piper-tts): huggingface.co -> HTTP 000 (bloqueado). FALHOU.
- TTS Método D (procedural): NÃO usado (voz robótica proibida).
- Motor 3D Método A (Blender via bpy 5.0.1 do PyPI): instalado, mas `import bpy` falha: faltam libGL, libXrender, libSM, libICE, MaterialX etc. Sem root, não há como instalar via apt. FALHOU.
- Motor 3D Método B (Three.js + Playwright + Chromium): OK. Chromium obtido do npm (`@sparticuz/chromium@131`); libs al2/al2023 extraídas manualmente (`tools/render3d/extract_libs.mjs`); WebGL via SwiftShader. Renderização 1080x1920 ~4,7 s/frame. USADO.
- FFmpeg (montagem): imageio-ffmpeg. USADO.
- SFX: procedurais em numpy (`scripts/make_sfx.py`) — impacto, whoosh, tiques, glitch, pouso, cama de chuva/pad. USADO.

## Fase 3/4 — Render e auditoria
- Render 1ª passada: frames 0–449 (cenas completas).
- Auditoria 1: contact sheet mostrou drone dominante nos cortes 3 e 4 (monitor escondido, mecânico ausente no re-gancho) e true peak do áudio em -0,9 dBFS (acima de -1,0).
- Correção 1 (aplicada): loudnorm TP -2,0 (áudio agora -14,8 LUFS, TP -1,9 dBFS). Cortes 3–5 reenquadrados (câmera recuada/lateral). Frames 180–449 re-renderizados.
