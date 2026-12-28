# SKILL — Animação 3D por código: "O Portal"

Vídeo vertical 9:16 · 1080×1920 · 24 fps · 10,0 s · H.264 + AAC · sem locução.
Pipeline 100% code-driven: **Three.js (WebGL2) headless em Chromium/SwiftShader → PNG frames → FFmpeg**.
Nenhum asset binário externo: geometria, texturas, céu, partículas e áudio são gerados por código.

---

## 1. Arquitetura de execução

```
scripts/render.mjs      orquestrador (HTTP server + puppeteer + captura de frames)
scene/world.js          construtor do mundo (luz, materiais, cenário, portal, AC, partículas)
scene/character.js      rig do stickman 3D articulado + biblioteca de poses/expressões
scene/shots.js          shot list: câmera, tempos, ações e legendas por plano
scene/post.js           bloom / vignette / grain / tonemap (passes próprios, baratos)
scene/index.js          loop determinístico: renderAt(t) — sem requestAnimationFrame
scripts/audio.mjs       síntese da trilha (128 BPM) + SFX + mix + loudnorm
scripts/encode.mjs      ffmpeg (libx264 yuv420p + aac) e contact sheet
scripts/nss-stubs.mjs   gera libnspr4/libnss3/libnssutil3 "stub" (ambiente sem NSS)
```

Determinismo: nenhum `Math.random()` no render — PRNG com semente fixa (`mulberry32`),
tempo absoluto `t = frame / 24`, um frame por chamada. O mesmo `t` gera sempre o mesmo pixel,
o que permite refazer um plano sem re-renderizar o filme.

## 2. Personagem — stickman 3D articulado

Hierarquia (Object3D + rotações por keyframe):

```
root → hips ─┬─ spine → chest(→ faixa #FF3B5C) → neck → head
             │        └─ shoulderL/R → upperArm → elbow → forearm → hand(3 dedos)
             └─ thighL/R → knee → shin → ankle → foot
```

* **Membros**: cilindros finos (raio 0,022 m) em `#E8EDF7`, segmentados nos pontos de junta.
* **Juntas**: esferas visíveis (r 0,042 m) em `#00E5FF` — ombro, cotovelo, quadril, joelho,
  tornozelo, pescoço. Emissão baixa (0,35) para ler como material, não como lâmpada.
* **Tronco**: cilindro achatado (0,75× em Z) — fino, sem volume de manequim.
* **Cabeça**: elipsoide grande (0,30 m de altura ≈ 1/4 da altura de 1,18 m), levemente oval.
* **Rosto**: 2 olhos brancos + pupila escura (esferas + disco), 2 sobrancelhas finas
  (box 0,055×0,008 m, rotacionáveis), boca curva (torus arc escalável) + variante "boca aberta"
  (elipsoide escuro) para choque.
* **Expressões** (blend por peso 0–1, nunca corte seco):
  * *choque*: pálpebra 0 (olho 100 %), sobrancelhas altas e arqueadas, boca aberta (elipsoide).
  * *tensão*: sobrancelhas inclinadas 22°, olho 65 %, boca reta/descida.
  * *alívio*: sobrancelhas neutras, olho 55 %, boca em arco para cima.
* **Acessório**: faixa fina `#FF3B5C` (~0,05 m) no peito.
* Proibido: manequim cinza, cápsula lisa, corpo volumoso, rosto vazio — checado no lookdev.

## 3. Cenário

* **Calçada**: laje de concreto 30×30 m com textura procedural (placas 1,2 m, juntas em
  relevo por normal map + grão). Reflexo úmido = `roughnessMap` (poças) + `envMap` +
  *espelhos falsos*: cópias verticais invertidas e aditivas do portal, janelas e postes,
  atenuadas pela opacidade da calçada. Custo quase zero, leitura correta de piso molhado.
* **Fachadas**: 3 quarteirões em caixas escuras (`#0B1020`/`#1A1F36`) com janelas em
  textura emissiva procedural — parte acesa `#FFB703`, parte apagada; molduras e beirais.
* **Postes**: 4 postes à direita, braço curto, bulbo quente + glow sprite + halo de chão.
* **Fios**: `CatmullRomCurve3` + `TubeGeometry` finos entre postes (leve catenária).
* **Portal**: anel vertical `torus` Ø 2,2 m em `#00E5FF` (emissivo pulsante), disco interno
  com shader de redemoinho aditivo, halo, partículas orbitando (300 pts) e luz de recorte
  que ilumina o rosto no plano 1. Centro a 1,6 m, base livre ~0,5 m do chão.
* **Ar-condicionado**: caixa metálica cinza (roughness 0,25 / metallic 0,85) com grade
  procedural, queda da janela do 2º andar (~6,4 m), impacto em 6,2 s, quique de 0,34 m.
  Faíscas `#FFB703` (streaks aditivos) + poeira (sprites suaves) no impacto.
* **Atmosfera**: `FogExp2` `#0B1020`; 3 camadas de partículas (frente 0,4 m / meio 2,5 m /
  fundo 8 m) com tamanhos e velocidades diferentes — profundidade em camadas.
* **Materiais**: roughness 0,35 · metallic 0,15 · IOR 1,45 (base do padrão);
  calçada 0,18–0,6 (mapa de poças); metal do AC 0,22–0,3 com brilho.

## 4. Luz

| luz | tipo | temp | posição | intensidade |
|---|---|---|---|---|
| key | SpotLight | 5600 K (`#FFF4E2`) | lateral direita, 4 m, ângulo 40°, sombra 1024² | 55 |
| rim | DirectionalLight | 6500 K (`#DCEBFF`) | atrás/esquerda, contra o personagem | 2,6 |
| portal | PointLight | `#00E5FF` | centro do anel | 18 (pulsante) |
| ambiente | HemisphereLight | `#1A1F36`/`#0B1020` | — | 0,35 |

Contraste alto, sombras definidas (1 shadow map só, 1024², `PCFSoft`), recorte ciano separando
o stickman do fundo. Tonemap ACES filmic (`exposure ≈ 1,05`) + vignette + grão fino de filme.

## 5. Câmera (35 mm, sensor 36 mm na vertical → FOV vertical 54,4°)

| plano | t | lente/dist (m) | movimento | ação |
|---|---|---|---|---|
| 1 | 0,0–2,0 | close 1,2 m, altura 1,32 m | dolly-in 1,28→1,12 m, ease-out | stickman 1 olha para cima, choque, portal reflete no rosto |
| 2 | 2,0–5,0 | plano médio 2,4 m, altura 1,05 m | orbit 30° em torno da queda | AC cai, faíscas/poeira, stickman 2 recua |
| 3 | 5,0–8,0 | plano aberto 4,0 m, altura 0,95 m | pan lateral rápido 3,4 m/s | desvio de stickman 1, impacto e quique do AC |
| 4 | 8,0–9,25 / 9,25–10,0 | médio 2,4 m → corte para 1,9 m | estático (2 enquadramentos) | portal colapsa, corte seco ao escuro, olhar para a câmera |

Sem zoom digital: todo movimento é translação/orbitação física da câmera.
Nenhum enquadramento se repete entre planos.

## 6. Texto na tela

Overlay HTML (DOM) capturado junto ao frame: sans-serif 44 px, `#FFFFFF`, caixa
`#0B1020` a 60 %, raio 12 px, margem inferior 120 px, largura máx. 88 %, máx. 2 linhas,
centralizado — nunca sobre o rosto (todos os planos têm rosto no terço superior).

| t | texto |
|---|---|
| 0,15–2,00 | O portal abriu! |
| 2,15–4,90 | Sem aviso |
| 5,15–7,90 | Quase pegou |
| 8,15–9,90 | Olha o rastro |

Nenhum outro texto no frame (sem CPU, demo, teste, engine, "feito por IA", sem créditos).

## 7. Áudio (instrumental, sem locução)

Síntese aditiva/subtrativa em JS, 48 kHz estéreo, 128 BPM (batida = 0,46875 s):

* **Trilha**: pad de 3 vozes (Am–F–C–G) com filtro passa-baixa abrindo devagar;
  arpejo synth 1/16 com delay; kick nos 1 e 3, caixa nos 2 e 4, hats 1/8; entrada suave (fade 0→1,2 s).
* **SFX** (timecodes): 0,0 whoosh + boom (impacto do portal); 2,05 whoosh de queda;
  4,9–6,2 assobio metálico descendente; 6,2 clang + impacto + cauda de metal + faíscas (fizz 0,5 s);
  5,15 whoosh de desvio; 8,0–9,2 pulso com subida (riser) e **corte seco** em 9,25 s;
  9,3–9,8 sub-bass residual e silêncio com sala (reverb curto).
* Master: `loudnorm` I=-14 LUFS, TP=-1,0 dB (limiter real), fade-out de 0,15 s no fim.
* Verificação: `astats` peak ≤ -1,0 dBFS e layout estéreo.

## 8. Render & entrega

* Módulo de captura: `page.screenshot` de um `<canvas>` 1080×1920 + overlay, sem escalonamento
  (deviceScaleFactor 1). Um PNG por frame, 240 frames, depois FFmpeg.
* Orçamento: ≤ 3,5 s/frame → ~14 min. Sem redução de resolução em nenhuma hipótese.
* `lookdev.png` (frame do plano 1) é entregue **antes** do render completo, para aprovação.
* `contact_sheet.jpg`: 4 quadros (t = 1,0 / 3,4 / 6,6 / 9,7 s) em grade 2×2 com legenda de plano.
* Verificação final documentada em `memory-bank/verify.md` (duração, planos, texto, áudio).
* Falha ⇒ `FAIL_REPORT.md` com o erro exato e parada imediata.

## 9. Critérios de aceite

1. 9,8 ≤ duração ≤ 10,2 s · 24 fps · 1080×1920 · H.264/yuv420p + AAC.
2. 4 planos distintos (câmera, distância e ação diferentes).
3. Stickman fino, juntas esféricas cianas, rosto com olhos/pupilas/sobrancelhas/boca expressiva.
4. Calçada molhada com juntas, fachadas com janelas acesas, postes, portal, AC caindo, partículas.
5. Exatamente 4 legendas, texto exato da shot list, nenhuma palavra proibida.
6. Áudio com trilha + SFX nos timecodes, pico ≤ -1,0 dB, ~-14 LUFS, sem locução.
