# SPEC — Estúdio autônomo de animação 3D por código (TikTok 9:16)

## Modo de operação
- **Nenhum roteiro do usuário foi fornecido** nesta sessão → **MODO DE CONTINGÊNCIA**
  declarado: o roteiro do vídeo principal é original, criado pelo estúdio
  (tabela de cenas em `src_py/script_main.py` e no relatório final).
- Mini filme de 20 s em loop: história original, sem pedir roteiro ao usuário.

## Formatos de saída (obrigatórios)
| Item | Valor |
|---|---|
| Resolução final | 1080x1920 (9:16 vertical) |
| FPS | 30 |
| Vídeo | H.264, yuv420p, crf ~17, preset fast |
| Áudio | AAC 48 kHz, pico <= −1,0 dBFS |
| Vídeo principal | `out/video_principal.mp4` (~40–45 s, ritmo 145–165 wpm PT) |
| Mini filme loop | `out/mini_filme_20s_loop.mp4` (exatos 20,0 s / 600 quadros) |
| Grades | `out/contact_sheet.jpg`, `out/loop_contact_sheet.jpg` |

## Motor 3D (C++, `src_cpp/`)
- Rasterizador software: malhas com normais, z-buffer, clipping frustum completo.
- Materiais: cor base (procedural por vértice/textura), especular Blinn-Phong,
  emissivo; iluminação de 3 pontos (chave, preenchimento, rim) + fog de profundidade.
- Sombras: shadow map da luz-chave (PCF 3x3) sobre o cenário.
- Câmera: keyframes com interpolação suave (smoothstep/Catmull-Rom), cortes a cada
  1,5–3,5 s no vídeo principal; órbita circular fechada no loop.
- Saída: frames RGB crus via stdout → pipe para FFmpeg (sem PNGs gigantes em disco).

## Áudio
- Narração: TTS neural local (Piper ONNX, voz pt-BR) — tentativas HF/GitHub/apt
  registradas no log; fallback degradado somente se todas falharem.
- Música/SFX: síntese procedural (numpy): pad ambiente + blips/whoosh, mixado e
  limitado a −1 dB. No loop: padrão periódico + crossfade de 0,25 s na emenda.

## Legendas
PNGs transparentes (Pillow, Lilita One/Montserrat) sobrepostos com FFmpeg
(`enable='between(t,a,b)'`), centradas em X, baseline na zona segura (Y ~62–74%).
