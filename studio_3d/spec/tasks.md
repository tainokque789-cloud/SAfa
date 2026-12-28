# TASKS

- [ ] Ambiente: ffmpeg/ffprobe, numpy, Pillow, fontes, TTS (métodos A–D logados)
- [ ] Motor C++ compila via `src_cpp/build.sh` (sem warnings fatais)
- [ ] Amostra 3–5 s renderizada; s/quadro medido e registrado; resolução interna definida
- [ ] Roteiro principal (contingência declarada) + tabela de cenas com tempos/falas
- [ ] Narração neural sintetizada; música/SFX; pico final <= −1 dB
- [ ] `out/video_principal.mp4` renderizado (1080x1920, 30 fps, AAC 48 kHz)
- [ ] Rodada gauntlet 1: contact_sheet.jpg inspecionado + checagens automáticas
- [ ] Correções (se houver) sem regressão — rodadas 2/3 se necessário
- [ ] `out/mini_filme_20s_loop.mp4` (600 quadros exatos) + loop_contact_sheet.jpg
- [ ] MAE frame599×frame0 medido <= 12,0 e registrado
- [ ] Relatório final com provas (ffprobe, MAE, log, degradados) + roteiro/tabela

## Resultado final (2026-12-28)
- [x] Motor 3D C++17 software (`src_cpp/engine.cpp`) compila e renderiza 9:16.
- [x] Roteiro original modo contingencia (sem roteiro do usuario): `src_py/script_main.py`.
- [x] TTS espeak-ng pt-BR f2 (fallback; voz neural pt-BR nao obtida - ver build_install.log).
- [x] Audio: narracao + cama Am-F-C-G + SFX; mini loop com crossfade circular (seam=0).
- [x] Cenas (18 subcenas) + legendas zona segura 64%-74%.
- [x] Gate de amostra 3-5s: interno 720x1280 (0,201 s/q) vs 1080 (0,419>480s).
- [x] Renders: out/video_principal.mp4 (49,30s) e out/mini_filme_20s_loop.mp4 (20,00s/600q).
- [x] Gauntlet rodada 2: APROVADO (27/27 PASS) -> out/audit_report.txt.
- [x] Contact sheets em out/.
