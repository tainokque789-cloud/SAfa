# SPEC — Mini-filme vertical "O capacete salvou" (TikTok)

## 1. Contrato técnico (inegociável)
| Item | Valor |
|---|---|
| Resolução | 1080 x 1920 (9:16) |
| FPS | 24 (CFR) |
| Duração | exatamente 10,000 s |
| Quadros | 240 (0..239) |
| Vídeo | H.264 High, yuv420p, bt709, faststart |
| Áudio | AAC LC 48 kHz, estéreo, -16 LUFS, true peak <= -1,0 dBTP |
| Narração | pt-BR masculina, duração <= 9,60 s |
| Loop | contínuo; MAE(quadro 239, quadro 0) <= 18 (escala 0-255) |
| Renderizador | 100% CPU (CUDA/HIP/OPTIX/METAL desativados por ausência de GPU) |

## 2. Storyboard / 3 cenas
### Cena 1 — GANCHO (0,000 - 3,000 s | quadros 0-71)
Urbano noturno, asfalto molhado. Câmera baixa à frente da moto em rastreio (dolly-in), farol varrendo o asfalto, chuva fina. Moto vertical, aproximando. Inclinação começa em 2,40 s.
### Cena 2 — TENSÃO (3,000 - 7,000 s | quadros 72-167)
Inclinação cresce 0° -> 48°, roda dianteira perde aderência no molhado, faíscas, impacto em 4,20 s com camera-shake, deslizamento. Rampa de slow-motion a partir de 5,60 s; freeze quase absoluto em 6,70 s com o capacete em destaque (glow quente).
### Cena 3 — VIRADA + GANCHO DE LOOP (7,000 - 10,000 s | quadros 168-239)
Whip-zoom out: a câmera "volta no tempo" para o enquadramento de abertura (a curva exata onde o erro começou), moto realinhada, mesma composição do quadro 0 -> emenda perfeita com o início.

## 3. Zona segura TikTok (sobre 1080x1920)
- Topo: 15% = 288 px -> conteúdo textual inicia em y >= 288
- Base: 28% = 537,6 px -> conteúdo textual termina em y <= 1382,4
- Laterais: 8% = 86,4 px -> x em [86,4 ; 993,6]
- Legendas são desenhadas centradas com bbox garantido dentro de [86,994] x [288,1383] e validadas por auditoria de pixels.

## 4. Roteiro pt-BR (limite duro: <= 22 palavras / <= 2,5 pal·s^-1)
Cálculo do limite: 2,5 pal/s x 10 s = 25 palavras; alvo contratual 22 palavras (2,2 pal/s).

| Bloco | Tempo | Texto | Palavras | pal/s |
|---|---|---|---|---|
| 1 | 0,00-3,00 | "Três segundos. Curva errada. Perder tudo." | 6 | 2,00 |
| 2 | 3,00-7,00 | "Asfalto molhado puxou a roda. Capacete bateu seco, segurou." | 9 | 2,25 |
| 3 | 7,00-10,00 | "Quer ver o quadro exato onde começou?" | 7 | 2,33 |
| **Total** | | | **22** | **2,20** |

### 4.1 Nota de conformidade (conflito de contrato)
O briefing traz 3 frases-tema que somam **31 palavras** (9 + 14 + 8 = 31), o que violaria
simultaneamente o teto de 22 palavras do spec.md e o teto de 2,5 pal/s (31/10 = 3,1 pal/s
no total; 9 pal/3 s = 3,0 pal/s no gancho). A intenção semântica e as palavras-âncora
("três segundos", "curva", "asfalto molhado", "roda", "capacete", "bateu seco", "segurou",
"quadro exato", "começou") foram preservadas em versão compactada de 22 palavras.
Decisão registrada em `learned-rules.md` (regra L-02).

## 5. Legendas (queimadas, negrito, caixa alta)
B1 "3 SEGUNDOS" (0,20-1,40) -> B1b "CURVA ERRADA" (1,50-2,90)
B2 "ASFALTO MOLHADO" (3,10-4,10) -> B2b "O CAPACETE SEGUROU" (4,40-6,90)
B3 "O QUADRO EXATO ONDE COMEÇOU" (7,20-9,60)
Contraste: preenchimento branco #FFFFFF, contorno preto 8 px, sombra 60% (legibilidade em fundo noturno).

## 6. Critérios de aprovação (auditoria estrita)
1. `final_10s.mp4` existe; duração 9,9-10,1 s; 1080x1920; 24 fps.
2. Áudio presente, RMS > -45 dBFS; narração verificável (não-bipe, não-silêncio).
3. MAE de loop <= 18.
4. Legendas sem corte nas bordas / dentro da zona segura.
5. `fallback_log.txt` completo (nível A-D por ferramenta).
