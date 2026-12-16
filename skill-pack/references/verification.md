# Contrato de verificação

Referência rápida dos **gates** (G#) e **IDs de check** (A#, L#, G1–G6 do bbox).
Se um número aqui divergir do código, o código vence — e o documento é corrigido
no mesmo commit.

---

## 1. Portões do `render-proof.sh`

| Gate | Nome | Comando | Exit != 0 quando |
|---|---|---|---|
| G0 | ambiente | `node -v`, `npx sculta-3d version` | falta Node ou Sculta |
| G1 | tipos | `npx tsc --noEmit` | qualquer erro TS |
| G2 | geometria | `scripts/sculta-scene.sh` + `check-bbox.mjs` | exit 3 (manifold), prop fora do envelope, peça flutuante, interseção não permitida, parte sem material |
| G3 | calibração | `calibrate.mjs` | régua não encontrada, espessura incoerente (>35%), origem descentralizada, cenas divergentes |
| G4 | alfa | `key-still.mjs --all` | still sem geometria detectável |
| G5 | layout | `check-layout.mjs --sheet` | pé fora do chão, personagem fora do quadro, legenda/piso, oclusão nunca exercitada, alfa inconsistente |
| G6 | código | `audit-code.mjs` | qualquer A1–A12 |
| G7 | stills | `remotion still` | frame quebrado / asset ausente (SKIP sem browser) |
| G8 | vídeo | `remotion render` + `ffprobe` | duração ≠ 15 s, formato divergente (SKIP sem browser) |
| G9 | relatório | geração de `out/proof/report.md` | — |

Regra: **G7/G8 em SKIP não é aprovação de vídeo**, é ausência de ambiente. O
relatório sempre explicita.

---

## 2. `audit-code.mjs` (A1–A12)

| ID | Severidade | Verifica |
|---|---|---|
| A1 | erro | APIs não determinísticas em `src/` (`Math.random`, `Date.now`, `new Date`, `performance.now`, `fetch`, `setTimeout`, `setInterval`, `useEffect`, `delayRender`) |
| A2 | erro | URL remota / fonte web em código |
| A3 | erro | beats contíguos de 0 a `DURATION_FRAMES`, sem buraco/sobreposição |
| A4 | erro/warn | beat com `narration`, `caption`, `camera`, `actions`; legenda ≤ 52 chars; palavras cabendo no tempo (~2,8 pal/s) |
| A5 | erro | `Composition` usa `DURATION_FRAMES`/`FPS`/`WIDTH`/`HEIGHT` |
| A6 | erro | 9:16 + `CAPTION_BAND`/`TITLE_BAND` dentro das safe zones |
| A7 | erro | cada linha de legenda cabe na largura segura (mesma conta do `SafeCaption`) |
| A8 | erro/warn | `CAST` completo (paleta hex, hair/outfit/accessory, `heightM` 1,2–2,1) e todo `characterId` existente |
| A9 | erro | todo `staticFile()`/`stills/...` existe em `public/` |
| A10 | erro/warn | calibração válida e coerente |
| A11 | warn | `remotion.config.ts` determinístico (yuv420p, concurrency) |
| A12 | erro/warn | cena `.sculta` com chão, partes nomeadas, material por parte, wrapper com `--strict/--scene` |

## 3. `check-bbox.mjs` (geometria)

| ID | Verifica |
|---|---|
| G0 | `eval --strict --scene --critique` exit 0 |
| G1 | água-tight, sem aresta não-manifold, sem borda aberta, sem NaN |
| G2 | cena dentro do envelope **e** preenchendo o envelope (parede/chão) |
| G3 | parte de referência (`rodape`) em z=0, 10 m, centrada |
| G4 | parte de chão terminando em z=0 |
| G5 | nenhuma interpenetração fora de `allowedIntersections` |
| G6 | toda parte apoiada em algo (nada flutuando) |

## 4. `check-layout.mjs` (2D-em-3D, sem browser)

| ID | Verifica |
|---|---|
| L1 | pé do personagem em `STAGE.floorY`; cabeça não colada no topo |
| L2 | personagem inteiro dentro do frame em todo beat |
| L3 | existe pelo menos um frame com oclusão ativa (profundidade × oclusor) |
| L4 | still cobre a largura do frame; piso acima da UI inferior |
| L5 | legenda abaixo do piso e acima da UI; título dentro da faixa |
| L6 | personagens não se fundem (distância mínima por silhueta) |
| L7 | título cabe em ≤ 3 linhas |
| L8 | still RGBA com alfa recortado e bbox == `blankBox` |
| L9 | stills e `.glb` existem; todo cenário usado no beat map existe |

Com `--sheet`, gera `out/proof/layout-frame-XXX.png`: still + caixas de
personagem (verde) + oclusores (amarelo) + faixas de título/legenda + linha do
chão (branco) + área da UI (vermelho).

---

## 5. Evidência: o que colar no relatório

```bash
npm run proof 2>&1 | tail -20      # tabela de gates
npm run check:layout -- --json     # números do layout
node scripts/audit-code.mjs --json # lista de erros/warnings por ID
```

Nunca relate "está funcionando" sem uma dessas saídas.

---

## 6. Interpretando falhas

| Mensagem | Leitura |
|---|---|
| `exit 3` no Sculta | invariante de manifold: geometria inválida, não é aviso |
| `WT=ng` / `NM>0` | peça não água-tight: refazer a construção (não "consertar" no export) |
| `G2 porta (...): vaza o envelope` | auto-enquadramento vai mudar → recalibrar tudo |
| `G5 a interpenetra b` | z-fighting/sombra errada → clearance ou `add()` |
| `G6 x não toca em nada` | prop flutuando: apoiar via `on()`/`align()` |
| `espessura do rodapé ... erro >35%` | vista não ortográfica ou rodapé com tamanho errado |
| `calibrate --verify ... drift` | cena com outro enquadramento: prop fora do envelope |
| `L3 nenhum personagem passa atrás` | a integração 2D/3D não está sendo exercitada (e não foi provada) |
| `L8 ... bbox opaco != blankBox` | keying errado ou still de outra cena |
| `A1 API proibida` | determinismo quebrado: remover, não isolar |
| `A7 linha ... não cabe` | encurtar legenda (não reduzir fonte abaixo de 46 px) |

---

## 7. O que **não** é permitido fazer para "passar"

* `--no-strict` no Sculta, `--quick` para esconder falha (o `--quick` existe para
  rodar rápido, não para aprovar sem vídeo).
* Aumentar tolerância numérica de check (ex.: `EPS` do envelope, tolerância do
  `thicknessErr`) sem registrar a causa em `failure-memory.md`.
* Comentar/remover um check, ou adicionar `| true` em script.
* Trocar `depth`/`ppm`/`floorY` sem recalibrar e revalidar layout.
* Declarar APROVADO com G7/G8 em SKIP e chamar isso de "vídeo verificado".
