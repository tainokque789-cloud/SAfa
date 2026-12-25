# Spec — Vídeo TikTok vertical Stickman 3D (1080x1920, 30 fps)

## Entrada
| Campo | Valor vigente |
|---|---|
| ROTEIRO | `scenes/script.txt` (padrão demonstrativo pt-BR, 24 s — o campo do pedido veio `[PREENCHER]`, substituível sem mudar código) |
| DURAÇÃO ALVO | 24 s (720 frames @ 30 fps) |
| CENÁRIO 3D | Salão imperial / palácio em camadas (inspirado nas referências da raiz, geometria procedural própria) |
| ÁUDIO / VOZ | Narração TTS neural pt-BR (cadeia A→B→C) + fallback D procedural (música+SFX). Legendas queimadas sempre. |

## Critérios de aceitação
| ID | Critério | Verificação |
|---|---|---|
| AC-1 | Formato 9:16 exato: 1080x1920 px | `ffmpeg -i output/final_tiktok.mp4` → `1080x1920 [SAR 1:1 DAR 9:16]` |
| AC-2 | 30 fps constantes, H.264 yuv420p + AAC, duração 24,0 s ±0,5 s | `ffmpeg -i` streams + contagem de frames |
| AC-3 | Áudio: peak ≤ −1,0 dB, sem clipping, trilha AAC presente | `audit/audio_check.txt` (ffmpeg `volumedetect` + `astats`) |
| AC-4 | Safe zones TikTok: nenhuma legenda/HUD no topo 150px, base 320px ou direita 140px | Legendas centradas em y∈[500,1500]; `audit/contact_sheet.jpg` inspeção |
| AC-5 | Gancho ≤3,0 s: payoff-first, número específico não-redondo, sem saudação; re-gancho entre 10–15 s; ritmo ≈160 WPM (2,76–3,4 WPS no gancho) | `scenes/skeleton.json` (WPM calculado) + contact sheet |
| AC-6 | Stickmans 3D articulados, pés ancorados no chão (y=0 do mundo), sem flutuação/clipping visível; cenário em 3 camadas (fundo/palco/primeiro plano) | Contact sheet 24–36 frames + teste de pés em `scripts/audit.py` (projeção y) |
| AC-7 | Auditoria completa: `audit/contact_sheet.jpg` (24–36 frames via ffmpeg), `audit/audio_check.txt`, checagem de frames congelados, `audit/critic.json` com 8 notas + `maior_lacuna` + `acao_corretiva_minima` | Existência + conteúdo dos arquivos |
| AC-8 | Loop infinito: frame final ≈ frame 0 (mesma câmera/pose) e última frase religa à primeira; cena ≤3 correções (catraca) | Diff frame0×frame719 em `audit/audio_check.txt` seção loop |

## Fora de escopo desta rodada
- Narração neural PASS se A/B/C falharem (ver constitution §3) — fica lacuna registrada do Crítico.
- Blender/Three.js nativos, caso os binários não existam no sandbox CPU-only (cadeia documentada).
