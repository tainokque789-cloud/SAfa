# PLANO DE EXECUÇÃO

1. **Ambiente** — instalar dependências pelos métodos A→B→C→D, logando em
   `../build_install.log`: ffmpeg/ffprobe, g++, python3, numpy, Pillow,
   fontes (Montserrat/Lilita One), TTS neural.
2. **Motor C++** (`../src_cpp/`, `build.sh` com g++ -O3 -pthread):
   malhas procedurais (terreno, casas, árvores, personagem robô, nuvens, astro),
   materiais/especular, 3 pontos de luz + rim, shadow map, câmera suave,
   exportação RGBA/RGB por stdout.
3. **Amostra (gate de orçamento)** — renderizar 4 s, medir s/quadro, registrar em
   `memory/progress.md`; se estimativa > 10 min, baixar resolução interna
   (mantendo saída 1080x1920 via upscale FFmpeg lanczos).
4. **Roteiro/áudio (Python)** — texto PT-BR (payoff-first 0–3 s), TTS por frase,
   música/SFX procedurais, legendas PNG na zona segura, tabela de cenas sincronizada
   às falas (duração total = duração da narração).
5. **Render principal** — frames C++ → FFmpeg (video-only) → mux com áudio +
   legendas → `out/video_principal.mp4`.
6. **Gauntlet (máx. 3 rodadas)** — contact sheet + checagem crítica isolada
   (ffprobe, blackdetect >0, freezedetect >0,5 s, volumedetect pico <= −1 dB,
   inspeção visual da grade). Corrigir só o reprovado; registrar em learned-rules.
7. **Mini filme 20 s loop** — órbita 360° com todos os ciclos em período de 20 s
   (frame 599 ≈ frame 0), áudio periódico + crossfade 0,25 s; medir MAE com
   Pillow/numpy e ajustar até <= 12,0; gerar `loop_contact_sheet.jpg`.
8. **Relatório final** — caminhos, saídas reais de ffprobe/MAE, resumo do log de
   downloads, itens degradados declarados, roteiro + tabela de cenas.
