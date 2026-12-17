---
name: tiktok-stickman-sculta
description: >
  Produz mini-histórias verticais para TikTok a partir do roteiro do usuário,
  com personagens stickman estilizados (identidade visual fixa: roupa, cor,
  cabelo, acessórios, expression sheet) compostos sobre cenários 3D
  determinísticos construídos no Sculta, animados no Remotion com edição
  rítmica, legenda segura e narração que prende. Use quando o pedido for
  "transforma esse roteiro/história em vídeo", "faz um TikTok animado",
  "adaptar para Reels/Shorts", "cena 3D + personagem 2D", ou quando o usuário
  pedir continuação/variação de um episódio já produzido por esta skill.
license: MIT
---

# TikTok Stickman + Sculta — mini-histórias que prendem

Skill de produção **completa**: entra um roteiro (curto, informal, sem marcação
de tempo), sai um vídeo vertical de 15–45 s com stickmen expressivos dentro de
cenários 3D reais, verificado por provas determinísticas antes de qualquer
render final.

O que esta skill **garante** (e prova com comando, não com opinião):

| Garantia | Como é provada |
|---|---|
| Personagem não muda de roupa/cor/cabelo entre cenas | `cast.ts` é a única fonte de identidade; `audit-code.mjs` (A8) reprova ficha incompleta ou `characterId` fantasma |
| Pé do stickman no chão do cenário 3D | `calibrate.mjs` mede o render; `check-layout.mjs` (L1) reprova pé fora de `STAGE.floorY` |
| Oclusão correta atrás/à frente de objetos 3D | patches de oclusão recortados do próprio still; `check-layout.mjs` (L3) exige que a oclusão seja exercitada |
| Cenário 3D sólido e sem z-fighting | `sculta eval --strict --scene --critique` + `check-bbox.mjs` (G1–G6) |
| Legenda nunca invade a UI do TikTok | `CAPTION_BAND` + `SafeCaption` + audit (A6/A7) + layout (L5) |
| Animação é função pura do frame (sem flicker) | audit (A1) proíbe `Math.random`, `Date.now`, `useEffect`, timers |
| Nada foi "consertado" escondendo o erro | self-healing com teto de 3 ciclos + memória de falhas append-only |

---

## 1. Entrada: o roteiro do usuário

Aceite **qualquer** formato: parágrafo solto, lista de falas, áudio transcrito,
"era uma vez...". Não peça o roteiro de novo — extraia.

### 1.1 Extração obrigatória (vai para `spec.md`)

1. **Premissa em 1 frase** (o que muda do começo ao fim).
2. **Cast**: quem aparece, quantos, como são. Um personagem por `CharacterConfig`.
3. **Batidas**: gancho → desenvolvimento → virada → punchline → CTA.
4. **Tom**: engraçado, suspense, doce, debochado, "true crime" leve, motivacional.
5. **Duração alvo**: 15 s (5–6 beats), 30 s (9–11 beats) ou 45 s (13–16 beats).
6. **Objetos/cenários citados** → viram props/cenas Sculta.
7. **Falas literais** (se houver) → viram `narration` + `caption`.

### 1.2 Perguntas de clarificação (raras, curtas, com recomendação)

Pergunte **somente** se a ambiguidade muda a produção. Máximo 3 perguntas, cada
uma com opções e uma recomendada. Nunca bloqueie: assuma a recomendada, marque
`[ASSUMIDO]` no `spec.md` e siga. Exemplos:

| Ambiguidade | Pergunta | Opções (recomendada em 1º) |
|---|---|---|
| Nº de personagens | "Quantos personagens falam?" | **2 (dupla gera conflito rápido)** / 1 / 3+ |
| Final | "O final é punchline ou gancho para parte 2?" | **Punchline + CTA de parte 2** / final fechado / cliffhanger |
| Tom | "Que tom você quer?" | **Deboche leve** / suspense / fofo / caótico |
| Voz | "Narração em 3ª pessoa ou primeira?" | **3ª pessoa, presente** / 1ª pessoa / só diálogo |

Formato de saída da pergunta (uma linha cada, sem parágrafos):

```
1) Personagens: [2 recomendado] 2 / 1 / 3+
2) Final: [punchline + CTA] punchline / cliffhanger
Assumindo as recomendadas se você não responder — sigo produzindo.
```

---

## 2. Fluxo em 7 fases (SDD)

Cada fase tem **artefato de saída**. Estado vive no artefato, não na conversa —
é isso que torna a skill retomável e auditável.

### F0 — Intake (`spec.md`)
Rode o extrator de §1.1. Escreva `spec.md` (template:
`assets/templates/spec.md`) com premissa, cast com fichas completas, beat sheet
em linguagem natural, cenários, narração, critérios de aceite **testáveis**
(ex.: "pé de REX em z=0 em todos os beats", "legenda ≤ 2 linhas").

**Saída**: `spec.md` aprovado pelo usuário (ou `[ASSUMIDO]` marcado).

### F1 — Plano técnico (`plan.md`)
Arquitetura: quantas cenas Sculta, quais props, quais oclusores, mapa de câmera,
paleta, mapa de beats em frames, estratégia de áudio. Template:
`assets/templates/plan.md`. Inclua a **tabela de beats** (frame inicial/final,
narração, legenda, câmera, cenário) — ela vira `src/timing.ts` quase direto.

**Saída**: `plan.md` com a tabela de beats fechada.

### F2 — Tarefas (`tasks.md`)
Quebre em tarefas de ≤ 20 min, cada uma com **critério de verificação** e o
comando que prova. Template: `assets/templates/tasks.md`. Ordem canônica:
envelope → cena A → cena B → cast → timing → composição → áudio → provas.

**Saída**: `tasks.md` com checkboxes e comandos.

### F3 — Cenários 3D (Sculta)
Escreva `scenes/<cena>.sculta` respeitando o **envelope** (§3.1). Valide:

```bash
npm run sculta:scene -- scenes/<cena>.sculta --calibrate   # primeira cena
npm run sculta:scene -- scenes/<outra>.sculta
npm run check:bbox                                          # G2: manifold + envelope + apoios
```

**Saída**: `public/models/<cena>.glb`, `out/sculta/<cena>-{front,iso}.png`,
`out/sculta/<cena>-blueprint.svg`, `public/stills/<cena>-front.png` (alfa).

### F4 — Calibração e stills
```bash
npm run calibrate           # mede o rodapé neon -> src/scene-calibration.json
npm run key                 # alfa em public/stills
npm run calibrate -- --verify out/sculta/<cena>-front.png
```
**Saída**: calibração medida (nunca digitada à mão) + prova de que todas as
cenas têm o mesmo px/m.

### F5 — Personagens e timing
`src/characters/cast.ts` (fichas fixas) → `src/components/Stickman.tsx` (só lê a
ficha) → `src/timing.ts` (beats) → `src/scenes/ProofTest15s.tsx` (composição).
Regras de código em §4. **Saída**: `tsc --noEmit` limpo + `check:layout` limpo.

### F6 — Voz, SFX e mixagem
Narração por beat (`narration` + `emphasis`), SFX nos cues (`sfx`), trilha em
`public/audio/`. Duração da locução ≤ 85% do beat (senão corte palavras, nunca
acelere o áudio).

**Saída**: `public/audio/*` + cues conferidos contra o beat map.

### F7 — Provas e entrega
```bash
npm run browser         # garante Chrome p/ o Remotion (sem remotion.media)
npm run proof           # G0..G10 + determinismo (G7b) + áudio (G9) + vídeo (G8) — 15 s
npm run proof:cidade    # a mesma prova para o TikTok de 1 min (NaMinhaCidade)
npm run proof:cozinha   # horror de 70 s (CozinhaDoUrso) — o vídeo do urso
npm run site            # sobe o player do vídeo de entrega em :4173
npm run proof:cidade    # o mesmo, para a história de 1 minuto
```
Só entregue com `out/proof/report.md` = APROVADO. Entregue junto:
`out/video/proof.mp4` (ou o caminho do render final), 3 stills-chave, o
`spec.md`, e a lista do que foi `[ASSUMIDO]`.

---

## 3. Pipeline técnico

### 3.1 Envelope: o contrato que mantém 2D e 3D colados

Toda cena Sculta usa **o mesmo envelope** (`scenes/envelope.json`):

```
x ∈ [-5, 5]   y ∈ [-3.5, 3.5]   z ∈ [-0.4, 5]     (metros, Z-up)
```

E toda cena inclui:

* `chao` — chão com topo exatamente em **z = 0**;
* `parede` — parede de 5 m (define o topo do envelope);
* `rodape` — rodapé neon **em z = 0, com 10 m de largura, centrado** → é a
  **régua** que `calibrate.mjs` mede no render.

Por que o envelope é obrigatório: o renderer do Sculta **auto-enquadra** a cena.
Se um prop sair do envelope, o enquadramento muda, o px/m muda, e o stickman
passa a flutuar ou a deslizar. `check-bbox.mjs` (G2) reprova isso.

### 3.2 Sculta: o essencial validado

```sculta
# atribuição SEM dois-pontos; operadores com pipe
chao = box(10, 7, 0.4)
  | mat("chao", color=(0.09, 0.10, 0.15), roughness=0.95)
  | align_z0(-0.4)                 # base em z=-0.4 => topo em z=0

porta = box(1.1, 0.14, 2.2)
  | mat("porta", color=(0.56, 0.31, 0.16), roughness=0.55)
  | bevel(vertical, 0.02)
  | on(rodape)                     # apoia o que estiver embaixo
  | align(x, min, 0.0)
  | align(y, max, 3.0)
```

| Preciso | Escrevo |
|---|---|
| Caixa/cilindro/cone/esfera | `box(sx,sy,sz)` · `cyl(r,h)` · `cone(r0,r1,h)` · `sphere(r)` · `torus(R,r)` |
| Tubo em qualquer direção | `tube([(x,y,z),...], r=0.07)` |
| Apoiar em outra peça | `on(parte)` |
| Alinhar borda/centro | `align(x|y|z, min|center|max, valor)` |
| Giro em torno de **um eixo de mundo** | `rot(rx,ry,rz)` — **gira na origem**, ver gotcha ↓ |
| Repetir prop | `inst(proto, at=[(x,y,z),...], name="...")` |
| Peça temporária (não exporta) | nome com `_` na frente |

Gotchas que já custaram retrabalho (detalhe em `references/failure-memory.md`):

1. `rot()` gira **na origem do mundo**. Para abrir porta com dobradiça:
   construa na origem → `move` para o eixo → `rot` → `move` para o lugar.
2. `on(a)` deixa a peça **em cima** de `a`; para encostar na *face*, use `align`
   com o eixo certo (parede em y → `align(y, max, face_y)`).
3. Contato **flush** (encostar) ≠ **Intersecting** (atravessar). Atravessar
   gera z-fighting e sombra errada; `--critique` lista os dois. Encaixes
   intencionais vão em `allowedIntersections` (envelope.json).
4. `--scene` é obrigatório no CLI: sem ele o Sculta exporta **só a última parte**.
5. `text3d` sai fragmentado nos previews → não use para letreiro; texto é no
   Remotion (`SafeCaption`/título).
6. Ordem de export: `.glb` é **Y-up em metros** (conversão automática do Z-up).

### 3.3 Calibração (nunca digite px/m à mão)

```bash
npm run calibrate
# [calibrate] rodapé: 1760px / 10m -> 176.00 px/m
# [calibrate] contraprova: espessura 20px (esperado 21.1px, erro 5.3%)
# [calibrate] origem do mundo: (1024, 1439) px
```

Saída: `src/scene-calibration.json` (`scale`, `originX`, `originY`, `blankBox`).
`blankBox` é o retângulo do envelope em px da imagem — é o que o `key-still`
usa para cortar a etiqueta "FRONT" do renderer e manter fundo transparente.

Contraprova embutida: a espessura do rodapé (0,12 m) precisa fechar com
`0,12 × scale`. Se não fechar, **nada é escrito** (exit 1) — não há fallback.

### 3.4 Mapeamento mundo → frame (`tokens.ts`)

```ts
STAGE = {ppm: 280, centerX: 0, floorY: 1250}

worldToFrame(x, z)  // {x: 540 + x*280, y: 1250 - z*280}
stageImageRect(cal) // k = ppm / cal.scale; posiciona o still
```

`ppm = 280` ⇒ stickman de 1,75 m = **490 px** (25% do frame: plano médio com
cenário legível). Frame mostra `x ∈ [-1,93, +1,93]`: **personagem inteiro só
cabe com |x| ≤ 1,6**. `check-layout.mjs` (L2) reprova quem sai.

### 3.5 Composição 2D-em-3D (`Scene3D.tsx`)

```
1. halo de piso na linha z=0            (amarra o olho ao chão)
2. still do Sculta (PNG com alfa)       (calibrado, mesmo ppm)
3. stickmen com depth < occluder.depth  (atrás dos props)
4. PATCHES de oclusão                   (recorte do MESMO still, por cima)
5. stickmen na frente
6. câmera (CameraRig) aplicada a TODAS as camadas com a mesma matriz
```

O patch de oclusão é a peça-chave: em vez de "esconder atrás de um retângulo
desenhado", recortamos do still o retângulo do prop 3D (em coordenadas de mundo)
e repintamos por cima. Borda, sombreamento e anti-aliasing vêm do render real.
Declarado em `src/scenes/stage.ts`:

```ts
const COLUNA: Occluder = {id: 'coluna', x0: -1.41, x1: -0.99, z0: 0, z1: 5, depth: 0.9};
```

### 3.6 O `.glb` (quando e como usar)

Todo cenário exporta `public/models/<cena>.glb` (glTF 2.0, Y-up, metros), mas a
composição padrão usa o **still calibrado** — determinismo bit a bit e oclusão
por patch de pixels. O `.glb` é entregável para engine/Blender e obrigatório se
o plano pedir câmera 3D real (`@remotion/three`). Regras, código de referência,
conversão Y-up/Z-up e os cuidados de determinismo estão em
`references/glb-integration.md`.

### 3.7 Stickman: identidade fixa, articulação livre

`Stickman.tsx` é função pura de `(frame, poseT, pose, expression, config)`:
esqueleto FK 2D (8 poses), expression sheet (10 expressões), 8 penteados,
4 roupas, 5 acessórios, tudo lido de `CharacterConfig`. **Nunca** passe cor ou
cabelo por prop avulsa: se o roteiro muda o figurino, cria-se **outra ficha**
(ex.: `REX-PIJAMA`) e registra-se `[MUDANÇA DE FIGURINO: beat X]` no `spec.md`.

### 3.8 Timing: o beat map é contrato

`src/timing.ts` = fonte da verdade de ritmo. Invariantes (audit A3/A4):
beats contíguos cobrindo `[0, DURATION)`, sem buraco/sobreposição, cada beat com
`narration`, `caption`, `camera`, `actions`, `stage`, e palavras em `emphasis`.

### 3.9 Render sem Chrome do sistema (sandbox, CI, container)

O caminho oficial do Remotion é `npx remotion browser ensure`, que baixa o
headless shell de **`remotion.media`**. Em rede restrita isso morre com
`ECONNRESET` e leva G7/G8 para `SKIP`. `scripts/setup-browser.mjs` resolve em
três camadas, sempre nesta ordem:

1. **Chrome do sistema** (`google-chrome`, `chromium`, ...) ou caminho em
   `REMOTION_BROWSER_EXECUTABLE`/`CHROME_PATH`/`PUPPETEER_EXECUTABLE_PATH`.
2. **`@sparticuz/chromium` via registry npm** (permitido onde a mídia do Remotion
   não é): instala em `out/browser/pkg` e infla o binário (~220 MB).
3. **Shim NSS** — o Chromium linka contra `libnspr4/libnss3/libnssutil3`; onde
   elas não existem, o loader recusa o binário. O script lê os símbolos NÃO
   resolvidos do próprio executável (`objdump -T`), agrupa por versão
   (`NSS_3.2` … `NSS_3.30`) e compila `.so` vazios com *version script* em
   `out/browser/shim`. NSS serve para validar certificado TLS; render local de
   `file://` nunca usa isso.

Fechamento: o script **não confia** no `--version`. Ele sobe o Chrome headless,
fala CDP (`Page.navigate` + `Page.captureScreenshot`) e exige um PNG com caixa
colorida **e** tinta de texto. Só então grava `out/browser/env.json` com
`{ok, mode, executable, ldLibraryPath, version, smoke}`.

`npm run still|render|studio` passam por `scripts/run-remotion.mjs`, que injeta
`--browser-executable` e `LD_LIBRARY_PATH` — nenhum passo manual com `export`.

Gotcha medido: neste sandbox `chromium --screenshot` e `--dump-dom` **travam**
até o timeout, mas o mesmo binário renderiza normal por CDP (é o caminho que o
Remotion usa). Nunca use o CLI de screenshot como teste de fumaça.

---

## 4. Regras de código (o que o audit reprova)

| ID | Regra |
|---|---|
| A1 | Proibido `Math.random`, `Date.now`, `new Date`, `performance.now`, `fetch`, `setTimeout`, `setInterval`, `useEffect`, `delayRender` em `src/`. Aleatoriedade só via `mulberry32`/`hash01` de `tokens.ts` |
| A2 | Proibido URL remota / fonte web (render offline e determinístico) |
| A3 | Beats contíguos, cobrindo o vídeo inteiro |
| A4 | Beat completo + legenda ≤ 52 chars + palavras cabendo no tempo (~2,8 pal/s) |
| A5 | `Composition` usa `DURATION_FRAMES`, `FPS`, `WIDTH`, `HEIGHT` |
| A6 | `CAPTION_BAND`/`TITLE_BAND` fora das safe zones; formato 9:16 |
| A7 | Cada linha de legenda cabe na largura segura (mesma conta do `SafeCaption`) |
| A8 | `CAST` com paleta/heights completos; todo `characterId` existe |
| A9 | Todo `staticFile()` existe em `public/` |
| A10 | Calibração coerente (origem dentro da imagem, escala plausível) |
| A11 | `remotion.config.ts` determinístico (yuv420p, sem renderer exótico) |
| A12 | Cenas `.sculta` têm chão, partes nomeadas, material em cada parte |

---

## 5. Regras de TikTok (não negociáveis)

### 5.1 Safe zones (1080×1920)

| Área | Px | Regra |
|---|---|---|
| Topo (status + busca) | 0–200 | nada narrativo |
| Direita (botões) | últimos 176 | nada de rosto/texto |
| Baixo (legenda do post, @, som) | últimos 340 | nada de CTA/legenda |
| Faixa de legenda | `CAPTION_BAND` (y 1390–1556) | só legenda |
| Faixa de título | `TITLE_BAND` (y 224–760) | só gancho/título |

Detalhes e exemplos visuais: `references/styles-guide.md` §4.

### 5.2 Retenção

* **Gancho em ≤ 1,2 s** (≤ 36 frames): imagem + primeira palavra no frame 0.
  Nunca "oi gente, tudo bem".
* Um **evento visual a cada 1,5–2,5 s**: corte, wipe, punch de câmera, troca de
  expressão, objeto novo.
* **Corte seco é ferramenta**, não descuido: use quando a fala vira; wipe só em
  troca de cenário; shake só no susto.
* Punchline ocupa o penúltimo beat, **CTA no último** (≤ 1,3 s).
* Loop: última imagem deve "conversar" com a primeira (aqui: porta fechada).
* Zero tempo morto: beat sem mudança visual por > 45 frames é reprovado no
  `plan.md` (regra de ouro do avaliador).

### 5.3 Som

* Voz primeiro, música depois: voz em −6 LUFS integrado aprox., trilha
  −18 a −14 LUFS, ducking de 3–4 dB sob a fala.
* SFX pontuais e secos: batida na porta no beat do barulho, meow na punchline.
* Silêncio de 2–4 frames antes da punchline aumenta o impacto (vale mais que
  qualquer zoom).

### 5.4 Texto na tela

* Máx. 2 linhas, ≤ 26–30 caracteres por linha a 58 px (a conta está em
  `CAPTION_CHARS_PER_LINE`).
* Palavra ativa destacada (cor + 16% de escala) — karaokê aumenta retenção.
* CAIXA ALTA só no gancho/CTA. Nunca legenda inteira em caixa alta.

---

## 6. Direção de narração

1. **Escreva para o ouvido**: frases de 5–12 palavras, presente do indicativo.
2. **Uma ideia por beat.** Se o beat precisa de duas ideias, são dois beats.
3. **Ênfase explícita**: toda frase tem 1–2 palavras em `emphasis` — viram
   destaque na legenda e instrução de TTS (pico de pitch/volume).
4. **Pausas marcadas**: `...` = respiração curta (4–8 frames), `—` = corte
   seco. O TTS respeita pontuação; o editor respeita o tempo.
5. **Nunca acelere o áudio para caber**: corte palavras. ≥ 15% de excesso é
   sinal de beat mal dimensionado.
6. **Voz + legenda divergem de propósito**: a legenda encurta (leitura rápida),
   a locução completa. Ambas saem do mesmo `Beat`.
7. **Personagens têm voz**: REX = frases curtas e impulsivas; MIA = debochada,
   uma palavra de julgamento; SOMBRA/gato = só som (meow), nunca fala.
8. **Fechamento**: punchline + micro-CTA ("Parte 2? Comenta aí") em ≤ 1,3 s.

---

## 7. Verificação determinística (portões G0–G10)

`bash scripts/render-proof.sh [--story porta|cidade]` roda tudo em ordem,
**fail-fast**, para a história escolhida. Duração esperada, composição e frames
de prova saem do próprio beat map (`out/tsc`), nunca de número digitado no
shell: a mesma porta aprova 15 s e 60 s.

| Gate | Comando | Reprova quando |
|---|---|---|
| G0 | `node -v`, `npx sculta-3d version` | falta dependência |
| G1 | `tsc --noEmit` | qualquer erro de tipo |
| G2 | `check-bbox.mjs` + `sculta-scene.sh` | malha aberta, prop fora do envelope, peça flutuando, interpenetração não permitida, exit 3 |
| G3 | `calibrate.mjs` | régua não encontrada, escala incoerente, cenas com px/m diferente |
| G4 | `key-still.mjs --all` | still sem geometria detectável |
| G5 | `check-layout.mjs --sheet` | pé fora do chão, personagem fora do frame, legenda sobre os pés, oclusão nunca exercitada |
| G6 | `audit-code.mjs` | qualquer A1–A12 |
| G7 | `remotion still` + `check-stills.mjs` | frame quebrado, PNG vazio, personagem ausente, pé fora do chão na imagem (S1–S5) |
| G7b | 2 renders de frames 0–9 comparados byte a byte | qualquer divergência = algo lê relógio/aleatório |
| G8 | `remotion render` → `finalize-video.mjs` → `ffprobe` | duração fora da esperada, frame ≠ 1080x1920, codec ≠ h264, **pix_fmt ≠ yuv420p**, **`color_range` ≠ tv**, **entrega sem faixa de áudio**, PSNR da entrega < 40 dB |
| G9 | `make-audio.mjs` + `check-audio.mjs` (roda **antes** do G8) | trilha ausente/curta, beat com `narration` sem `vo/<beat>.mp3`, clipe de voz que não cabe no beat, SFX declarado sem arquivo, > 6 s de silêncio |
| G10 | relatório | agrega tudo em `out/proof/report.md` |

**Browser**: NUNCA `npx remotion browser ensure` (baixa de `remotion.media`, que
é bloqueado em sandbox/CI e mata G7/G8). Use `npm run browser`
(`scripts/setup-browser.mjs`): Chrome do sistema → senão `@sparticuz/chromium`
do registry npm → shim NSS gerado a partir dos símbolos do próprio binário →
**smoke test CDP que exige pixels**. Detalhe em §3.9.

Se nem isso funcionar, G7/G8 ficam `SKIP` no relatório (nunca "verde falso") e a
prova possível é `check-layout --sheet` (`out/proof/layout-<história>-*.png`: still +
caixas de personagem + oclusores + faixas de legenda/título + linha do chão).

Hierarquia de evidência (do mais forte ao mais fraco):
1. saída de comando determinístico (exit code + números);
2. still de prova com anotações;
3. inspeção visual do vídeo;
4. opinião do modelo. **Opinião nunca aprova sozinha.**

---

## 8. Gerador vs. avaliador (separação obrigatória)

| Papel | Faz | Não faz |
|---|---|---|
| **Gerador** | escreve `.sculta`, `timing.ts`, composição, narração | não aprova o próprio trabalho |
| **Avaliador** | roda os gates, lê `out/proof/*`, lista falhas por ID (A#/L#/G#) | não edita código, não "ajusta" o check |

Regras:
* O avaliador reporta **fato + ID + comando** (`L2 beat "hook": rex em x=-1.5m
  sai do frame`), nunca "ficou estranho".
* O gerador corrige **a causa**, não o sintoma. Proibido afrouxar limite,
  `--no-strict`, comentar check ou aumentar tolerância para "passar".
* Um ciclo = **uma hipótese**. Evidência antes de editar; depois de editar,
  rodar o gate correspondente — não o pipeline inteiro a cada tentativa.

---

## 9. Self-healing (teto de 3 ciclos por falha)

```
falha -> diagnóstico (1 hipótese) -> correção mínima -> re-verifica o gate
      -> passou? segue : ciclo 2 -> ... -> ciclo 3
      -> 3 ciclos sem passar: PARE, escreva o bloqueio em failure-memory.md,
         reduza escopo (ex.: trocar prop por outro que já valida) e peça decisão
```

Checklist por tipo de falha:

| Sintoma | Causa provável | Correção (não é ajuste de número) |
|---|---|---|
| Stickman flutuando | ppm/floorY divergentes entre still e tokens | rodar `calibrate`, nunca editar `floorY` "no olho" |
| Personagem fora do quadro | beat com `x` além de ±1,6 m | reaproximar posições; câmera resolve o resto |
| Flutuação só em 1 cena | prop fora do envelope mudou o enquadramento | voltar o prop para dentro do envelope |
| Cabelo "sumindo" ao mudar pose | camada de cabelo desenhada fora do `Hair` (ou com `clipPath` dependente da pose) | desenhar cabelo relativo a `sk.head` |
| Cena "rachada"/z-fighting | duas peças `Intersecting` | dar clearance ou unir com `add()` |
| Legenda invadindo a UI | `CAPTION_BAND` errado ou `SafeCaption` posicionado fora | corrigir faixa; audit A6 pega |
| Vídeo pisca/varia entre renders | `Math.random`/`Date`/`useEffect` ou concurrency > 1 | remover; audit A1 |
| Corte "no meio da palavra" | beat curto demais para a locução | encurtar texto, não acelerar áudio |

Depois de 3 ciclos: **escale**. Nunca entregue "quase".

---

## 10. Memória de falhas (append-only)

Arquivo: `references/failure-memory.md`. **Só se adiciona**, nunca se reescreve
nem se apaga (histórico é ativo). Formato:

```md
### 2026-12-16 — G2: prop fora do envelope quebrou a calibração
- Sintoma: stickman 12% menor em `door-open` que em `door-closed`.
- Causa raiz: `porta` abria para trás e alcançava y=4,64 (envelope máx 3,5).
- Correção: girar -100° (para a câmera) em vez de +74°; envelope intacto.
- Regra nova: **toda porta/portão abre para a câmera; validar bbox antes do still.**
- Check: `npm run check:bbox` (G2) + `calibrate --verify`.
```

Regra de promoção: falha que ocorre **2 vezes** vira linha na tabela de
gotchas (§3.2) e, se for de código, um check novo no `audit-code.mjs`.
Falha que ocorre **3 vezes** vira proibição explícita no `styles-guide.md`.

---

## 11. Roteamento de contexto (eficiência)

| Tarefa | Modelo/estilo | Por quê |
|---|---|---|
| Ler roteiro, decidir beats, arquitetar cenas, revisão crítica | raciocínio profundo | decisões irreversíveis e de gosto |
| Editar `.sculta` peça por peça, ajustar números de beat | execução enxuta | mecânico, verificável por comando |
| Rodar gates e colar saída | execução enxuta | determinístico |
| Corrigir falha já diagnosticada | execução enxuta | hipótese única, escopo fechado |

Regras de economia:
* Estado **sempre** nos artefatos (`spec.md`, `plan.md`, `tasks.md`,
  `timing.ts`, `failure-memory.md`) — não repita contexto na conversa.
* Não cole arquivo inteiro no prompt do avaliador: cole a **saída do gate**.
* Ferramenta de verificação roda **uma vez por ciclo**, não em loop.
* Nunca re-renderize vídeo para testar layout: `check:layout` custa segundos.

---

## 12. Checklist de entrega

- [ ] `spec.md` com cast completo + critérios de aceite testáveis
- [ ] `plan.md` com tabela de beats (frames, câmera, cenário)
- [ ] `tasks.md` 100% checado (ou bloqueio registrado)
- [ ] `scenes/*.sculta` com envelope, `rodape` em z=0, `--strict` verde
- [ ] `.glb` + still + iso + blueprint exportados
- [ ] `src/scene-calibration.json` medido (não digitado)
- [ ] `cast.ts` com identidade fixa; nenhuma cor avulsa em composição
- [ ] `timing.ts` contíguo, com `emphasis` e `sfx`
- [ ] `npm run proof` APROVADO com G7 **e** G8 PASS (SKIP só com motivo escrito no relatório)
- [ ] Narração ≤ 85% do beat, SFX nos cues, mixagem conferida
- [ ] `references/failure-memory.md` atualizado com o que apareceu
- [ ] Entrega inclui: vídeo, 3 stills, `spec.md`, lista de `[ASSUMIDO]`
- [ ] Se o vídeo for > 30 s: `npm run proof:cidade` (ou `--story <nome>`) APROVADO

---

## 13. Comandos

```bash
npm install                 # Remotion + React + TS
npm run typecheck           # G1
npm run sculta:scene -- scenes/door-closed.sculta --calibrate   # G2 + calibração
npm run check:bbox          # G2 numérico (manifold/envelope/apoios)
npm run calibrate           # G3 (mede o rodapé)
npm run key                 # G4 (alfa nos stills)
npm run check:layout        # G5 + PNGs de prova em out/proof/
npm run audit               # G6 (relatório em out/proof/audit.md)
npm run browser             # prepara Chrome p/ Remotion (sistema|npm+shim NSS)
npm run proof               # G0..G10 + determinismo + áudio (história de 15 s)
npm run proof:cidade        # idem para a história de 1 min (--story cidade)
npm run check:stills        # prova de pixel dos stills (S1–S5)
npm run studio              # preview interativo
npm run render              # vídeo final em out/video/proof.mp4
npm run still               # 1 frame em PNG (out/stills/proof-frame-300.png)
npm run finalize -- out/video/x.mp4 --out entrega.mp4   # player-safe + PSNR
```

Estrutura:

```
SKILL.md                     esta skill
references/
  styles-guide.md            design do stickman, 2D-sobre-3D, safe zones, ritmo
  glb-integration.md         still calibrado vs. three.js; export e cuidados
  verification.md            contrato dos gates e IDs de check
  failure-memory.md          memória append-only de falhas e regras
assets/templates/
  spec.md  plan.md  tasks.md templates SDD
scenes/
  envelope.json              envelope único (fonte da calibração)
  door-closed.sculta         exemplo: ato 1
  door-open.sculta           exemplo: reveal
  room.sculta                exemplo: punchline
src/
  styles/tokens.ts           formato, safe zones, paleta, mapeamento mundo->frame
  timing.ts                  beat map (contrato de ritmo)
  characters/cast.ts         fichas fixas (identidade visual)
  components/                Stickman, Scene3D, CameraRig, SafeCaption,
                             FlowParticles, TechBackground, Wipe
  scenes/stage.ts            catálogo de cenários + oclusores
  stories/cidade.ts          beat map de 1 min ("Na minha cidade...")
  stories/cozinha.ts         beat map de 70 s ("O Urso na Cozinha")
  scenes/StoryPlayer.tsx     motor de composição (uma história = um beat map)
  components/AudioTimeline.tsx  mixagem: trilha (ducking) + SFX + voz por beat
  scenes/ProofTest15s.tsx    história de exemplo (15 s)
  scenes/NaMinhaCidade.tsx   história de 1 min (60 s)
  scenes/CozinhaDoUrso.tsx   horror de 70 s ("O Urso na Cozinha")
  components/Bear.tsx        personagem original (pelúcia âmbar, olhos de botão)
scripts/
  audit-code.mjs             avaliador de código (A1–A12)
  check-bbox.mjs             avaliador de geometria (G1–G6)
  check-layout.mjs           prova de layout sem browser (L1–L10) + sheets
  check-stills.mjs           prova de PIXEL nos stills do Remotion (S1–S6)
  make-audio.mjs             sintetiza trilha + SFX (bed, knock, sting, meow...)
  check-audio.mjs            gate de áudio (A1–A5): sem voz/trilha = reprovado
  setup-browser.mjs          Chrome util p/ Remotion sem remotion.media
  run-remotion.mjs           injeta browser/shim em still|render|studio
  finalize-video.mjs         render -> entrega yuv420p/tv + faststart + PSNR
  calibrate.mjs              mede px/m e origem do still
  key-still.mjs              alfa recortado por calibração
  sculta-scene.sh            cena: eval strict -> glb -> stills -> alfa
  render-proof.sh            porta única de aprovação (G0–G10)
  lib/png.mjs, lib/measure.mjs
examples/
  roteiro-porta.md           roteiro de entrada (como o usuário manda)
  spec.md plan.md tasks.md   exemplo preenchido ponta a ponta
```

---

## 13.1 Personagens fora do stickman (e o limite de direito autoral)

O motor aceita personagem próprio, desde que ele cumpra o mesmo contrato:

1. componente em `src/components/` que é **função pura** de
   `(frame, pose, mood, facing, heightPx)` — nada de estado, timer ou relógio;
2. ficha em `src/characters/cast.ts` (`export const X: CharacterConfig`) com
   `heightM` e paleta **iguais às cores desenhadas** — a prova de pixel S3/S4 lê
   a paleta e falha se o componente divergir;
3. vocabulário próprio (`bear: {pose, mood}` no `CharacterAction`) em vez de
   reaproveitar `PoseName` — pose do stickman não é pose do urso;
4. aspecto declarado em `ASPECT` (`check-layout`/`check-stills`) e `widthFactor`
   no `StoryPlayer`, senão o gate mede a caixa errada;
5. close-up que corta o personagem de propósito: `crop: true` no beat (o L2 é
   rígido por default, corte tem de ser decisão assinada).

**Direito autoral:** personagem de estúdio (Disney, Marvel, games...) não é
reproduzível "fielmente" por encomenda — o design é protegido. O caminho é
criar um personagem **original** com a mesma função dramática (o urso da
cozinha é uma pelúcia âmbar de olhos de botão, sem camisa vermelha) e registrar
a diferença no comentário do componente. Referência de imagem serve para
*intenção* (tom, silhueta, clima), não para cópia pixel a pixel.

## 13.2 Site de entrega (o player)

`npm run site` sobe `scripts/serve-site.mjs` (Node puro, bind `0.0.0.0:4173`,
com Range para o `<video>` buscar/retomar). O vídeo servido é a **entrega do
G8**, copiada por `node scripts/publish-site.mjs` para `site/media/` (gitignored
— MP4 é artefato, não código). O HTML é deliberadamente sem framework: uma
`<video>` com `controls`, poster tirado do próprio arquivo e botão "tocar com
som" (autoplay com áudio é bloqueado por padrão nos navegadores).

---

## 13.3 Casa 3D em primeira pessoa (three.js) — o modo "preview"

Quando o pedido é "3D de verdade, em primeira pessoa", o caminho deixa de ser
SVG + palco 2.5D e passa a ser **three.js puro** (sem addons, sem build):

- `site/house/world.js` — texturas procedurais (canvas), materiais PBR, o kit de
  móveis e o **urso 3D** (`makeBear`) + patas de primeira pessoa (`makePaws`).
- `site/house/house.js` — a PLANTA em metros (parede com vãos, piso/teto por
  ambiente, luzes por cômodo, colisores AABB, elenco e props) e o espelho do
  banheiro (vão na parede + "mundo atrás do espelho").
- `site/house/preview.js` — três modos: **andar** (WASD + pointer lock), 
  **assistir** (tour de 93 s: 23 s de INTRODUÇÃO na sala/corredor até entrar na
  cozinha + os 70 s do roteiro) e **ver o urso** (órbita). A câmera do tour é
  uma FUNÇÃO PURA de `t` (`cameraAt`), então o vídeo pode ser renderizado
  quadro a quadro depois sem "câmera diferente".
- Legendas: cada beat tem a duração REAL do mp3 (ffprobe) e as palavras são
  distribuídas proporcionalmente ao tamanho — a legenda acompanha a voz.

Regras que o preview aprendeu na marra:
1. **Em primeira pessoa o personagem é a câmera.** O urso não fica plantado na
   sala: ele aparece nas patas e no ESPELHO (reflexo = imagem espelhada da
   câmera em relação ao plano do espelho).
2. **Caminho de câmera atravessa vão, não parede.** Cada mudança de cômodo tem
   um waypoint na porta — senão a câmera "entra" na alvenaria e o quadro é uma
   parede lisa.
3. `rAF` não roda de forma confiável em headless: `preview.js` expõe
   `window.__tick(dt)` e `scripts/house-shots.mjs` usa isso para tirar os
   quadros de conferência no Chromium (`gl: 'swangle'` = WebGL por software).
4. WebGL headless só funciona com `chromiumOptions: {gl: 'swangle'}` neste
   sandbox; `swiftshader` cru devolve contexto nulo.
5. **Não reconstrua a legenda com `innerHTML` por quadro.** Era o que fazia o
   tour "travar": um bloco de ~20 spans reescrito 60×/s derruba o layout.
   Monte o DOM uma vez por beat e troque só as classes `on`/`now` (2 spans por
   quadro). Medido: o pior caso passa a ser o desenho, não o DOM.
6. Resolução: `setPixelRatio(min(dpr, 1.5))` e queda automática para 1× se o
   aparelho não segurar 45 fps — vídeo travado em celular é quase sempre dpr 3.
7. Muitas `PointLight` custam por FRAGMENTO em cada material: 7–9 luzes com
   alcance maior iluminam melhor e rodam mais solto que 14 luzes fracas.

### 13.3.2 Render do vídeo 3D (`scripts/render-house.mjs`)

O preview é para olhar; a ENTREGA é o vídeo. Mesmo conteúdo, sem depender do
aparelho de quem assiste:

```bash
node scripts/serve-site.mjs                    # preview em :4173
node scripts/render:casa                     # 2790 quadros 1080x1920 a 30 fps
node scripts/casa:still 0,60,78               # quadros soltos no enquadramento do vídeo
```

* cada quadro é `window.__captureFrame(t)` com `t = quadro/30` — a câmera é
  função pura de `t`, então o vídeo é EXATAMENTE o tour do preview;
* legenda queimada pelo próprio canvas (`drawCaptions`): o ffmpeg do Remotion
  não traz fontconfig, `drawtext` não existe nesse ambiente;
* áudio: 10 VO posicionados por `adelay` + trilha em laço com fade no fim,
  mixados em `.wav` (o build do ffmpeg daqui não tem muxer ipod/m4a);
* encode `libx264 -crf 18`, `scale=out_range=limited` + `color_range tv`
  (a mesma armadilha de `finalize-video.mjs`: `yuvj420p` abre lavado).

**Custo medido (2 vCPU, swangle):** ~2,1 s/quadro a 1080x1920 — 93 s de vídeo
custam ~1h40. Três coisas mudam esse número em ordem de grandeza:

1. `MeshPhysicalMaterial` com `transmission` (vidro/mel) força o renderer a
   desenhar a cena inteira de novo num render target **a cada quadro** → use
   `transparent + opacity`;
2. `PointLight` a 12 cm do teto estoura o teto inteiro (1/d²) → `SpotLight`
   apontado para baixo, um por ambiente;
3. parede/piso/teto não precisam de PBR: Lambert na área grande da tela.

### 13.3.3 Checklist que REPROVOU o vídeo (prove cada item antes de renderizar)

O primeiro render de 93 s foi reprovado com cinco defeitos. Todos eram visíveis
num único still — e todos custam 1h40 se descobertos depois do render. Viraram
gate: **não renderize sem passar por esta lista**.

| defeito | causa real | como provar que está resolvido |
|---|---|---|
| "o urso nem aparece" | em 1ª pessoa o corpo do urso é escondido; só sobrava o espelho | `BEAR_CUES` em `preview.js` põe o OUTRO urso na cozinha (23 s), garagem (50 s) e quarto (86 s) — um still em cada um |
| "as mãos do personagem nem aparecem" | o tour fazia `paws.visible = false` | still de qualquer beat: as patas aparecem no terço de baixo, com balanço em função de `t` |
| "a câmera atravessa a parede" | o trajeto cruzava a parede do corredor fora do vão; a bancada da cozinha ficava na frente da porta da garagem | `node scripts/audit-path.mjs` (compara a posição do olho com as caixas de colisão a cada 0,1 s; exit 1 se houver qualquer instante dentro de geometria) |
| "o vídeo não tem SFX" | só havia VO + trilha | `node scripts/make-sfx.mjs` (passos, porta, sting, coração, respiro, vidro, arrasto, chiado de TV — DSP puro, sem banco de som) e a faixa somada no mix |
| "a TV já começa apagada" | a moldura preta ficava À FRENTE do painel e maior que ele; a tela era Standard escura | a tela é `MeshBasicMaterial` com textura de chuvisco, `noMerge`, e a moldura fica atrás; still do primeiro plano com a TV LIGADA |

Regras que ficam valendo para qualquer roteiro nesta casa:

1. **Roteiro manda no cenário.** Se a narração diz "a televisão perde o sinal",
   a TV tem de estar ligada no primeiro plano e apagar no beat em que a frase é
   dita (aqui: chiado até 4,2 s, estalo, preta a partir de 5 s).
2. **Personagem tem de aparecer em quadro** pelo menos 3 vezes em 90 s — mesmo
   em primeira pessoa. Sem isso o vídeo é um tour de casa vazia.
3. **Primeira pessoa é mãos + câmera.** Esconder as patas no tour tira a única
   coisa que diz "tem alguém aqui".
4. **Câmera dentro de parede/móvel é bug, não estilo.** `audit-path.mjs` roda
   antes de todo render e é obrigatório.
5. **Objeto que cobre outro:** antes de culpar a luz, conferir a ORDEM dos
   volumes (a moldura em z = 0,16 na frente do painel em z = 0,12 apagava a
   TV). Um still resolve mais rápido que qualquer raciocínio sobre shader.
6. **SFX não é opcional:** 61 passos nas caminhadas, porta, sting nos
   aparecimentos, coração no fim. Silêncio em vídeo de terror parece arquivo
   corrompido.

### 13.3.4 O SEGUNDO render reprovado — "urso, câmera e mão" (v4)

O usuário reprovou o v3 palavra por palavra: *"o urso não tem animação, ele
desaparece e aparece do nada; o personagem dá zoom do nada ou se aproxima do
urso demais e atravessa objetos; o personagem não pega nada na mão; o que está
em primeira pessoa é a pessoa e não o urso; corrija a skill também para não
gerar essa coisa horrível"*. Cinco defeitos, cinco causas — e nenhuma delas era
"falta de talento do render": eram **dados** (trajeto e cues) que ninguém media.

| defeito | causa real | como provar que está resolvido |
|---|---|---|
| "o urso não tem animação, aparece e some do nada" | as pernas eram cápsulas soldadas no corpo (o urso deslizava) e o cue acendia/apagava o grupo com o quadro já em cima dele | `bearPose()` move pernas, braços, tronco e cabeça a partir de um `phase` acumulado; `scripts/plan-bear.mjs` e `scripts/analyze-path.mjs` provam que ele ENTRA e SAI escondido (fora do quadro **ou** atrás de parede/móvel) |
| "dá zoom do nada / se aproxima demais" | o alvo do olhar passava por dentro da câmera (de -14,4 para -6,4 com a lente em -10,6): a direção girava **587°/s** e as keyframes "puxavam" o olho para perto do urso | `plan-bear.mjs` mede o giro quadro a quadro e falha acima de 150°/s; a distância ao urso tem piso próprio (abaixo) |
| "atravessa objetos" | o trajeto raspava em 0,23 m (batente do corredor / quina da ilha) | `analyze-path.mjs` exige folga ≥ **0,35 m** até qualquer collider, a 30 fps, e passou a falhar com exit 1 |
| "o personagem não pega nada na mão" | o pote era cenário: nenhum código o colocava numa mão | `POT_BEAT` + `toCam()`: a mão direita desce até o pote, agarra (`attach` preserva a pose no MUNDO — o vidro não anda um pixel) e ERGUE 0,4 m com o pote na mão |
| "em primeira pessoa é a pessoa e não o urso" | `makePaws()` era pata de pelúcia (garras, almofada), herança da ideia de "você é o urso" | `makePaws()` agora é **mão humana**: antebraço com manga e punho, palma arredondada, 4 dedos com unha e nós, polegar. O urso é a AMEAÇA que entra em quadro |

Arquitetura que impede a repetição (isto é o que a skill passa a exigir):

1. **O plano é dado, não código de render.** `site/house/plan.js` guarda `PATH`
   (câmera), `BEAR_CUES` (urso, em nós `{t,x,z,off|face}`), `POT_BEAT` (pegada)
   e as funções puras `cameraAt(t)`, `bearAt(t)`, `toCam(t,p)`. O preview, o
   render **e os gates** leem o MESMO arquivo — não existe "câmera do vídeo
   diferente da câmera do teste".
2. **Três portões, todos antes do render (custo: 1 min):**
   * `node scripts/plan-bear.mjs` — roda em node puro (sem navegador): giro máx
     da câmera, distância ao urso, janela em que ele está em quadro.
   * `node scripts/analyze-path.mjs` — no navegador, 30 fps: folga ≥ 0,35 m,
     trancos, distância ao urso, e **entrada/saída escondida** (ângulo fora da
     lente + oclusão por collider).
   * `node scripts/audit-path.mjs` — o olho nunca dentro de caixa sólida.
   Nenhum dos três é opcional. Falhou → corrige o PLANO, não o render.
3. **O urso nunca chega a menos de 3 m** (o gate usa **3,4 m**, para o corpo
   dele não encostar na regra). Antes de mover uma keyframe da câmera, rode
   `plan-bear`: é ele que diz se a nova posição quebrou a distância.
4. **Toda aparição é um caminho, não um `visible = true`.** O nó de entrada
   fica atrás de parede/móvel ou fora da abertura da lente; o de saída idem. Se
   o roteiro precisa que ele "surja", ele surge **andando de fora do quadro** —
   fade não resolve e `visible` no meio do quadro é pop.
5. **Alvo do olhar nunca a menos de ~2 m da lente.** Girar com alvo curto é a
   receita do chicote (0,95 m → 587°/s). Para virar 180°, use 3+ keyframes e
   alvos intermediários longos (parede, vão, móvel a 3-6 m).
6. **Vão de porta se atravessa pelo MEIO.** O olho a 0,2 m do batente é
   "atravessar parede" para quem assiste: `z` do vão, não a beirada.
7. **Objeto de história é objeto pegável.** Se a narração manda pegar/erguer/
   encostar algo, esse objeto tem de sair de `scene` para a mão em cena — e com
   `userData.noMerge` em todas as peças, senão o merge estático deixa a tampa
   no balcão quando o pote sobe (aconteceu, e um still de 4 s mostrou).
9. **Móvel grande também é collider.** Até a v4 só PAREDE tinha collider: o
   carro da garagem tapava o urso e a câmera podia atravessá-lo sem nenhum gate
   reclamar. `addColliders(car|island|run|dining|…)` — sem isso o teste de
   oclusão ("o urso entrou escondido?") é mentira, porque o que esconde não
   existe para o teste.
10. **Objeto grande é esconderijo, não obstáculo.** Na garagem o carro é o que
   revela o urso: ele entra andando de trás do carro e aparece aos poucos, de
   frente para a câmera. "Aparecer de trás de alguma coisa" é a única forma de
   entrada que não parece pop sem precisar de fade.
11. **Antes de renderizar, gere 6 stills no enquadramento do vídeo**
   (`node scripts/render-house.mjs --stills 25,30.5,51.5,59.9,62.5,92 --no-encode`):
   entrada do urso, urso parado, pegada, pote erguido, último plano, TV ligada.
   Still é 4 s; render é 60 min.

### 13.3.5 Os QUATRO gates de qualidade do vertical (v5) — viraram código

O pedido do usuário chegou como checklist subjetivo ("legenda curta", "nada na
frente do personagem", "sem plano parado"). Checklist subjetivo não sobrevive a
80 minutos de render: cada item virou um portão executável, rodado ANTES.

| gate | regra | quem reprova |
|---|---|---|
| 1 | legenda de 3–6 palavras, ≤ 2 linhas, acima da UI do TikTok, contínua | `node scripts/audit-captions.mjs` |
| 1 | **zero** título de capítulo na faixa central | o mesmo (procura `beat.title` no código) |
| 2 | cada frase de AÇÃO tem still de conferência no quadro exato | `node scripts/action-stills.mjs` → `out/stills/` |
| 3 | nada entre a câmera e o urso quando ele deve aparecer | `node scripts/audit-sightline.mjs` (5 raios na cabeça) |
| 4 | nenhuma janela de 1 s parada > 2 s; enquadramento muda a cada 2–3 s | `/tmp/pacing` + olho nos stills |
| 4 | fim segurado no urso, fade de 0,8 s (sem corte no escuro) | o still de 92,2 s |

**Como a legenda virou karaokê.** `chunkWords()` fatia a frase do bloco em
pedaços de 3–6 palavras cortando na pontuação, e reequilibra quando sobra 1–2
(um "não corra." sozinho reprova). O pedaço dura até o começo do próximo — sem
isso sobrava um buraco de 0,23 s em toda troca de bloco. A fonte é escolhida
para caber em 2 linhas (de 0,056W a 0,032W) e a base fica a 80% da altura.

**Cortes secos.** Dois nós no mesmo instante (`t` e `t+0,0001`) com
enquadramentos diferentes: o trajeto salta num quadro. `CUTS` em `plan.js` é a
lista; `analyze-path` e `plan-bear` ignoram ±0,12 s em volta deles — senão o
corte aparece como "aceleração infinita" e o portão reprova o filme por causa da
tesoura. Um corte só presta se cair em cima de uma virada de bloco e se o quadro
de chegada for melhor que o de saída: o primeiro teste caiu num retângulo de
reboco (o olhar mirava uma parede a 1,5 m).

**Pulso nos trechos sem personagem.** Queda de exposição (não só do SpotLight —
o bulbo emissivo é fundido no `mergeStatic` e continua brilhando) + creak no SFX
no mesmo instante. `lightFx(t)` no `plan.js` é a fonte; se o som não bater junto,
a queda de luz parece falha de render.

### 13.3.1 Personagem 3D original (o limite de IP continua valendo)

O urso é um **teddy original**: pelúcia dourada, camiseta vermelha de manga
curta, barriga esférica, focinho claro, nariz preto, olhos de botão. A
referência visual serve para *intenção* (silhueta, paleta, roupa), nunca para
cópia do desenho do estúdio. Para trocar o modelo, mexa em `makeBear` — o resto
do motor não sabe quem é o personagem.

---

## 14. Anti-padrões (reprovado na hora)

* Render final sem `out/proof/report.md` APROVADO.
* Ajustar `floorY`/`ppm` "no olho" em vez de rodar `calibrate`.
* Personagem com cor/cabelo trocado por prop avulsa.
* Cena `.sculta` sem `rodape` ou com prop fora do envelope.
* Legenda com 3 linhas, ou legenda invadindo a UI.
* Vídeo com `Math.random`, `useEffect` ou timer.
* "Fallback silencioso": trocar `--strict` por `--no-strict`, comentar check,
  aumentar tolerância, pular gate e não registrar.
* CTA longo, gancho lento, ou beat sem mudança visual por mais de 1,5 s.
