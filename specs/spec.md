# SPEC — MODO_TESTE_10S (prova de pipeline)

## Parâmetros numéricos exatos
- Resolução: **1080×1920** (9:16 vertical), render interno **2× supersample (2160×3840)** → resolve box-filter 2×2.
- FPS: **30**; duração alvo: **10.0 s = 300 frames** (MODO_TESTE_10S).
- Vídeo: H.264 **libx264**, `yuv420p`, `crf 20`, `preset veryfast`, `-movflags +faststart`, profile high.
- Áudio: **AAC 48 000 Hz, estéreo**, loudness alvo **−14 LUFS**, true peak **≤ −1.0 dBFS**.
- Motor 3D: rasterizador próprio por software em C (perspectiva, z-buffer, shadow map 1536², PBR-ish, bloom) — ver `REPORT.md` §desvio.
- Narração: **ausente por regra do MODO_TESTE_10S** (TTS neural indisponível no host — log bruto em `state/install_log.txt`); trilha = SFX procedurais.

## Lista de cenas (5 planos, 4 cortes reais)
| t_ini | t_fim | câmera | ação stickman | expressão | legenda_tela (y) | sfx |
|---|---|---|---|---|---|---|
| 0.00 | 2.00 | whip pan + dolly-in frontal, 47° | azul faz *anticipation* (0.30 s), salta na direção da câmera, pousa com squash & stretch no 0.74 s + anel de impacto | foco → empolgação → choque | `3D REAL FEITO / SÓ NA CPU` (y=1160) | reverse whoosh, step, impact bass, chime |
| 2.00 | 4.50 | plano médio lateral, 44°, push-in lento | laranja entra andando da direita; os dois gesticulam e trocam orbe energético (arco + partículas) em 3.05–3.85 s | confiante → empolgação | `EXPRESSÕES E CENÁRIO / DETALHADO NA CPU` (y=1215) | whip cut, pop, 3 passos, whoosh, chime |
| 4.50 | 6.30 | contraplongée em órbita (y=0.42→0.62, r=3.45→3.05, 53°) | azul em pose heroica (braço alto, sobrancelha arqueada); laranja comemora com salto duplo (5.25 s e 5.85 s) | heroico / empolgação | `ZERO GPU • ZERO ERRO / 3D EM TEMPO REAL` (y=330) | riser, hit, 2 whoosh + 2 impacts |
| 6.30 | 7.50 | close-up 3/4 heroico, 40°, drift lateral | peso no quadril, tronco abre, sobrancelha arqueada e sorriso confiante | confiança | (mesma legenda do plano 3) | hit grave, shimmer |
| 7.50 | 10.00 | frontal amplo → dolly-in que termina **idêntico ao frame 0** (loop) | dois stickmans acenam; azul recolhe para a pose de *anticipation* do frame 0 em 9.2→10.0 s | alegre → foco | `PRONTO PRO SEU / ROTEIRO AGORA` (y=1305) | pop, reverse whoosh, sparkle |

## Regras visuais verificáveis
- Legendas: fonte sans-serif bold, contorno preto grosso + placa translúcida, centro em x=540, `y ∈ [330, 1305]` (dentro de 250–1450), largura ≤ 880 px (margem ≥ 100 px).
- Cenário: ≥ 12 objetos 3D distintos (piso modular, base, 6 pilares + 18 anéis neon, 15 torres, janelas emissivas, 5 tubos neon, 4 barras verticais, 2 postes, 4 caixotes, painel holográfico, corrimão, banco, 2 drones, orbe, partículas, cartão de céu, faixa de horizonte).
- Loop: câmera e pose em 10.0 s == frame 0.0 s.
