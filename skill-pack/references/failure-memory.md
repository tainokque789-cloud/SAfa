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
