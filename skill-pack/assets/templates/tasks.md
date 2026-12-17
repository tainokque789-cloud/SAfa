# TASKS — <título>

> Tarefas pequenas (≤ 20 min), independentes e **verificáveis**. Cada uma tem
> um comando que prova. Marque `[x]` só depois do comando passar. Bloqueio vai
> para `references/failure-memory.md`, não para o "depois".

## Convenções

- Ordem obrigatória: envelope → cenas → calibração → cast → timing → composição
  → áudio → provas.
- Nunca marque duas tarefas como feitas sem rodar o comando da segunda.
- Falha repetida 3× → pare, registre, reduza escopo.

---

## Fase 1 — Base

- [ ] **T1.1** Criar `spec.md` a partir do roteiro (cast, beats, critérios)
  - Prova: `spec.md` com todas as seções e critérios testáveis.
- [ ] **T1.2** Criar `plan.md` com a tabela de beats em frames
  - Prova: tabela contígua de 0 a `DURATION_FRAMES`.
- [ ] **T1.3** Confirmar `scenes/envelope.json` (não mexer sem motivo)
  - Prova: `node scripts/check-bbox.mjs` roda e encontra as cenas.

## Fase 2 — Cenário 3D (Sculta)

- [ ] **T2.1** Cena A: chão, parede, `rodape` neon em z=0, portal
  - Prova: `npm run sculta:scene -- scenes/a.sculta --calibrate` (exit 0)
- [ ] **T2.2** Props de cena A (caixas, tubo, painel) apoiados
  - Prova: `npm run check:bbox` sem G5/G6
- [ ] **T2.3** Oclusor de câmera (coluna) em `y` negativo
  - Prova: `check:bbox` verde + `stage.ts` com o retângulo correto
- [ ] **T2.4** Cena B (variação do ato 2) com o mesmo envelope
  - Prova: `npm run sculta:scene -- scenes/b.sculta` + `calibrate --verify`
- [ ] **T2.5** Cena C se o roteiro pedir (ex.: interior)
  - Prova: idem + `calibrate --verify`

## Fase 3 — Calibração e alfa

- [ ] **T3.1** Medir px/m e origem do still primário
  - Prova: `npm run calibrate` escreve `src/scene-calibration.json`
- [ ] **T3.2** Verificar que todas as cenas têm o mesmo enquadramento
  - Prova: `npm run calibrate -- --verify out/sculta/<cena>-front.png` (drift < 0,2%)
- [ ] **T3.3** Gerar stills com alfa
  - Prova: `npm run key` + `check:layout` L8 verde

## Fase 4 — Personagens

- [ ] **T4.1** Fichas em `src/characters/cast.ts` (paleta, cabelo, roupa, altura)
  - Prova: `npm run audit` (A8) sem erro
- [ ] **T4.2** Expressões/poses necessárias já existem no `Stickman`
  - Prova: `npx tsc --noEmit` + inspeção de 3 stills
- [ ] **T4.3** Identidade constante entre cenas
  - Prova: comparar cor/cabelo nos stills de A e B

## Fase 5 — Ritmo

- [ ] **T5.1** `src/timing.ts` com beats contíguos e `stage` por beat
  - Prova: `npm run audit` (A3/A4)
- [ ] **T5.2** Legendas que caibam em 2 linhas
  - Prova: `npm run audit` (A7)
- [ ] **T5.3** Câmera por beat (push/pull/pan/punch/shake/static)
  - Prova: `check:layout` (L2) sem personagem fora do quadro

## Fase 6 — Composição

- [ ] **T6.1** `Scene3D` com still + personagens + oclusores
  - Prova: `check:layout` (L3) com "oclusão ativa"
- [ ] **T6.2** Título/gancho em `TITLE_BAND`
  - Prova: `check:layout` (L7) + audit (A6)
- [ ] **T6.3** `SafeCaption` na faixa, palavra ativa destacada
  - Prova: audit (A6/A7) + L5
- [ ] **T6.4** Partículas/wipe/vigneta sem quebrar determinismo
  - Prova: audit (A1/A2)

## Fase 7 — Áudio

- [ ] **T7.1** Narração por beat, ≤ 85% da duração
  - Prova: conferência de duração por beat (planilha do `plan.md`)
- [ ] **T7.2** SFX nos cues (`sfx` do beat map)
  - Prova: lista de cues × arquivos existentes em `public/audio/`
- [ ] **T7.3** Trilha com ducking sob a voz
  - Prova: ouvir o beat de maior densidade de fala

## Fase 8 — Provas e entrega

- [ ] **T8.1** `npx tsc --noEmit`
- [ ] **T8.2** `npm run check:bbox`
- [ ] **T8.3** `npm run calibrate` + `--verify` de todas as cenas
- [ ] **T8.4** `npm run key`
- [ ] **T8.5** `npm run check:layout` (com `--sheet`)
- [ ] **T8.6** `npm run audit`
- [ ] **T8.7** `npm run proof` (G0–G9) → APROVADO em `out/proof/report.md`
- [ ] **T8.8** Revisar 3 `out/proof/layout-<história>-*.png` (pé no chão, caixas)
- [ ] **T8.9** Atualizar `references/failure-memory.md` com o que apareceu
- [ ] **T8.10** Rodar o render final **em máquina com browser** e checar duração

---

## Bloqueios

| Tarefa | Bloqueio | Ciclos usados | Próximo passo |
|---|---|---|---|
| <T2.4> | <prop fora do envelope> | 2/3 | <reposicionar + check:bbox> |
