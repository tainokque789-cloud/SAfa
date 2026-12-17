# Memória de falhas (append-only)

Registro cumulativo de falhas reais e a **regra permanente** que cada uma criou.
Nunca apague, nunca reescreva: adicione no fim. Histórico é ativo — é o que
impede o mesmo erro duas vezes.

Formato:

```md
### AAAA-MM-DD — <gate/ID>: <sintoma em uma linha>
- Sintoma: <o que se via / o que o comando disse>
- Causa raiz: <por que aconteceu>
- Correção: <o que resolveu de fato>
- Regra nova: **<regra curta e testável>**
- Check: `<comando>` (repete o erro se voltar)
```

Promoção: falha repetida **2×** entra nas gotchas do `SKILL.md` §3.2; **3×**
entra como proibição no `styles-guide.md`. Falha de código vira check novo no
`audit-code.mjs`.

---

### 2026-12-16 — G2: prop fora do envelope quebrou a escala entre cenas
- Sintoma: porta aberta "crescia" e o stickman encolhia ao trocar de cenário.
- Causa raiz: `porta` girava +74° **para dentro** da parede e ia até y=4,64 m
  (envelope máx 3,5). O auto-enquadramento do Sculta mudou e o px/m caiu.
- Correção: girar −100° (abrir para a câmera) e manter o bbox do envelope.
- Regra nova: **porta/portão abre para a câmera; validar bbox antes do still.**
- Check: `npm run check:bbox` (G2) + `npm run calibrate -- --verify <still>`.

### 2026-12-16 — G5: `rot()` gira na origem do mundo, não na peça
- Sintoma: porta "teleportava" para fora do quadro ao aplicar `rot(0,0,-70)`.
- Causa raiz: `rot` é rotação em torno da origem (0,0,0) do mundo, aplicada
  depois das operações anteriores.
- Correção: construir a peça na origem → `move` para o eixo da dobradiça →
  `rot` → `move` para o lugar final.
- Regra nova: **toda peça rotacionada nasce na origem local; translade no fim.**
- Check: `node scripts/check-bbox.mjs scenes/<cena>.sculta` (bbox por parte).

### 2026-12-16 — G5: puxador dentro da porta (`Intersecting`)
- Sintoma: lint `door<->knob: parts volumetrically interpenetrate`.
- Causa raiz: esfera do puxador posicionada no meio da espessura da porta.
- Correção: encostar na face (`align(y, max, face_y)`) em vez de embutir;
  encaixes intencionais vão em `allowedIntersections` do envelope.
- Regra nova: **flush contato em vez de sobreposição; interseção só se declarada.**
- Check: `--critique` (G2) + `npm run check:bbox`.

### 2026-12-16 — G5: rodapé atravessando o batente da porta
- Sintoma: dois `Intersecting` no pé do portal; faixa neon "cortada" errado.
- Causa raiz: montantes da porta começavam em z=0, na mesma faixa do rodapé.
- Correção: montantes apoiados **no topo do rodapé** (`on(rodape)`), o rodapé
  vira a soleira acesa do vão.
- Regra nova: **peça alta nunca compartilha o z do rodapé; apoie nela.**
- Check: `npm run check:bbox`.

### 2026-12-16 — G3: calibração por postes falhou por falta de referência
- Sintoma: primeira tentativa media "postes vermelhos" e a cena não tinha
  referência estável entre cenas.
- Causa raiz: o auto-enquadramento depende do bbox de **cada** cena; medir com
  props que só existem em uma delas não vale para as outras.
- Correção: régua única (`rodape` neon), em z=0, 10 m, presente em todo cenário;
  `calibrate.mjs` mede a largura e a espessura (contraprova).
- Regra nova: **a régua tem que existir em 100% das cenas e ser medida, não escrita.**
- Check: `npm run calibrate` + `calibrate --verify`.

### 2026-12-16 — L5: legenda batendo nos pés do personagem
- Sintoma: `check-layout` reprovou `CAPTION_BAND.top < piso`.
- Causa raiz: `floorY=1300` com `ppm=200` deixava o piso em 1380, abaixo da faixa.
- Correção: subir o chão para `floorY=1250` (parede cobre o topo do frame) e
  manter a faixa de legenda livre.
- Regra nova: **piso visível sempre acima de `CAPTION_BAND.top`; mexer em
  `floorY` exige rodar `check:layout`.**
- Check: `npm run check:layout` (L5).

### 2026-12-16 — L2: personagem saindo do quadro com `ppm` maior
- Sintoma: ao subir `ppm` de 200 para 280 (personagem maior, mais retenção),
  REX em x=-1,5 m saiu 24 px pela esquerda.
- Causa raiz: campo visível passou a ser ±1,93 m; a meia-largura do personagem
  (144 px) exige `|x| ≤ 1,6 m`.
- Correção: reorganizar o palco e reencenar posições dentro de ±1,6 m.
- Regra nova: **mudou `ppm`? Reencenar todas as posições e rodar `check:layout`.**
- Check: `npm run check:layout` (L2).

### 2026-12-16 — G6: failsafe cego do audit (parse de beat map e de cena)
- Sintoma: `audit-code.mjs` dizia "0 beats" e "nenhuma parte nomeada" mesmo com
  arquivos corretos.
- Causa raiz: o parser procurava `[` antes do `=` (achava o `[]` do tipo) e
  esperava `:=` em vez de `=` na sintaxe Sculta-Pipe.
- Correção: parser ancorado no `=` e expressões avaliadas (nada de `eval`).
- Regra nova: **um check que não consegue ler o arquivo é FALHA do check, não
  aprovação** — e precisa de teste com arquivo real do repositório.
- Check: `node scripts/audit-code.mjs` (deve imprimir `Beats: N` > 0).

### 2026-12-16 — G7/G8: Remotion não baixa Chrome em ambiente fechado
- Sintoma: `remotion still` falhou com `ECONNRESET` em `remotion.media`.
- Causa raiz: download do Chrome Headless Shell bloqueado pela rede do sandbox.
- Correção: `render-proof.sh` detecta browser; se ausente, marca G7/G8 como
  **SKIP explícito** e usa `check-layout --sheet` como prova visual possível.
- Regra nova: **sem browser = SKIP declarado no relatório; nunca "verde falso".
  Render final de vídeo só em máquina com Chrome/ffmpeg.**
- Check: `bash scripts/render-proof.sh` (tabela final de gates).

### 2026-12-16 — Scene3D: still opaco do Sculta cobria o fundo do TikTok
- Sintoma: moldura clara ao redor do cenário sobre o gradiente escuro.
- Causa raiz: o renderer usa estúdio claro e desenha a etiqueta "FRONT" no canto.
- Correção: `key-still.mjs` mede o envelope e zera o alfa fora do `blankBox`.
- Regra nova: **todo still entra na composição via `key-still` (RGBA); PNG cru
  nunca vai para `public/`.**
- Check: `npm run key` + `check:layout` (L8).

### 2026-12-16 — G5/L7: olhos emissivos invisíveis no vão escuro
- Sintoma: o "reveal" não mostrava nada — o vão estava preto e chapado.
- Causa raiz: as esferas estavam **atrás** da face frontal do recesso (y=3,08
  contra face em y=3,0). Na vista ortográfica `front`, quem está atrás da face
  simplesmente não é desenhado.
- Correção: trazer os emissores para **na frente** da face (y=2,94) e revisar no
  sheet de layout.
- Regra nova: **emissivo dentro de recesso precisa ficar à frente da face do
  recesso; conferir no `--sheet`, não no .glb.**
- Check: `npm run check:layout --sheet` (frame do reveal) + inspeção do PNG.

### 2026-12-16 — G7/G8: render impossível porque o Chrome vem de remotion.media
- Sintoma: `remotion still` morria com `ECONNRESET` ao baixar o headless shell;
  G7/G8 ficavam `SKIP` e o vídeo nunca era verificado no sandbox.
- Causa raiz: `npx remotion browser ensure` baixa de `remotion.media`, host
  bloqueado nesta rede. O registry **npm** funciona.
- Correção: `scripts/setup-browser.mjs` — Chrome do sistema → senão
  `@sparticuz/chromium` (npm) inflado → shim NSS compilado a partir dos
  símbolos não resolvidos do próprio binário → smoke test CDP. Remotion recebe
  `--browser-executable` por `scripts/run-remotion.mjs`.
- Regra nova: **nunca depender de download da remotion.media para provar vídeo;
  browser ausente se resolve por npm + shim, e o gate só libera com pixel.**
- Check: `npm run browser` (grava `out/browser/env.json`) + `npm run proof`.

### 2026-12-16 — G0: `chromium --screenshot` trava, mas o binário renderiza
- Sintoma: `--screenshot`, `--dump-dom`, `--single-process`, `--use-angle=swiftshader`
  estouravam timeout (~25–90 s), log com `Network service crashed` e
  `GPU process exited (exit_code=15)` — parecia binário quebrado.
- Causa raiz: o CLI de screenshot do Chrome headless novo não sobrevive neste
  container; **CDP** (o caminho que o Remotion usa) funciona normalmente.
- Correção: testar por CDP (`Page.navigate` + `Page.captureScreenshot`) com
  timeout curto; foi assim que o smoke passou (320x200, texto e cor pintados).
- Regra nova: **teste de fumaça de browser é CDP, nunca `--screenshot`.**
- Check: `node scripts/setup-browser.mjs` (seção smoke).

### 2026-12-16 — NSS: `ldd` não vê libs dlopen'ed
- Sintoma: `ldd` acusava só 3 libs faltando (`libnspr4`, `libnss3`,
  `libnssutil3`); um stub com a lista "óbvia" de símbolos ainda quebrava em
  `SECITEM_AllocItem, version NSS_3.2`.
- Causa raiz: o loader exige **nome + versão** de cada símbolo. A lista tem que
  sair do próprio executável (`objdump -T`: 43 símbolos, 7 nós de versão).
- Correção: um `.c` com todos os símbolos e um *version script* em cadeia
  (`NSS_STUB_BASE` → `NSS_3.2` → … → `NSS_3.30`), compilado para cada lib.
- Regra nova: **shim de lib se deriva do binário (símbolo + versão), nunca de
  `grep` no código.**
- Check: `node scripts/setup-browser.mjs --force` (relata nº de símbolos/nós).

### 2026-12-16 — L2: enquadramento era checado só em `scale=1`
- Sintoma: no still do frame 190 a Mia aparecia cortada na borda direita; o
  `check-layout` dizia APROVADO.
- Causa raiz: L2 comparava `worldToFrame(x)` com 0..1080 sem aplicar a
  transformada da câmera (`push` 1,22× amplia e corta quem está em |x| grande).
- Correção: L2 varre **todo frame** do beat aplicando `cameraFor` (mesma função
  do render) e exige margem de 16 px; posições/câmera foram recalculadas
  (personagens a ±1,05 m; `pan` e `pull` mais suaves).
- Regra nova: **checagem de enquadramento é sempre pós-câmera, frame a frame.**
- Check: `node scripts/check-layout.mjs` (linhas `L2 beat ...: folga mín.`).

### 2026-12-16 — G5/SafeCaption: palavra ativa escalada invadia a vizinha
- Sintoma: no render, a legenda saía `Parte 2?Comentaai` com as duas últimas
  palavras sobrepostas.
- Causa raiz: `transform: scale()` em `inline-block` cresce por cima do vizinho
  — o layout não reflow.
- Correção: pop vertical (`scaleY` + `transform-origin: 50% 100%`), margem 11 px.
- Regra nova: **destaque de legenda nunca escala horizontalmente.**
- Check: stills do G7 (frame 430) + inspeção do crop da legenda.

### 2026-12-16 — S4: pose que pula era lida como "pé flutuando"
- Sintoma: frames 260/300 reprovavam com "sapato em y=1232 (chão 1250)".
- Causa raiz: `shock` tem `jump = sin(π·poseT)·20` unidades — o personagem pula
  de propósito; a prova de pixel assumia pé sempre plantado. O número do pulo
  vivia só dentro do componente.
- Correção: `src/characters/poses.ts` (`poseLiftUnits`) virou fonte única usada
  pelo render **e** pelo `check-stills`; S4 aceita a folga da pose.
- Regra nova: **número de pose que o verificador precisa tem que ser exportado,
  não duplicado.**
- Check: `npm run check:stills`.

### 2026-12-16 — L3: retângulo do oclusor digitado à mão não casava com o still
- Sintoma: o patch de oclusão caía sobre o armário e escondia o tronco do
  personagem (parecia recorte quebrado).
- Causa raiz: `COLUNA` estava em `x0 -1,41 .. x1 -0,99`, mas o `.sculta` põe a
  coluna em `center -1,45` com largura 0,42 → `-1,66 .. -1,24`.
- Correção: derivar `x0/x1` de `center ∓ largura/2` do próprio `.sculta`.
- Regra nova: **retângulo de oclusor vem do `.sculta`, nunca de estimativa.**
- Check: `node scripts/check-layout.mjs` + still do beat onde o personagem
  passa atrás do oclusor.

### 2026-12-17 — G8: vídeo "aprovado" que não abria em player comum
- Sintoma: `ffprobe` dava 1080x1920 h264 60 s e o gate passava, mas o arquivo
  saía `pix_fmt=yuvj420p` / `color_range=pc` — em decoder que ignora a tag
  full-range o preto lava e o vídeo "não abre".
- Causa raiz: o G8 checava só codec/duração/frame; o compositor do Remotion
  escreve full-range e o `--pixel-format=yuv420p` não muda isso.
- Correção: `scripts/finalize-video.mjs` no G8 — converte para yuv420p + tv
  com `accurate_rnd+full_chroma_int`, faststart, e prova PSNR (6 frames
  amostrados, pixel a pixel) comparando entrega × master.
- Extra: o ffmpeg do compositor **não tem o filtro `psnr`** (build enxuto);
  a medição é feita no Node, não com `-lavfi psnr`.
- Regra nova: **gate de vídeo só aprova o ARQUIVO DE ENTREGA (yuv420p/tv,
  faststart, PSNR ≥ 40 dB vs master) — nunca o output cru do compositor.**
- Check: `npm run finalize -- <master>` + G8 do `render-proof.sh`.

---

## Modelo para a próxima entrada

```md
### AAAA-MM-DD — <gate/ID>: <sintoma>
- Sintoma:
- Causa raiz:
- Correção:
- Regra nova: **...**
- Check: `...`
```

### 2026-12-17 — G9: vídeo APROVADO e mudo (a entrega não tinha áudio)
- Sintoma: `cidade-entrega.mp4` passou em G0..G8 com nota máxima e não tinha
  **nenhuma** faixa de áudio. Player toca, imagem impecável, zero retenção.
- Causa raiz: `public/audio/` só tinha um README. O beat map declarava `sfx[]` e
  `narration`, mas nada ligava esses dados a `<Audio>`; e o `finalize-video.mjs`
  passava `-an` (strip de áudio) para "limpar" o arquivo de entrega.
- Correção: `scripts/make-audio.mjs` sintetiza bed + 7 SFX; locução TTS por beat
  em `public/audio/vo/<historia>/<beat>.mp3`; `AudioTimeline` mixa trilha (com
  ducking), cues e voz pelo mesmo beat map; `finalize` reencoda AAC e reprova se
  faltar áudio.
- Regra nova: **nenhum gate de vídeo aprova arquivo sem faixa de áudio — e
  `narration` sem `vo/<beat>.mp3` é falha, não "pendência".**
- Check: `node scripts/check-audio.mjs` (G9) e G8 exige `aac` no ffprobe.

### 2026-12-17 — G7: reveal "chapado" (vão preto absoluto + olho de 1 ponto)
- Sintoma: no beat de reveal o vão da porta era um retângulo preto puro e os
  olhos eram um ponto coral de ~21 px, sem brilho: lia como recorte, não como
  passagem escura.
- Causa raiz: `vao` com `color=(0.02,0.02,0.04)` e **sem `emissive`**; olhos com
  `sphere(0.075)`; e o render `front` do Sculta é **ortográfico** — não existe
  perspectiva para dar profundidade, então preto chapado não tem salvação.
- Correção: emissivo baixo no vão (0.020/0.035/0.070), soleira neon no chão
  como fonte de luz visível, olhos r=0.085 e bloom aditivo por frame
  (`StageDef.glow` + `mix-blend-mode: screen`) por cima do still.
- Regra nova: **área "escura" de cena precisa de emissivo mínimo mensurável +
  uma fonte de luz visível no quadro; olho/brilho só existe com halo.**
- Check: G7 (stills) + leitura de luminância do vão no still; G6 confere que o
  emissivo está no `.sculta`.

### 2026-12-17 — L4/L5: ~35% de rodapé vazio abaixo da legenda
- Sintoma: personagem ocupava ~27% da altura e o terço de baixo do frame era
  chão preto sem textura até a UI do TikTok.
- Causa raiz: `STAGE.floorY=1250` + `floorDrop=0.4` empurravam a laje e a
  legenda para cima; `CAPTION_BAND` com 190 px de altura reservada; e sob o
  chão não havia nada desenhado (o still só cobria até a linha do piso).
- Correção: `ppm 280→300`, `floorY 1250→1378`, `floorDrop 0.40→0.14`,
  `CAPTION_BAND` 190→156 e **piso em perspectiva** (`NEAR_FLOOR_LINES` +
  poças de luz + degradê) desenhado dentro da câmera.
- Regra nova: **o espaço entre os pés e a legenda ≤ 60 px, e nada de banda de
  piso sem textura: todo chão visível tem perspectiva/vignette.**
- Check: `node scripts/check-layout.mjs` (L4/L5) + still de G7 no terço inferior.

### 2026-12-17 — G7/G9: história nova com personagem novo reprovou em 4 gates por metadado
- Sintoma: "O Urso na Cozinha" compilava e renderizava, mas caía em S3 (personagem
  invisível), S4 (sapato borrado) e A8/A9 (cast/áudio) antes de qualquer juízo
  artístico.
- Causa raiz: (1) paleta do CAST não era a cor REAL do componente; (2) S4 contava
  qualquer pixel "cor de sapato" até 220 px acima do chão — borda de móvel e
  mancha de luz entravam; (3) A8 lia `proportions: BASE_PROPS` como se fosse um
  personagem do CAST; (4) A9 tentava abrir caminho com `${...}` como se fosse
  literal.
- Correção: paleta do urso = cores desenhadas; S4 exige região sólida (vizinho
  horizontal igual) e janela de 90 px; A8 varre também `src/stories/*.ts`; A9
  valida o DIRETÓRIO quando o caminho é dinâmico (o G9 valida beat a beat).
- Regra nova: **personagem novo = ficha + aspecto + gates de pixel na MESMA
  rodada; gate que mede cor tem de ler a cor que o componente desenha.**
- Check: `node scripts/check-stills.mjs --story cozinha` + `node scripts/audit-code.mjs`.
