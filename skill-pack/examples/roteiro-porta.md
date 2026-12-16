# Roteiro de entrada (como o usuário manda)

> Este é o **input cru** da skill: 4 linhas, sem marcação de tempo, sem cast
> definido, sem indicação de cenário. Todo o resto do repositório é o que a
> skill produz a partir daqui.

```
faz um tiktok de 15s: um cara ouve um barulho atrás de uma porta que não devia abrir,
a mina avisa pra ele não abrir, ele abre do mesmo jeito e toma um susto...
mas no final é só o gato dele kkkk e ela manda um "eu avisei".
termina pedindo parte 2
```

## O que a skill extrai (F0 → `spec.md`)

| Extração | Resultado |
|---|---|
| Premissa | "A porta proibida era só o gato — e a amiga já sabia." |
| Tom | comédia de susto + deboche |
| Duração | 15 s → 6 beats / 450 frames |
| Cast | 2 stickmen (REX protagonista, MIA contraponto) + 1 "ameaça" que é o gato |
| Cenários | corredor com portal + interior (pós-reveal) |
| Objetos | porta que não devia abrir, caixas, tubo, painel, coluna |
| Falas literais | "não abre isso" (MIA), "eu avisei" (MIA) |
| CTA | "Parte 2? Comenta aí" |
| Ângulo de retenção | o barulho + o aviso ignorado prometem susto; a punchline paga com humor |

## Ambiguidades reais deste roteiro

| Ambiguidade | Pergunta | Assumido |
|---|---|---|
| quantos personagens | "Quantos aparecem?" | **2** (REX e MIA) + gato |
| o "susto" é monstro ou gato? | "O susto é sobrenatural ou doméstico?" | **doméstico** (o gato) — é o que a piada pede |
| final | "Punchline fechada ou gancho de parte 2?" | **punchline + CTA** (o usuário já pediu parte 2) |

Nada disso bloqueou a produção: foi registrado como `[ASSUMIDO]` no `spec.md` e
seguiu.

## Próximos artefatos

- `examples/spec.md` — o spec preenchido a partir deste roteiro
- `examples/plan.md` — arquitetura e tabela de beats
- `examples/tasks.md` — execução com provas
- `src/timing.ts` — o beat map final (código)
- `scenes/*.sculta` — os cenários 3D
