# SAfa — Skill: mini-histórias TikTok com stickman + cenário 3D (Sculta)

Skill de produção **completa e executável** para transformar um roteiro curto em
vídeo vertical de 15–45 s: stickmen estilizados com identidade visual fixa,
cenários 3D determinísticos construídos no [Sculta](https://github.com/wrong-nebula/sculta),
composição 2D-em-3D com oclusão real, edição rítmica e narração que prende —
tudo verificado por portões determinísticos antes do render final.

A skill vive em **[`skill-pack/`](skill-pack/)**.

| Documento | O que contém |
|---|---|
| [`skill-pack/SKILL.md`](skill-pack/SKILL.md) | a skill: fluxo do roteiro ao vídeo, pipeline, regras TikTok, self-healing, memória de falhas, roteamento |
| [`skill-pack/references/styles-guide.md`](skill-pack/references/styles-guide.md) | design do stickman, integração 2D sobre 3D, safe zones, ritmo de edição/narração |
| [`skill-pack/references/verification.md`](skill-pack/references/verification.md) | contrato dos gates (G0–G9) e IDs de check (A#, L#) |
| [`skill-pack/references/failure-memory.md`](skill-pack/references/failure-memory.md) | memória append-only de falhas reais → regras permanentes |
| [`skill-pack/assets/templates/`](skill-pack/assets/templates/) | templates SDD: `spec.md`, `plan.md`, `tasks.md` |
| [`skill-pack/examples/`](skill-pack/examples/) | roteiro de entrada + spec/plan/tasks preenchidos do exemplo |

## O que já está pronto e provado

Exemplo ponta a ponta: **"A Porta que Não Devia Abrir"** (15 s, 450 frames) —
roteiro cru → SDD → 3 cenários 3D → calibração medida → composição → provas.

```
✓ door-closed  13 partes, 200 vértices, 15 contatos   (--strict, água-tight)
✓ door-open    16 partes, 1172 vértices
✓ room         12 partes, 1604 vértices
[calibrate] 176,00 px/m · origem (1024, 1439) · contraprova de espessura 5,3%
[calibrate --verify] door-open e room: drift 0,000%
[check:bbox] 3/3 cenas aprovadas
[check:layout] APROVADO — pés no chão, ninguém fora do quadro, oclusão exercitada
[audit] APROVADO — A1–A12, 0 erro, 0 warning
[proof] APROVADO — G7 PASS (prova de pixel) · G7b PASS (determinismo)
[proof] G8 PASS — 1080x1920 h264 15,000 s (15 s) e 60,000 s (1 min)
```

Artefatos: `skill-pack/public/models/*.glb`, `skill-pack/public/stills/*-front.png`
(com alfa), `skill-pack/out/sculta/` (render cru, iso, blueprint SVG),
`skill-pack/out/proof/layout-frame-*.png` (prova visual com caixas).

## Rodando

```bash
cd skill-pack
npm install

npm run sculta:scene -- scenes/door-closed.sculta --calibrate   # 3D + still + alfa
npm run sculta:scene -- scenes/door-open.sculta scenes/room.sculta
npm run calibrate -- --verify out/sculta/room-front.png          # mesma escala?
npm run check:bbox      # manifold, envelope, apoios
npm run check:layout    # 2D-em-3D sem browser (+ sheets em out/proof/)
npm run audit           # determinismo, beats, safe zones, cast
npm run browser         # Chrome p/ Remotion: sistema → @sparticuz/chromium (npm)
npm run proof           # G0–G9 + G7b (determinismo) + vídeo de 15 s
npm run proof:cidade    # mesmo pipeline para o vídeo de 1 min
npm run render          # vídeo final em out/video/proof.mp4
npm run render:cidade   # vídeo de 1 min em out/video/cidade.mp4
```

> **Vídeo sem Chrome instalado**: `npx remotion browser ensure` baixa o headless
> shell de `remotion.media`, que é bloqueado em rede restrita. `npm run browser`
> (`scripts/setup-browser.mjs`) contorna: usa Chrome do sistema, ou instala
> `@sparticuz/chromium` do registry npm e gera um *shim* das libs NSS a partir
> dos símbolos que o próprio binário exige — e só libera o gate depois de um
> smoke test CDP que exige **pixels pintados**. Foi assim que G7/G8 passaram a
> rodar aqui, sem máquina externa. Detalhe: `skill-pack/SKILL.md` §3.9.
>
> Se nem isso existir, G7/G8 ficam `SKIP` escrito no relatório — nunca "verde
> falso". A prova visual alternativa é `npm run check:layout`.

## Como a skill evita os erros clássicos

* **Stickman flutuando** → `calibrate.mjs` mede px/m e a origem do mundo no
  próprio render (régua: rodapé neon em z=0); `check:layout` L1 reprova pé fora
  do chão.
* **Personagem "crescendo" entre cenas** → envelope único para todas as cenas;
  `check:bbox` G2 + `calibrate --verify` provam o mesmo enquadramento.
* **2D sem oclusão** → patches recortados do próprio still, declarados em
  coordenadas de mundo (`src/scenes/stage.ts`); L3 exige que a oclusão aconteça.
* **Legenda na UI do TikTok** → `CAPTION_BAND` + `SafeCaption` + audit A6/A7 + L5.
* **Animação que pisca** → audit A1 proíbe `Math.random`, `Date`, timers,
  `useEffect`; render com `concurrency 1` e `yuv420p`.
* **"Consertei escondendo o erro"** → self-healing com teto de 3 ciclos, checks
  que não podem ser afrouxados, memória append-only de falhas.

## Estrutura do repositório

```
README.md              este arquivo
skill-pack/            a skill completa (SKILL.md, references, templates, src, scenes, scripts)
  src/                 Remotion: tokens, timing, cast, Stickman, Scene3D, SafeCaption...
  scenes/              cenários Sculta + envelope.json (contrato de escala)
  scripts/             audit, check-bbox, check-layout, check-stills, calibrate,
                       key-still, setup-browser, run-remotion, render-proof.sh
  public/              stills com alfa, .glb, áudio
  out/                 renders, provas, relatórios
```
