# Contrato de verificação

Referência rápida dos **gates** (G#) e **IDs de check** (A#, L#, G1–G6 do bbox).
Se um número aqui divergir do código, o código vence — e o documento é corrigido
no mesmo commit.

---

## 1. Portões do `render-proof.sh`

`--story porta|cidade|cozinha` escolhe a história (15 s / 1 min / 70 s). Composição, frames de
prova e **duração esperada** são lidos do beat map compilado, não digitados.

| Gate | Nome | Comando | Exit != 0 quando |
|---|---|---|---|
| G0 | ambiente | `node -v`, `npx sculta-3d version` | falta Node ou Sculta |
| G1 | tipos | `npx tsc --noEmit` | qualquer erro TS |
| G2 | geometria | `scripts/sculta-scene.sh` + `check-bbox.mjs` | exit 3 (manifold), prop fora do envelope, peça flutuante, interseção não permitida, parte sem material |
| G3 | calibração | `calibrate.mjs` | régua não encontrada, espessura incoerente (>35%), origem descentralizada, cenas divergentes |
| G4 | alfa | `key-still.mjs --all` | still sem geometria detectável |
| G5 | layout | `check-layout.mjs --sheet` | pé fora do chão, personagem fora do quadro, legenda/piso, oclusão nunca exercitada, alfa inconsistente |
| G6 | código | `audit-code.mjs` | qualquer A1–A12 |
| G7 | stills + pixel | `remotion still` + `check-stills.mjs` | frame quebrado, PNG chapado, personagem ausente, pé fora do chão na imagem (S1–S5) |
| G7b | determinismo | 2 renders de frames 0–9 (`--sequence`) | qualquer byte diferente entre as duas execuções |
| G8 | vídeo + entrega | `remotion render` → `finalize-video.mjs` → `ffprobe` | duração ≠ esperada, frame ≠ 1080x1920, codec ≠ h264, **pix_fmt ≠ yuv420p, color_range ≠ tv**, **entrega sem faixa de áudio**, PSNR da entrega < 40 dB |
| G9 | áudio (roda **antes** do G8) | `make-audio.mjs` + `check-audio.mjs` | trilha ausente/curta, beat com `narration` sem `vo/<beat>.mp3`, voz que não cabe no beat, SFX declarado sem arquivo, > 6 s sem voz nem SFX |
| G10 | relatório | geração de `out/proof/report.md` | — |

Regra: **G7/G8 em SKIP não é aprovação de vídeo**, é ausência de ambiente. O
relatório sempre explicita — mas SKIP deixou de ser inevitável: `npm run browser`
monta Chrome utilizável sem `remotion.media` (sistema → `@sparticuz/chromium` via
npm → shim NSS do próprio binário → smoke test CDP). Detalhe em `SKILL.md` §3.9.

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
| L2 | personagem inteiro dentro do frame em **todo frame** e **sob a transformada da câmera** (`cameraFor`: push/pull/pan/punch/shake) |
| L3 | existe pelo menos um frame com oclusão ativa (profundidade × oclusor) |
| L4 | still cobre a largura do frame; piso acima da UI inferior |
| L5 | legenda abaixo do piso e acima da UI; título dentro da faixa |
| L6 | personagens não se fundem (distância mínima por silhueta) |
| L7 | título cabe em ≤ 3 linhas |
| L8 | still RGBA com alfa recortado e bbox == `blankBox` |
| L9 | stills e `.glb` existem; todo cenário usado no beat map existe |
| L10 | **palco ocupa o quadro**: piso abaixo de 70% da altura e ≤ 60 px entre os pés e a legenda (impede o "rodapé vazio") |

Com `--sheet`, gera `out/proof/layout-<história>-XXXX.png`: still + caixas de
personagem (verde) + oclusores (amarelo) + faixas de título/legenda + linha do
chão (branco) + área da UI (vermelho).

---

## 4.1 `finalize-video.mjs` (render → arquivo de entrega)

O compositor do Remotion entrega **`yuvj420p` com `color_range=pc`** (full
range). É H.264 legal, mas decoder que ignora a tag `pc` mostra preto lavado —
o clássico "o vídeo não abre / está estourado". `finalize-video.mjs`:

1. converte para **`yuv420p` + `color_range=tv`** com
   `scale=out_range=limited:flags=accurate_rnd+full_chroma_int+full_chroma_inp`
   (sem esses flags o cenário noturno ganha banding);
2. re-encoda h264 `-tune animation -crf 15`, `-movflags +faststart` (começa a
   tocar antes de baixar tudo) e sem áudio;
3. **prova** que a entrega é o master: amostra 6 frames dos dois arquivos e
   compara pixel a pixel (**PSNR ≥ 40 dB**; o ffmpeg do compositor não tem o
   filtro `psnr`, então a conta é feita no Node);
4. reprova se `pix_fmt`/`color_range`/frame/duração/nº de frames divergirem.

Rodado no G8; sozinho: `npm run finalize -- out/video/x.mp4 --out entrega.mp4`.

---

## 4.2 `check-stills.mjs` (prova de PIXEL nos stills)

G7 sai com exit 0 mesmo se o PNG vier preto. Este script lê os pixels de
`out/stills/proof-frame-*.png` e exige, por frame:

| ID | Verifica |
|---|---|
| S1 | PNG é 1080x1920 (frame do vídeo, não crop) |
| S2 | imagem pintada (≥ 64 buckets de cor; não é cor chapada) |
| S3 | cada personagem do beat aparece (≥ 120 px da cor da roupa; silhueta escura é provada por px claros no corpo) |
| S4 | sapato encosta no chão `y=1250 ± 8` — com folga igual ao pulo da pose (`poseLiftUnits`, fonte única com o render) |
| S5 | neon do rodapé cruza a linha do piso (ainda é o still certo) |
| S6 | **vão da porta aberta**: luminância média entre 3 e 70, ≤ 55% de pixels pretos e ≥ 120 px de "olho aceso" (impede o reveal chapado) |

`--story cidade` e `--story cozinha` usam o beat map da história (mesmos
checks; o beat map é resolvido por `--story`, nunca fixo no código). Escreve
`out/proof/stills.json`. A geometria esperada vem do **mesmo** código
compilado que o render usa (`tokens`, `timing`, `stage`, `CameraRig`), nunca de
números digitados.

---

## 4.3 `check-audio.mjs` (G9 — o vídeo não pode sair mudo)

Render com nota máxima e **sem faixa de áudio** é defeito de entrega, não
detalhe. O gate prova, sem render:

| ID | Verifica |
|---|---|
| A1 | `public/audio/bed.mp3` existe e cobre a duração da história |
| A2 | todo beat tem `public/audio/vo/<historia>/<beat>.mp3` e o clipe **cabe** no beat |
| A3 | todo nome em `beat.sfx[]` existe em `public/audio/sfx/` |
| A4 | beat com `narration` não vazio tem locução (pega beat novo esquecido) |
| A5 | nenhum trecho > 6 s sem voz nem SFX |

A trilha e os SFX são sintetizados por `scripts/make-audio.mjs` (Node + PRNG de
semente fixa → MP3 com o ffmpeg do compositor; o build dele não tem `anoisesrc`
nem `aevalsrc`). A voz é TTS de qualidade, uma por beat. `AudioTimeline` mixa
trilha (ducking 0,42× sob a voz), cues e voz a partir do **mesmo** beat map que
desenha o vídeo, e `finalize-video.mjs` reencoda AAC e reprova entrega sem
áudio.

---

## 5. Evidência: o que colar no relatório

```bash
npm run proof 2>&1 | tail -20      # tabela de gates
npm run check:layout -- --json     # números do layout
node scripts/audit-code.mjs --json # lista de erros/warnings por ID
npm run check:stills               # S1–S5 por frame (out/proof/stills.json)
node scripts/setup-browser.mjs     # browser + smoke CDP (out/browser/env.json)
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
| `L2 ... sai do frame no frame N` | posição/câmera: o push amplia e corta a silhueta — corrija `x`/`scale`, não a margem |
| `S4 ... pé flutuando` | ou a pose pula (ver `poseLiftUnits`) ou `heightM`/`floorY` divergiram |
| `S3 ... quase invisível` | personagem atrás de prop grande, cor da roupa igual ao fundo, ou o beat não desenha o personagem |
| `G7b frames divergiram` | alguém leu relógio/aleatório: A1 do audit pegou ou passou batido |
| `browser NÃO está pronto` | ver `out/browser/env.json`: libs, shim ou smoke CDP |

---

## 7. O que **não** é permitido fazer para "passar"

* `--no-strict` no Sculta, `--quick` para esconder falha (o `--quick` existe para
  rodar rápido, não para aprovar sem vídeo).
* Aumentar tolerância numérica de check (ex.: `EPS` do envelope, tolerância do
  `thicknessErr`) sem registrar a causa em `failure-memory.md`.
* Comentar/remover um check, ou adicionar `| true` em script.
* Trocar `depth`/`ppm`/`floorY` sem recalibrar e revalidar layout.
* Declarar APROVADO com G7/G8 em SKIP e chamar isso de "vídeo verificado".
* Trocar `remotion browser ensure` por "rode na sua máquina" quando o download
  está bloqueado — o caminho `npm run browser` existe e é determinístico.
* Escalar palavra da legenda com `scale()` (cresce por cima da vizinha);
  o pop é vertical (`scaleY`) justamente para não invadir o vizinho.
