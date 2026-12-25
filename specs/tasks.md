# Tasks

- [x] T1 SDD: constitution/spec/plan/tasks + AC-1..AC-8
- [x] T2 Memory Bank inicial (activeContext/progress/learned-rules)
- [x] T3 Esqueleto `scenes/skeleton.json` + `scenes/script.txt` (WPM, gancho, re-gancho, loop)
- [x] T4 Cadeia TTS A→B→C→D com log (`scripts/tts_chain.sh`, `work/tts_log.txt`) — resultado D (A sem chave, B sem rede p/ speech.platform.bing.com, C SSL p/ huggingface.co)
- [x] T5 Cadeia Render A→B→C→D com log (`scripts/check_render_chain.sh`, `work/render_log.txt`) — resultado D (A/B/C indisponíveis na sandbox)
- [x] T6 Renderer procedural `scripts/stickman3d.py` + `scene_01..04.py` (Método D, 720 frames em 129s)
- [x] T7 Áudio procedural/música+SFX com peak ≤ −1,0 dB (`scripts/make_audio.py`, peak wav −1,5 dB)
- [x] T8 Concat/render → `output/final_tiktok.mp4` (1080x1920, 30fps, H.264/AAC, 24,00s, 720 frames)
- [x] T9 Auditoria: `audit/contact_sheet.jpg` (30 frames), `audit/audio_check.txt` (peak −1,8 dB, freeze=0, loop MAD comp 1,00/255)
- [x] T10 Gauntlet: `audit/critic.json` (8 notas, média 7,50) + 3 rodadas visuais + 1 correção anti-freeze (cena 4) — catraca respeitada
- [x] T11 Poda de contexto no Memory Bank + entrega final com log de fallbacks

## Rodada 2 — 3D detalhado c/ iluminação
- [x] T12 Engine 3D CPU (numba): malhas primitivas, lathe do jarro, texturas procedurais, rasterizador z-buffer + luz 3 pontos/pontuais
- [x] T13 Re-render 720f v2 (1077s em 4 blocos) + re-encode CRF21 (16 MB) + re-auditoria (freeze=0, peak -1,8 dB, loop MAD comp 8,60=flicker)
- [x] T14 Atualizar site (`index.html`) com o novo visual e commit/push
