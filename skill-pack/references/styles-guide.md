# Guia de estilo — stickman estilizado sobre cenário 3D

Este guia é a **lei de arte** da skill. Quando o código e este documento
divergem, um dos dois está errado: corrija o código ou registre a mudança em
`failure-memory.md`. Números aqui são os mesmos de `src/styles/tokens.ts`.

---

## 1. O stickman estilizado

### 1.1 Princípio

Stickman **não é boneco pobre**: é uma gramática. Cabeça redonda, tronco, quatro
membros com articulação visível, roupa sugerida por cor e silhueta. O que faz
parecer "bem feito" não é detalhe — é **consistência + expressão + peso**.

Regra de ouro: **um personagem = uma ficha imutável**. `CharacterConfig` define
paleta, cabelo, roupa, acessório, proporções e altura. O componente
`Stickman.tsx` só articula e expressa. Se você se pegar passando `color` por
prop avulsa dentro de uma cena, pare: isso é bug de identidade.

### 1.2 Proporções (viewBox 200×340, pés em y=340)

| Parte | Valor | Leitura |
|---|---|---|
| Raio da cabeça | 26 (24 em personagens menores) | cabeça grande = leitura fácil em tela pequena |
| Tronco | 78 | ~3 cabeças de corpo total (estilizado, não realista) |
| Braço (superior/antebraço) | 34 / 30 | antebraço mais curto dá agilidade ao gesto |
| Perna (coxa/canela) | 40 / 38 | pernas ligeiramente mais curtas que a soma dos braços |
| Espessura do membro | 13 (12 em personagens pequenos) | membro fino = rápido; grosso = pesado |
| Altura no mundo | 1,75 m (1,68 m MIA) | 490 px no frame a `ppm=280` |

Diferença entre personagens = **silhueta**, não só cor: MIA tem cabeça menor e
membro mais fino (leve), SOMBRA é bloco escuro sem cabelo (ameaça).

### 1.3 Paleta (regras)

1. **Uma cor dominante por personagem** (REX vermelho, MIA verde, SOMBRA preto).
2. Cabelo com **saturação alta e tom frio/quente oposto** à roupa (REX: moicano
   azul sobre moletom vermelho).
3. Calçado sempre **claro** ou **contrastante** — é o que ancora o pé no chão.
4. `accent` é a cor de brilho/detalhe (fone, óculos, cordão) e aparece em ≤ 15%
   da área do personagem.
5. **Nunca** duas cores com o mesmo valor de luminância em áreas adjacentes
   (some no celular). Contraste mínimo de 25% entre camadas vizinhas.
6. Personagens novos: copie a estrutura de `cast.ts` e ajuste **paleta + cabelo
   + roupa + acessório**; mantenha as proporções base para o elenco parecer do
   mesmo universo.

### 1.4 Cabelo e acessórios

8 penteados: `mohawk`, `spiky`, `bun`, `long`, `ponytail`, `cap`, `curly`,
`bald`. 5 acessórios: `headphones`, `backpack`, `glasses`, `scarf`, `none`.

Regras de desenho (é aqui que "o cabelo some" quando muda de pose):

* Todo cabelo é desenhado **em coordenadas relativas à cabeça** (`sk.head` +
  raio), nunca em coordenadas absolutas do viewBox.
* Cabelo **atrás** do rosto (coque, rabo) é desenhado antes da cabeça; franja e
  topete depois. Nunca dependa de `clipPath` que mude com a pose.
* Acessório de cabeça (fone, boné) é desenhado **depois** do cabelo, com o mesmo
  centro — assim nunca "flutua" em pose inclinada.
* Mudança de figurino só com motivo no roteiro (`[MUDANÇA DE FIGURINO: beat X]`
  no `spec.md`) e via **ficha nova**, nunca mutando a existente.

### 1.5 Expression sheet (10 expressões)

| Expressão | Uso típico | Traço |
|---|---|---|
| `neutral` | reação padrão | olhos-ponto, boca reta |
| `focus` | decisão, caminhada | olhos em meia-lua, sobrancelha baixa |
| `surprised` | informação nova | olhos grandes, boca pequena aberta |
| `shocked` | revelação | olhos enormes, pupila pequena, boca aberta |
| `smirk` | deboche (MIA) | um olho semicerrado, boca torta |
| `angry` | advertência | sobrancelhas em V, boca curta |
| `sad` | perda/frustração | olhos caídos, boca curva para baixo |
| `happy` | vitória/punchline | olhos em arco, sorriso |
| `deadpan` | humor seco | olhos retos, boca reta, sem sobrancelha |
| `sleepy` | cansaço/abertura | pálpebra pesada |

Regra de ritmo: **troque expressão a cada batida significativa**, nunca duas
expressões no mesmo beat. Se o beat tem duas emoções, são dois beats.

### 1.6 Poses e movimento

8 poses: `idle`, `walk`, `run`, `point`, `shock`, `celebrate`, `wave`, `crouch`.

* Idle tem **respiração** (seno de 60 frames) e micro-balanço — parado não é
  congelado.
* Caminhada é função do frame (`frame / período`), não de estado. Período ~24
  frames para passo natural a 30 fps.
* Peso: ao apontar, o quadril desloca para trás; ao celebrar, sobe e cai.
  Movimento sem deslocamento de quadril lê como "boneco de posto".
* Transições: **nunca** interpole poses por `t` linear. Troque de pose no frame
  do corte ou use 4–6 frames de "snap" (easeOutBack) — stickman é cartunesco.

---

## 2. Integração 2D sobre 3D

### 2.1 As quatro leis

1. **Mesma escala**: o still e o stickman usam o mesmo `ppm`. Quem manda é
   `stageImageRect()` — nunca posicione imagem "a olho".
2. **Mesmo chão**: o pé do stickman fica exatamente em `worldToFrame(x, 0).y`
   (`STAGE.floorY`). O chão do cenário está em z=0 por contrato.
3. **Mesma câmera**: a transformação (translate/scale) é aplicada ao **container**
   que contém still + personagens. Se um deles escapar do container, o 2D
   "descola" no zoom.
4. **Mesma profundidade**: oclusão vem de `depth` (0 = fundo, 1 = câmera) e é
   resolvida por patch de pixel, não por z-index chutado.

### 2.2 Oclusão sem gambiarra

```ts
// stage.ts — o retângulo é declarado em coordenadas de MUNDO
{id: 'coluna', x0: -1.41, x1: -0.99, z0: 0, z1: 5, depth: 0.9}
```

`Scene3D` recorta esse retângulo **do próprio still** e repinta sobre o stickman
cujo `depth < 0.9`. Vantagens: borda e sombra idênticas ao render, nada de
máscara desenhada à mão, nada de "adivinhar" o contorno.

Diagnóstico rápido: se o personagem "atravessa" a coluna, uma destas três coisas
falhou — `depth` do personagem maior que o do oclusor, retângulo fora do lugar,
ou o still de outra cena (envelope igual, conteúdo diferente).

### 2.3 Sombra de contato

Duas camadas, sempre juntas:

1. **Elipse interna** no SVG do stickman (raio ~42×9, `rgba(0,0,0,0.35)`) — cola
   o pé ao piso e acompanha a escala do personagem.
2. **Halo de piso** no palco, na linha `z=0` (gradiente verde-neon muito sutil,
   10% de opacidade) — integra a base do cenário com a área de ação.

Sem as duas, o stickman "flutua" mesmo com a matemática correta.

### 2.4 Casamento de luz e cor

O render do Sculta é **chapado e claro**. Para virar TikTok escuro:

| Camada | O que faz |
|---|---|
| `TechBackground` | gradiente escuro + grid que desliza + vinheta |
| still | cor como mediu; ajuste global por `filter: saturate(1.1) contrast(1.05) brightness(0.95)` no container |
| glow | `box-shadow`/`drop-shadow` no still só nos materiais emissivos (rodapé, olhos, painel) |
| partículas | `FlowParticles` com `mulberry32` (poeira/energia), opacidade 0.10–0.25 |
| vinheta | radial-gradient nas bordas, 25–40% |

Regras: não mude a cor de um prop no CSS para "combinar" — mude no `.sculta`
(material) e re-renderize. CSS é **grade**, não maquiagem de geometria.

### 2.5 Câmera

`CameraRig`: `static`, `push`, `pull`, `pan`, `punch`, `shake`.

| Movimento | Quando | Parâmetro sadio |
|---|---|---|
| `push` | tensão, aproximação de decisão | 1.0 → 1.2/1.35 em 60–90 frames |
| `pull` | alívio, punchline | 1.25 → 1.0 em 60 frames |
| `pan` | acompanhar caminhada | deslocamento ≤ 2,5 m, `scale 1.08–1.12` |
| `punch` | susto/impacto | 1.12–1.2, decaimento ~7 frames |
| `shake` | revelação | intensidade 8–12, decai em ~20 frames |
| `static` | CTA, fala final | — |

Nunca dois movimentos no mesmo eixo no mesmo beat (push + shake no frame 0 =
tontura). Zoom sempre com `originX/originY` no ponto do mundo relevante (o chão
ou o rosto), senão a cena "escorrega".

---

## 3. Escala e enquadramento

* `ppm = 280` → personagem 490 px (25% da altura do frame). Contexto legível:
  plano médio de TikTok.
* O frame mostra **x ∈ [-1,93, +1,93] m**. Personagem inteiro só cabe com
  `|x| ≤ 1,6`; com câmera `scale 1.2`, `|x| ≤ 1,3`.
* Parede de 5 m em `floorY=1250` → topo em y=-150: o cenário cobre o topo do
  frame. Sem borda branca, sem "estúdio".
* Faixa de chão visível: y 1250 → 1362 (0,4 m de espessura do piso).
* Duas pessoas: separação mínima de 0,7 m; em plano fechado, escalone em
  profundidade (`depth` 0.7 na frente, 0.4 atrás) em vez de lado a lado.

---

## 4. Safe zones do TikTok (1080×1920)

```
┌─────────────────────────────┐  y=0
│  status bar + busca        │  0–200   ⛔ nada narrativo
├─────────────────────────────┤
│                             │
│   TÍTULO / GANCHO          │  224–760  (TITLE_BAND)
│                             │
│   área de ação             │  760–1250  rostos, mãos, objetos
│   ─── chão (z=0) ───       │  y=1250
│   piso                      │  1250–1362
├─────────────────────────────┤
│   LEGENDA                  │  1390–1556 (CAPTION_BAND)
├─────────────────────────────┤   ⛔ 1580+ UI do post
│  @user · descrição · som   │  1580–1920
└─────────────────────────────┘
                            ⛔ x > 904: botões (like/comentário/share)
```

Regras:
1. Rosto e mão que "falam" nunca entram em `x > 904` nem em `y > 1580`.
2. Legenda só na faixa; se não cabe em 2 linhas, **corte o texto** (não diminua
   a fonte abaixo de 46 px).
3. Título em até 2–3 linhas; quebra manual quando o texto passa de ~17 chars.
4. CTA no último beat, centralizado, nunca na coluna da direita.
5. Elemento de marca d'água/logo (se houver) entra **acima** da faixa de legenda.

---

## 5. Ritmo de edição e narração

### 5.1 Estrutura de 15 s (5–6 beats, 450 frames)

| Beat | Frames | Duração | Função | Corte/câmera |
|---|---|---|---|---|
| hook | 0–56 | 1,9 s | imagem + frase que prende | punch no frame 8, título pop |
| warn/desenvolvimento | 56–140 | 2,8 s | informação/conflito | pan; troca de expressão |
| tension | 140–228 | 2,9 s | decisão, aproximação | push 1.0→1.22 |
| reveal | 228–332 | 3,5 s | virada | wipe + shake + SFX sting |
| punchline | 332–412 | 2,7 s | a piada/resolução | pull; silêncio de 3 frames antes |
| cta | 412–450 | 1,3 s | pedido | static + título curto |

30 s = 9–11 beats (mesma lógica, 2 voltas de tensão); 45 s = 13–16 beats.

### 5.2 Regras de corte

* Corte **no frame da sílaba tônica** da primeira palavra do novo beat.
* Nada de corte no meio de um movimento de braço: corte em pose "limpa".
* Wipe só em troca de cenário (12 frames, centrado no `wipeAt`).
* Corte seco é melhor que transição exótica: TikTok premia ritmo, não enfeite.
* Nunca mais de 45 frames sem mudança visual (audit + avaliação humana).

### 5.3 Legenda

* Máx. 2 linhas; 26–30 caracteres por linha a 58 px.
* Karaokê: palavra ativa em `#ffd23f`, 16% maior, com glow; passadas em cinza.
* A legenda **não repete** a narração palavra a palavra quando isso a deixa
  longa: encurte (mantendo o sentido) e deixe a locução completa.
* Números e nomes próprios aparecem escritos (o áudio não basta).
* Emoji: no máximo 1 por legenda, nunca substituindo palavra-chave.

### 5.4 Narração

* 2,6–2,9 palavras/segundo (ritmo TikTok). Acima de 3,2 soa apressado.
* Gancho com verbo de ação ou pergunta: "Ele ouviu…", "Ninguém devia abrir…".
* Pausa `...` antes da punchline (4–8 frames) vale mais que zoom.
* Cada beat: 1–2 palavras em `emphasis` (pico de pitch + destaque visual).
* Fechamento: punchline curta + CTA de 2–4 palavras.

### 5.5 SFX e trilha

| Momento | SFX |
|---|---|
| batida/objeto | `knock-1.mp3`, `knock-2.mp3` (secos, com 20 ms de ataque) |
| tensão | `heartbeat.mp3` (baixo, mono) |
| porta/abertura | `creak.mp3` + `sting.mp3` no frame do reveal |
| animal/punchline | `meow.mp3` |
| CTA | `pop.mp3` |

Trilha: loop de 8–15 s, ducking −3/−4 dB sob fala; fade de 6 frames no fim.

---

## 6. Defeitos visuais comuns → causa e correção

| Defeito | Causa | Correção |
|---|---|---|
| Personagem flutua | `floorY` ≠ chão real ou ppm divergente | `npm run calibrate`; nunca editar número à mão |
| Personagem "gigante" em uma cena | still dessa cena com outro enquadramento | prop fora do envelope → recolocar; `calibrate --verify` |
| Cabelo desaparece em pose inclinada | cabelo em coordenada absoluta | desenhar relativo a `sk.head` |
| Mão atravessa o corpo | ordem de camadas errada (braço da frente antes do tronco) | tronco → pernas → braços de trás → braço da frente |
| Contorno "serrilhado" no zoom | still com resolução baixa para o ppm | renderizar `--size 2048` (ou maior) |
| Z-fighting/rachado no cenário | peças `Intersecting` | clearance ou `add()`; `check:bbox` aponta |
| Cena com borda branca | still sem alfa | `npm run key` (keying por `blankBox`) |
| Legenda sobre o pé | `CAPTION_BAND` alto demais ou `floorY` baixo | ajustar faixa/chão; audit A6 + layout L5 |
| Vídeo treme entre renders | aleatoriedade/timer/concorrência | audit A1, concurrency 1 |
| Corte "no meio da palavra" | beat curto para a locução | encurtar texto |

---

## 7. Barra de qualidade (antes de entregar)

- [ ] Consigo reconhecer cada personagem **em silhueta preta**.
- [ ] Nenhuma roupa/cor/cabelo mudou entre cenas (comparar 3 stills).
- [ ] Pé no chão em todos os stills (`layout-<história>-*.png`).
- [ ] Oclusão acontece de verdade (personagem passa atrás da coluna).
- [ ] Legenda legível no celular e fora da UI.
- [ ] Gancho resolve "por que eu continuo assistindo?" em 1,2 s.
- [ ] Punchline com respiro antes; CTA em ≤ 1,3 s.
- [ ] Nenhum frame "quebrado" (pose impossível, membro invertido).
- [ ] Áudio: voz inteligível, sem clipping, SFX não cobre palavra.
- [ ] O vídeo começa e termina em imagens que se conversam (loop).
