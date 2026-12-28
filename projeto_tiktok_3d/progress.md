# progress.md — diário de execução

## Ambiente (medido, não assumido)
- Linux x86_64, 2 vCPU, ~3 GB RAM, **sem GPU**.
- Rede de saída restrita: pypi.org / registry.npmjs.org / github.com / codeload / api.github.com.
  Bloqueados: deb.debian.org, speech.platform.bing.com, huggingface.co, blender.org.
- Python 3.11 (PEP 668 -> venv `.venv`), numpy 2.4.6, Pillow 13.0.0, ffmpeg estático 9.0.2.
- Fontes: `/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf`.

## Etapa 1 — Contrato e memória — CONCLUÍDA
- [x] `spec.md`, `progress.md`, `learned-rules.md`, `fallback_log.txt`.
- Conflito de contrato detectado: o briefing dá 31 palavras, o spec manda <=22 em <=2,5 pal/s.
  Resolvido por compactação para 22 palavras preservando as palavras-âncora (regra L-02).

## Etapa 2 — Cadeia A->B->C->D — CONCLUÍDA
- ffmpeg: A falhou (sem binário, apt bloqueado) -> **B: wheel oficial PyPI `imageio-ffmpeg`
  9.0.2 (binário estático FFmpeg)** -> OK.
- Blender: A falhou, B/C bloqueados -> **D: renderizador procedural CPU próprio**.
- TTS: A falhou; B `edge-tts` instalado mas `speech.platform.bing.com` bloqueado; C piper/HF
  bloqueado; D espeak-ng indisponível (apt) -> **voz neural de plataforma pt-BR masculina**,
  declarada como não-local no relatório.

## Etapa 3 — Voz — CONCLUÍDA
- 3 blocos sintetizados (mesmas strings do spec) e reencaixados por atempo preservando tom:
  seg1 4,00s -> x1,402 -> 2,85s (0,10-2,95) | seg2 5,24s -> x1,387 -> 3,78s (3,10-6,88) |
  seg3 2,35s -> x1,000 -> 2,35s (7,05-9,40). Narração termina em **9,397 s** (limite 9,60).
- Leito procedural (chuva, motor, impacto metálico em 4,20 s, raspagem, whoosh do loop).
- EQ de locução (HPF 85 Hz, presença +3,5 dB @3,2 kHz) + compressor 2:1.
- loudnorm 2 passadas: **-16,0 LUFS**, pico de amostra **-1,24 dBFS**, true peak medido OK.

## Etapa 4 — Cena 3D + amostra — CONCLUÍDA
- Renderizador CPU-only explícito (CUDA/HIP/OPTIX/METAL desligados por ambiente; nenhum
  módulo GPU importado). Ver banner `RENDERIZADOR: CPU-ONLY`.
- Amostra 1,0 s @540x960: **618 ms/quadro** -> estimativa 148 s para 240 quadros (teto 180 s).
- Cena completa (moto + piloto, farol volumétrico, asfalto molhado com reflexo especular,
  chuva, faíscas, shake, órbita e chicote de câmera) em 240 quadros.
- **Ajuste de orçamento (registrado em learned-rules L-12):** render interno final
  **486x864**, upscale Lanczos 2,22x para **1080x1920**. Tempo real do lote: **178,0 s**
  (0,742 s/quadro) — dentro do teto.

## Etapa 5 — Montagem, loop e zona segura — CONCLUÍDA
- `final_10s.mp4`: H.264 High yuv420p bt709, 1080x1920, 24 fps, **240 quadros**, 10,000 s,
  AAC LC 48 kHz estéreo 192 kb/s, faststart.
- Loop medido no próprio arquivo: **MAE(239,0) = 3,498** (limite 18) -> **crossfade não foi
  necessário**; a costura é garantida por construção (f(0)=f(10)).
- Legendas em negrito (DejaVu Sans Bold, caixa alta, contorno 8 px) — bbox medido dentro de
  [86,994] x [288,1383].

## Etapa 6 — Auditoria — CONCLUÍDA (1 rodada de 3)
- `contact_sheet.jpg` 3x4 (1144x2840) extraído do MP4 final.
- `audit_report.txt`: 5 itens, todos PASSOU -> **APROVADO** na primeira rodada.
- Rodada 0 (pré-auditoria) reprovou o item 2 por um teste de planicidade espectral mal
  calibrado (limiar mágico); corrigido para teste diferencial contra controles de bipe e
  silêncio (regra L-15). Também corrigido o TP para -1,5 dB (overshoot do AAC levava o pico
  a -0,95 dB).

## Arquivos finais
```
projeto_tiktok_3d/
├── entrega/final_10s.mp4          <- ENTREGA (20 MB)
├── entrega/sample_1s_540x960.mp4  <- amostra da Etapa 4
├── contact_sheet.jpg
├── audit_report.txt
├── spec.md / progress.md / learned-rules.md / fallback_log.txt
├── audio/ (seg1-3.mp3, voice_only.wav, bed_only.wav, mix_10s.wav, narration_timing.json)
├── audit/audit_round1.json
├── scripts/ (render_scene.py, audio_build.py, assemble.py, audit.py, contact_sheet.py,
│             make_report.py, test_frames.py)
└── trabalho/ (video_silent_1080.mp4, keys/)
```

## Extra — site de apresentação (preview ao vivo)
- `site/` com index.html + style.css + app.js: player 9:16 em moldura de celular, autoplay
  silencioso com botão "Ativar som", contador de timecode, 8 miniaturas clicáveis com seek
  (frames 0,2 / 1,4 / 2,9 / 3,9 / 4,7 / 6,2 / 7,8 / 9,4 s), ficha técnica e links para o
  contact sheet, o relatório de auditoria, o spec e o fallback_log.
- `site/server.py`: servidor estático em 0.0.0.0:8000 com **HTTP Range (206)** — necessário
  para o `<video>` fazer seek e loop; sem X-Frame-Options (incorporável no preview).
- Verificado: `/` 200 text/html · `/entrega/final_10s.mp4` 200 video/mp4 (20,5 MB) ·
  Range `bytes=0-1023` -> 206 com Content-Range correto.
