# SPEC — <título da mini-história>

> Template da skill `tiktok-stickman-sculta`. Preencha **antes** de escrever
> código. Cada seção vira artefato verificável. Marque `[ASSUMIDO]` no que você
> decidiu sem resposta do usuário — e liste no fim.

## 0. Entrada do usuário

> Cole aqui o roteiro **literal** recebido (sem editar). Se veio por áudio,
> cole a transcrição.

```
<roteiro original>
```

## 1. Premissa

- **Em uma frase**: <o que muda do começo ao fim>
- **Tom**: <deboche / suspense / fofo / caótico / motivacional>
- **Duração alvo**: <15 s | 30 s | 45 s> → <N> beats, <N×30> frames
- **Ângulo de retenção**: <por que alguém assiste até o fim>
- **Público**: <faixa/contexto>
- **CTA**: <o que se pede no fim>

## 2. Cast (stickman) — fichas fixas

> Uma ficha por personagem. Identidade **não muda** entre cenas sem
> `[MUDANÇA DE FIGURINO]` explícita.

### <ID> — <NOME>
- Papel na história: <protagonista / contraponto / ameaça / alívio>
- Paleta: pele `#...` · cabelo `#...` · roupa `#...` · calça `#...` · sapato `#...` · destaque `#...`
- Cabelo: <mohawk|spiky|bun|long|ponytail|cap|curly|bald>
- Roupa: <hoodie|jacket|tee|suit> · Acessório: <headphones|backpack|glasses|scarf|none>
- Altura no mundo: <1,75> m · Proporções: <padrão | ajuste (cabeça menor etc.)>
- Expressões usadas: <focus, smirk, shocked...>
- Frase/voz: <como fala>
- **Silhueta reconhecível por**: <uma característica (moicano, coque, bloco preto)>

### <ID2> — <NOME2>
...

## 3. Beat sheet (linguagem natural)

| # | Tempo | O que acontece | Emoção | Cenário |
|---|---|---|---|---|
| 1 | 0–1,9 s | <gancho> | <curiosidade> | <porta fechada> |
| 2 | ... | ... | ... | ... |

## 4. Cenários 3D (Sculta)

Envelope obrigatório: `x[-5,5] y[-3.5,3.5] z[-0.4,5]`, `chao` em z=0,
`rodape` neon 10 m em z=0.

| Cena | Arquivo | Props principais | Oclusor | Uso |
|---|---|---|---|---|
| A | `scenes/<a>.sculta` | <portal, caixas, tubo> | <coluna em y=-2,2> | beats 1–3 |
| B | `scenes/<b>.sculta` | ... | ... | beat 4 |

## 5. Objetos que contam a história

| Objeto | Onde | Função narrativa | Como aparece |
|---|---|---|---|
| <porta> | cena A/B | objeto de desejo/medo | fechada → aberta no wipe |

## 6. Narração e legenda (por beat)

| Beat | Narração (falada) | Ênfase | Legenda na tela | SFX |
|---|---|---|---|---|
| hook | <...> | <...> | <...> | <knock> |

Regras: narração ≤ 85% do beat; legenda ≤ 2 linhas; 1–2 ênfases por beat.

## 7. Critérios de aceite (testáveis)

- [ ] `npm run typecheck` sem erro
- [ ] `npm run check:bbox` aprovado para todas as cenas
- [ ] `npm run calibrate` mede todas as cenas com o mesmo px/m (±0,2%)
- [ ] `npm run check:layout` aprovado (L1–L9), incluindo oclusão exercitada
- [ ] `npm run audit` APROVADO (A1–A12)
- [ ] `npm run proof` APROVADO (G7/G8 só podem ser SKIP com justificativa)
- [ ] Identidade visual idêntica entre cenas (comparar 3 stills)
- [ ] Pé do personagem na linha do chão em todos os stills
- [ ] Legenda dentro de `CAPTION_BAND`; CTA fora da coluna da direita
- [ ] Gancho em ≤ 1,2 s; nenhum intervalo > 1,5 s sem mudança visual

## 8. Assumido sem confirmação

| # | Pergunta | Opção assumida | Impacto se estiver errado |
|---|---|---|---|
| 1 | <nº de personagens> | <2> | <re-render de beats 1–2> |

## 9. Fora de escopo

- <tema que o usuário não pediu>
