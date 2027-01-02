# Plano — Stack CPU-only

## Ambiente (validado no início)
- 2 vCPU, 3,8 GB RAM, sem GPU, Python 3.11, Node 22.
- Rede: apenas `github.com`, `codeload.github.com`, `api.github.com`, `registry.npmjs.org`, `pypi.org`, `files.pythonhosted.org` respondem. HF/Bing/Playwright-CDN/Google/objects.githubusercontent = bloqueados (testado com curl).

## Método 3D (escada A→B→C→D)
- **A** Playwright+Chromium SwiftShader: download do Chromium via CDN oficial bloqueado (`cdn.playwright.dev` = 000). Alternativa testada: `@sparticuz/chromium` (npm) + `puppeteer-core` + Three.js — teste de frame/tempo registrado em `memory-bank/progress.md`; se lento demais para 480–600 frames @1080p, cai para D.
- **B** Blender headless: binário em blender.org (bloqueado) e apt sem listas/rede — inviável no sandbox.
- **C** Binário portátil genérico: mesma barreira de rede de B.
- **D** (primário se A inviável) Renderizador 3D próprio em Python CPU (`src/render3d.py`): projeção perspectiva real, ordenação por profundidade (painter), shading flat + fog, texturas procedurais (pedra portuguesa, concreto manchado), rig hierárquico de stickman, câmeras animadas com easing/shake. PIL (C) para rasterização de polígonos; numpy para céu/vinheta.
- Página Three.js (`web/scene3d.html`) preserva a prova do caminho A no navegador do usuário.

## FFmpeg (escada A→B→C→D)
- A apt/brew: FAIL (sem rede p/ deb.debian.org, sem listas).
- **B `imageio-ffmpeg`: PASS** — binário estático `ffmpeg-linux-x86_64-v9.0.2` via PyPI (venv `.venv/`).
- `ffprobe` não acompanha o pacote: equivalência via `ffmpeg -i` + `volumedetect`/`loudnorm` (documentado).

## Voz PT-BR (escada A→B→C→D + Gate anti-robótica)
- A API neural (Edge): FAIL — `speech.platform.bing.com` bloqueado.
- B edge-tts `pt-BR-AntonioNeural`: FAIL — mesmo host bloqueado.
- **C Piper TTS (neural VITS, CPU): PASS** — `piper-tts` via PyPI (inclui `piper-phonemize` c/ espeak-ng-data p/ fonemização — a *síntese* é neural, não espeak) + voz masculina `pt_BR-faber-medium` obtida de repositório GitHub com o `.onnx` em árvore (`SueliHora/fofoca` via git sparse-clone; assets de release/HF bloqueados). SHA-256 conferido: `858555e3…f95aa7` (idêntico ao card oficial rhasspy/piper-voices).
- D Kokoro/XTTS: dependem de HF (bloqueado) — desnecessário após C passar.
- **Gate:** proibido espeak/pyttsx3 como voz final — respeitado (Piper é rede neural VITS).

## Áudio primeiro
1. Síntese por segmento (7 falas) → WAV 22050 Hz.
2. Trim de silêncios → ajuste de duração por segmento (`atempo`) p/ caber nas janelas da spec.
3. Palavra-tempos proporcionais (caracteres) por segmento → `audio/words.json` (legenda karaokê).
4. SFX 100% sintetizados (numpy): ambiente urbano, whoosh, estalo metálico, vento da queda.
5. Mix + `loudnorm` (-14 LUFS, TP -1,5) → verificação `volumedetect` (pico <= -1 dB).

## Render & QA (Gauntlet)
1. Preview rápido 540x960 → contact sheet → inspeção visual (leitura das imagens).
2. Correções mínimas (máx. 3 rodadas), sem regredir cenas aprovadas (catraca).
3. Final 1080x1920, 24 fps (480 frames), H.264/AAC via ffmpeg pipe (PNGs via stdin, sem frames em disco).
4. `ffmpeg -i` (metadados), `volumedetect`, contact_sheet 24+ frames, teste de frames pretos (mean luma).
5. Site: `web/index.html` escuro/responsivo, player 9:16, download, grade de frames, métricas, lições. Servidor HTTP 0.0.0.0:8080 + `curl` 200 na página e no mp4.
