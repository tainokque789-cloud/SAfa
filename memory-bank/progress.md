# Progress — métodos tentados (A→B→C→D) e resultados reais

Data: 2027-01-02 (UTC). Ambiente: 2 vCPU, 3,8 GB RAM, Python 3.11.2, Node v22.22.3, sem GPU, sem ffmpeg/ffprobe/blender no PATH.

## FFmpeg
- A) apt/brew: FAIL — `deb.debian.org` inalcançável (curl 000), `apt-cache policy ffmpeg` sem candidato/listas.
- B) `imageio-ffmpeg` (PyPI): **PASS** — `ffmpeg n9.0.2` estático em `.venv/.../binaries/ffmpeg-linux-x86_64-v9.0.2`; copiado p/ `bin/ffmpeg`. `ffprobe` não incluído (usar `ffmpeg -i`).

## Voz PT-BR (gate anti-robótica: espeak/pyttsx3 proibidos como final)
- A) API neural via edge-tts (`pt-BR-AntonioNeural`): FAIL — `speech.platform.bing.com:443` inalcançável (ClientConnectorError), arquivo 0 bytes.
- B) edge-tts (mesmo host): FAIL idem.
- C) Piper TTS CPU (neural VITS): **PASS** —
  - `piper-tts` instalado via PyPI na venv.
  - Modelo: releases do GitHub FAIL (`release-assets.githubusercontent.com` SSL reset) e HF FAIL (000) → obtido via **git sparse-clone** de repo com `.onnx` em árvore (`SueliHora/fofoca/text-to-audio/models/pt_BR-faber-medium.onnx`, 63.201.294 bytes, sem LFS).
  - SHA-256 obtido = `858555e3a064209c57088fe6bd70c4c3dc54d03eaa00c45d5ecaf43a33f95aa7` = idêntico ao card oficial rhasspy/piper-voices. ✔
- D) Kokoro/XTTS: mitigado por HF bloqueado; não necessário (C passou). Piper faber = voz masculina jovem natural PT-BR.

## 3D CPU
- A) Playwright + Chromium oficial: FAIL de rede — `cdn.playwright.dev` = 000 (download do browser impossível). Alternativa npm (`@sparticuz/chromium` + `puppeteer-core` + three) registrada como teste de viabilidade (T5) com medição de ms/frame.
- B) Blender headless: FAIL — download (blender.org) bloqueado + apt morto.
- C) Binário portátil: FAIL — mesma barreira de rede.
- D) Renderizador 3D próprio Python CPU (`src/render3d.py`): **caminho primário** — determinístico, rápido em 2 vCPU, texturas procedurais, rig hierárquico.

## Vídeo original (referência)
- `ssstik.io_1798223363174.mp4`: 576x1024, 30 fps, H.264, 86,7s (alvo = 20 primeiros segundos).

## Pendente
- T5 teste SwiftShader (medir), T6 áudio, T7 cena, T8 preview/inspeção, T9 final, T10 site/servidor.


## Resultado final (2027-01-02)
- **Método A (teste):** Chromium npm extraído (`@sparticuz/chromium`), mas launch falha: faltam só 3 libs do SO (`libnspr4.so`, `libnss3.so`, `libnssutil3.so` — `ldd`); apt sem rede para instalá-las (`deb.debian.org` inacessível). Playwright oficial idem (CDN bloqueada). **A inviável neste sandbox**; página Three.js entregue p/ execução no navegador do usuário (`web/scene3d.html`, three r188 local).
- **Método D (renderizador próprio): PASS** — preview 540x960 em ~22s; final 1080x1920/24fps (480 frames) em ~68s.
- **Gauntlet:** contact_sheet 25 frames inspecionado (7 cenas na ordem, zero pretos/congelados); `ffmpeg -i`: 1080x1920 H.264 High yuv420p 24fps + AAC LC 44100 estéreo, 20,00s, 4786 kb/s, 11.966.853 bytes; `volumedetect`: mean -18,6 dB, **max -4,4 dB**; loudnorm: **-14,75 LUFS**, TP -4,41 dB; `blackdetect`: nenhuma ocorrência; diff 1/s entre frames: menor = 7,58 (nada congelado).
- **Servidor:** `python3 -m http.server 8080 --bind 0.0.0.0` em `web/` — curl: `/` 200, `/video_final.mp4` 200, `/contact_sheet.jpg` 200, `/scene3d.html` 200.


## V2 final (2027-01-02, sessão #2) — acabamento elevado ENTREGUE
- Áudio v2 regenerado (fala completa Cena 1, 60 palavras, sem overlaps): loudnorm final -14,74 LUFS, true-peak -4,22 dB.
- Renderer v2: texturas ray-mapped (pedra portuguesa torcida + concreto fractal c/ fog dourado), AC detalhado (grade circular c/ pás/anéis, aletas, rótulo com depth-bias), ônibus/banca/árvores detalhados, stickman polido sem clipping, sombras blob suaves, legendas via subtitles.py (espaço validado), HUD com linha-guia.
- Gauntlet 3 rodadas/cena: contact_sheet (25 frames) + debug_cena_1..7 full-size inspecionados; defeitos corrigidos sem regressão (calçada-xadrez, placa da banca ocluída, barras do balancim na Cena 5, mancha-placa, cabeças cortadas C6, rótulo C7, bug da janela de olhar).
- Final: web/video_final.mp4 24.191.085 bytes, 1080x1920 H.264 High 9510 kb/s + AAC 159 kb/s, 20,00 s, 9676 kb/s total; blackdetect limpo; diff 1s mínimo 10,96 (sem congelados).
