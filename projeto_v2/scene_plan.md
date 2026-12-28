# SCENE PLAN — `final_10s_v2.mp4` (mini-filme 9:16, CPU-only)

Correção integral do take v1 (moto-caixa, cabeça-esfera, luz estourada, asfalto chapado,
partículas coladas, edição estática). Entrega: 1080x1920, 24 fps, 240 quadros, 10,000 s, loop.

## 0. Motor escolhido (regra de bloqueio)

Sondagem real do ambiente, nesta ordem:

| Caminho exigido | Verificação | Resultado |
|---|---|---|
| (1) Blender 4.x CPU + OIDN | `which blender` vazio; `apt` bloqueado (deb.debian.org inacessível); blender.org fora da allowlist | **INVIÁVEL** |
| (2) Three.js/WebGL2 + headless Chromium/SwiftShader | sem `chromium`/`google-chrome`; sem `libGL`/`libEGL`/`libOSMesa` no sistema; Chromium não instalável (apt e CDN bloqueados) | **INVIÁVEL** |
| (3) Python/moderngl **ou raymarching/SDF em CPU** | `moderngl` até instala (PyPI) mas **não há contexto GL**: `libGL/libEGL/OSMesa` ausentes; nenhum driver | GL **inviável** → resta SDF/CPU |
| **(3b) adotado: rasterizador em CPU com G-buffer** | numpy 2.4.6 | **USADO** |

Adotado: **pipeline 3D completo em CPU (numpy)** — geometria tessellada a partir de SDFs
(superelipsoides/cápsulas/toros/lathes com *smooth-union*), rasterização com **z-buffer e
G-buffer**, sombreamento **PBR (GGX + IBL)** numa passada, e pós-processamento com
tonemap filmico. Nada de matplotlib, nada de caixas chapadas.

Benchmark que dimensionou a cena: **60 µs/triângulo** (medido), logo ~3.000 triângulos
visíveis ≈ 180 ms/quadro de raster — compatível com o orçamento.

## 1. Os 5 planos (cortes rítmicos ≤ 2,4 s; soma 10,0 s)

| Plano | Janela | Duração | Câmera | Ação | Áudio |
|---|---|---|---|---|---|
| **P1** | 0,00–2,00 | 2,00 s | 3/4 frontal **baixa** (0,22 m), 30° do eixo, dolly-in lento | close na **roda dianteira** (pneu sulcado, disco de freio) + **farol** com facho volumétrico cortando chuva fina; roda girando | voz 1 + chuva + motor em marcha lenta |
| **P2** | 2,00–4,00 | 2,00 s | **lateral** em tracking (paralaxe real), altura 0,55 m | moto **inclinando** 0°→38°; asfalto molhado com **reflexos alongados** de postes e neon; suspensão começando a comprimir | voz 2 + giro subindo + chuva |
| **P3** | 4,00–6,20 | 2,20 s | **rasante** (0,12 m) no ponto de derrapagem, levemente atrás | carenagem raspando: **faíscas físicas** com rebatimento laranja no asfalto e nas poças; suspensão no fundo do curso; inclinação 38°→62° | voz 3 + atrito/raspagem + faíscas |
| **P4** | 6,20–8,20 | 2,00 s | contra-plongée no capacete, 1,1 m, órbita curta | **impacto controlado**: viseira + queixeira + alça em evidência, flash contido, **shake amortecido** (decaimento exponencial) | voz 4 + impacto grave + metal |
| **P5** | 8,20–10,00 | 1,80 s | **chicote** de retorno com zoom-out rápido que **casa com P1** (mesma pose, mesma lente, mesma cor) | moto volta à vertical; último quadro = **quadro 0** | voz 5 + whoosh + chuva |

Cortes em 2,00 / 4,00 / 6,20 / 8,20 s → **nenhum plano estático acima de 2,4 s**, e todo
plano tem deslocamento de câmera próprio (nenhum tripé parado).

### Casamento de loop (P5 → P1)
O estado do mundo em t=10,000 é **idêntico** ao de t=0:
- câmera: mesma posição/alvo/fov/roll (P5 termina exatamente na pose inicial de P1);
- moto: vertical, mesmo `z`, inclinação 0, suspensão em repouso;
- **roda**: `θ(t)` gira 2π·k por loop (k inteiro) → ranhuras caem no mesmo lugar;
- chuva: queda total em 10 s = múltiplo inteiro da altura da caixa → periódica;
- grade de cor: mesmo *grade* por plano, e P1/P5 compartilham o mesmo LUT.

## 2. Modelagem (nada de primitiva nua)

Toda peça nasce de SDF e é tesselada com **raio de bevel** explícito; nada tem aresta viva.

- **Moto** (~1.500 tris): chassi, bloco de motor, tanque com **curvatura** (superelipsoide
  e=0,35), carenagem, rabeta, banco, garfo telescópico (2 tubos + mesas), guidão + manetes +
  punhos, retrovisores, **pneus com sulcos** (toro com modulação radial), **aro + disco de
  freio perfurado**, escapamento (tubo + silencioso), pedaleiras, suspensão traseira.
- **Piloto** (~800 tris): tronco e ombros articulados, braços e **luvas no guidão**,
  pernas/botas nas pedaleiras, jaqueta com gola.
- **Capacete** (~450 tris): **lathe de perfil** (não esfera) + **viseira escura curva**
  (banda de revolução, material vidro: roughness 0,05, clearcoat) + **queixeira** + ventilação
  + **alça** (tira fina) + aerofólio traseiro. Reflexo especular do ambiente na viseira.
- **Cidade** (~600 tris): avenida com **meio-fio + sarjeta + faixa de pedestres**, postes com
  luminária e braço, **guard-rail**, prédios com **recuos, sacadas e janelas irregulares**
  (shader de fachada com hash por janela — nunca grade repetitiva).

### Profundidade em 3 planos (obrigatório na auditoria)
- **Foreground** (0,2–3 m): roda, carenagem, guard-rail, respingo.
- **Midground** (4–25 m): postes, faixa de pedestres, sarjeta, outra moto estacionada.
- **Background** (30–160 m): prédios com recuos/sacadas, céu com gradiente e *glow* urbano.

## 3. Materiais e luz (PBR)

| Item | Albedo | Roughness | Metal | Extra |
|---|---|---|---|---|
| Pintura da moto | 0,42 0,05 0,05 | 0,28 | 0,0 | clearcoat |
| Tanque (verniz) | idem | 0,12 | 0,0 | reflexo nítido do neon |
| Carenagem | 0,10 0,11 0,13 | 0,45 | 0,0 | |
| Pneu | 0,030 | 0,85 | 0,0 | sulcos por normal |
| Aro / disco | 0,62 | 0,22 | 1,0 | aniso. leve |
| Viseira | 0,02 0,03 0,05 | 0,05 | 0,0 | Fresnel forte |
| Casco | 0,80 0,82 0,86 | 0,18 | 0,0 | specular alto |
| Asfalto molhado | 0,024–0,035 | 0,55 → **0,06 em poça** | 0,0 | normal por ruído |
| Pele/jaqueta | 0,07 0,08 0,11 | 0,60 | 0,0 | |

Luz: **céu noturno em gradiente** (zenite azul-noite → horizonte púrpura com *glow* urbano),
**preenchimento frio** (ciano, hemisférico, IBL), **rim light quente** (âmbar 45° atrás),
4 luminárias de sódio com queda 1/d², farol spot com **volumetria integrada por raio**,
neon magenta/ciano como fontes emissivas com rebatimento no asfalto.
**Glare contido**: bright-pass com limiar alto (1,0), raio curto e ganho 0,22 — nunca o
quadro inteiro estourado (v1 reprovava nisso).

## 4. Calibração CPU-only (Etapa 3)

Teste de **12 quadros em 540×960** medindo ms/quadro, com registro em
`projeto_v2/render_metrics.json`: resolução interna, passos de volumetria, raio de bloom,
contagem de triângulos, ms/quadro medido e projeção para 240 quadros. Critério: **240 × ms
≤ orçamento** (alvo ≤ 600 s). Se estourar: cortar primeiro triângulos de LOD distante,
depois a resolução da volumetria (1/4), por último a resolução interna — nunca o PBR.

## 5. Áudio (camadas)

Voz masculina pt-BR (prioridade `edge-tts` `pt-BR-AntonioNeural` → `pt-BR-FabioNeural`;
ver fallback em `fallback_log_v2.txt`) + **leito em 5 camadas**: chuva/vento, motor/giro
(segue a rotação), atrito de derrapagem (P3), impacto grave + metal (P4), whoosh nos cortes.
**Ducking automático** por envelope da voz (−6 dB no leito sob a fala). Alvo −15 LUFS, pico ≤ −1.
Narração ≤ 9,6 s, ≤ 2 palavras/s.

## 6. Legendas e loop

Legendas dinâmicas de **2 a 4 palavras**, sans bold, contorno 8 px + sombra, dentro da zona
segura (topo ≥ 15%, base ≤ 72%, laterais ≥ 8%), recortadas por plano.
Loop: MAE(239,0) medido no arquivo final; **limite 14**; se passar, ajustar ângulo/cor do P5
e remedir.

## 7. Critérios de reprovação automática (checados na auditoria)

1. geometria primitiva nua / bloom estourado → auditoria mede % de pixels em clipe e
   verifica bevel (razão aresta/área nos vértices) e o histograma de luminância;
2. sem profundidade urbana (foreground/midground/background) → verificação por camadas de
   profundidade do z-buffer;
3. fala-corte fora de sincronia, áudio sem camadas, MAE de loop > 14;
4. duração/resolução/fps fora de 10,0 s ± 0,1 / 1080×1920 / 24 fps.
