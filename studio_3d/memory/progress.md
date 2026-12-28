# PROGRESSO

- 2026-12-28 — Estrutura `studio_3d/` criada (spec/memory/src_cpp/src_py/out/assets/work).
  Sondagem inicial: g++ OK, python3 OK; ffmpeg/ffprobe/numpy/Pillow/TTS/fontes baixadas
  em andamento (3 processos: apt, pip, downloads GitHub — ver build_install.log).
- Decisão: modo de contingência (sem roteiro do usuário) declarado em spec/spec.md.
- [medida da amostra / render / gauntlet: preencher durante a execução]

## 2026-12-28 - ENTREGA CONCLUIDA (branch arena/7a80de94-safa)
- out/video_principal.mp4: 23.209.665 B, 49,30 s, 1479 quadros, h264 1080x1920 30fps yuv420p + AAC 48kHz.
- out/mini_filme_20s_loop.mp4: 13.672.208 B, 20,00 s, 600 quadros exatos, loop fechado (MAE f599xf0=2,709).
- Gauntlet (src_py/audit.py) rodada 2: APROVADO 27/27 PASS -> out/audit_report.txt (AUDIT_RC=0).
- Correcoes da rodada 1: (a) bug engine t=0 caia na ultima cena (lookup sem clamp) -> frame 0
  era o entardecer final; corrigido com clamp, principal re-renderizado (MAE 1,51 vs esperado);
  (b) seam de audio: brisa periodica FFT + crossfade com continuacao + micro-correcao y[-1]==y[0]
  (salto=0,0000 no master wav; AAC adiciona priming/padding fora do conteudo);
  (c) audit: extracao frame-exata por select (seek -ss impreciso neste ffmpeg).
- Degradacoes declaradas: voz espeak-ng (sem neural pt-BR acessivel), interno 720x1280 upscaled p/ 1080x1920.
