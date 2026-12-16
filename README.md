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
[proof] APROVADO — G7/G8 SKIP (ambiente sem browser; declarado no relatório)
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
npm run proof           # G0–G9, relatório em out/proof/report.md
npm run render          # vídeo final (precisa de Chrome/ffmpeg)
```

> **Vídeo**: o render do Remotion exige o Chrome Headless Shell, baixado na
> primeira execução. Neste ambiente a rede bloqueia esse download, então G7/G8
> aparecem como `SKIP` — nunca como "verde falso". A prova visual possível aqui
> é `npm run check:layout` (sheets com caixas de personagem, oclusores, faixas de
> legenda/título e a linha do chão).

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
  scripts/             audit-code, check-bbox, check-layout, calibrate, key-still, *.sh
  public/              stills com alfa, .glb, áudio
  out/                 renders, provas, relatórios
```
