# SPEC — A Porta que Não Devia Abrir

> Exemplo preenchido a partir de `examples/roteiro-porta.md`. É o spec que
> gerou `src/timing.ts` e as cenas em `scenes/`.

## 0. Entrada do usuário

```
faz um tiktok de 15s: um cara ouve um barulho atrás de uma porta que não devia abrir,
a mina avisa pra ele não abrir, ele abre do mesmo jeito e toma um susto...
mas no final é só o gato dele kkkk e ela manda um "eu avisei".
termina pedindo parte 2
```

## 1. Premissa

- **Em uma frase**: a porta proibida só escondia o gato — e a amiga já sabia.
- **Tom**: comédia de susto + deboche.
- **Duração alvo**: 15 s → 6 beats, 450 frames.
- **Ângulo de retenção**: barulho + aviso ignorado prometem susto; a punchline
  paga com humor doméstico.
- **Público**: TikTok/Reels, 16–30 anos, comédia curta.
- **CTA**: "Parte 2? Comenta aí".

## 2. Cast

### rex — REX
- Papel: protagonista impulsivo.
- Paleta: pele `#ffd9b3` · cabelo `#2b6cb0` · moletom `#e53e3e` · calça `#1a202c` · sapato `#f7fafc` · destaque `#f6e05e`
- Cabelo: `mohawk` · Roupa: `hoodie` · Acessório: `headphones`
- Altura: 1,75 m · Proporções padrão.
- Expressões: `focus` → `shocked` → `happy`.
- Voz: frases curtas, impulso.
- **Silhueta**: moicano azul + fone no pescoço.

### mia — MIA
- Papel: contraponto que avisa (e depois debocha).
- Paleta: pele `#f2c29b` · cabelo `#e84393` · jaqueta `#2f9e44` · calça `#3b2f2f` · sapato `#ffd43b` · destaque `#74c0fc`
- Cabelo: `bun` · Roupa: `jacket` · Acessório: `glasses`
- Altura: 1,68 m · cabeça 24, membro 12 (mais leve que REX).
- Expressões: `deadpan` → `smirk` → `angry` → `surprised`.
- **Silhueta**: coque rosa + óculos.

### sombra — o "monstro" (gato)
- Papel: ameaça falsa → punchline.
- No reveal é **só o olho emissivo do still 3D** (sem corpo); na punchline é o
  componente `Cat` (silhueta preta, 0,5 m no palco).
- **Silhueta**: bloco preto com olhos vermelhos.

## 3. Beat sheet

| # | Tempo | O que acontece | Emoção | Cenário |
|---|---|---|---|---|
| 1 | 0–1,9 s | Barulho atrás da porta; REX ouve, MIA já desconfiada | curiosidade | corredor, portal fechado |
| 2 | 1,9–4,7 s | MIA avisa "não abre isso"; REX anda até a porta passando atrás da coluna | tensão leve | corredor |
| 3 | 4,7–7,6 s | REX decide; mão no puxador; push de câmera | decisão | corredor |
| 4 | 7,6–11,1 s | A porta abre (wipe); olhos brilhando no escuro; shake | susto | corredor, portal aberto |
| 5 | 11,1–13,7 s | Corte para o interior: era o gato; MIA "eu avisei" | alívio/humor | interior |
| 6 | 13,7–15 s | "Parte 2? Comenta aí" | convite | interior |

## 4. Cenários 3D

| Cena | Arquivo | Props | Oclusor | Uso |
|---|---|---|---|---|
| A | `scenes/door-closed.sculta` | portal 2,2 m, caixas, tubo, painel | coluna x[-1,41,-0,99] y=-2,2 depth 0.9 | beats 1–3 |
| B | `scenes/door-open.sculta` | portal aberto 100°, vão escuro, olhos emissivos | mesma coluna | beat 4 |
| C | `scenes/room.sculta` | pôster neon, prateleira, cama de gato, luminária | — | beats 5–6 |

## 5. Objetos que contam a história

| Objeto | Onde | Função | Como aparece |
|---|---|---|---|
| porta | A/B | objeto de desejo/medo | fechada → abre 100° para a câmera |
| olhos no vão | B | promessa de monstro | esferas emissivas vermelhas |
| gato (Cat) | C | punchline | entra no corte do interior |
| coluna | A/B | prova de oclusão 2D/3D | REX passa atrás no beat 2 |

## 6. Narração e legenda

| Beat | Narração | Ênfase | Legenda | SFX |
|---|---|---|---|---|
| hook | "Ele ouviu um barulho... atrás da porta." | barulho, porta | "Ele ouviu um barulho atrás da porta" | knock ×2 |
| warn | "A MIA disse: não abre isso, REX." | não abre | "A MIA disse: não abre isso" | — |
| tension | "Mas ele já tinha decidido. A mão no puxador." | decidido, puxador | "Mas ele já tinha decidido" | heartbeat |
| reveal | "E o que saiu de lá... não era um monstro." | saiu, monstro | "E o que saiu de lá..." | creak + sting |
| punchline | "Era só o gato dele. A MIA: eu avisei." | gato, avisei | "Era só o gato dele. Eu avisei" | meow |
| cta | "Parte dois? Comenta aí." | Parte dois | "Parte 2? Comenta aí" | pop |

## 7. Critérios de aceite

- [x] `tsc --noEmit` sem erro
- [x] `check:bbox` aprovado nas 3 cenas
- [x] `calibrate` mede 176 px/m nas 3 cenas (drift 0,000%)
- [x] `check:layout` aprovado, com oclusão ativa no beat 2
- [x] `audit` APROVADO (A1–A12)
- [x] `proof` APROVADO com G7/G8 em SKIP (sandbox sem browser — declarado)
- [x] Identidade visual constante entre cenas
- [ ] Vídeo final renderizado em máquina com browser (pende do ambiente)

## 8. Assumido sem confirmação

| # | Pergunta | Assumido | Impacto |
|---|---|---|---|
| 1 | quantos personagens | 2 + gato | se fossem 3, beats 1–2 mudam |
| 2 | susto sobrenatural? | doméstico (gato) | é a piada; se sobrenatural, trocar beat 4–5 |
| 3 | final | punchline + CTA | se cliffhanger, cortar beat 6 e segurar o vazio |

## 9. Fora de escopo

- Voz humana gravada (usa TTS da skill).
- Música original (usa trilha de banco).
- Personagens além do elenco (qualquer terceiro exige ficha nova).
