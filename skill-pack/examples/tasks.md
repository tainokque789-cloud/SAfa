# TASKS — A Porta que Não Devia Abrir

> Execução real deste exemplo. Tudo marcado foi provado por comando; o que ficou
> pendente está explícito no fim.

## Fase 1 — Base

- [x] **T1.1** `spec.md` a partir do roteiro — `examples/spec.md`
- [x] **T1.2** `plan.md` com tabela de beats — `examples/plan.md`
- [x] **T1.3** Envelope em `scenes/envelope.json` (10×7 m, z até 5, régua `rodape`)

## Fase 2 — Cenário 3D

- [x] **T2.1** Cena A: chão, parede, rodapé neon z=0, portal 2,2 m
  - `bash scripts/sculta-scene.sh scenes/door-closed.sculta --calibrate`
- [x] **T2.2** Props de A apoiados (caixas, tubo, painel)
  - `npm run check:bbox` → `✓ door-closed 13 partes`
- [x] **T2.3** Coluna oclusora em y=-2,2 (perto da câmera)
  - `check:bbox` G5/G6 verdes + `stage.ts` com x[-1,41,-0,99]
- [x] **T2.4** Cena B: porta aberta 100°, vão escuro, olhos emissivos
  - `sculta-scene.sh scenes/door-open.sculta` → 16 partes, 1172 vértices
- [x] **T2.5** Cena C: interior (pôster, prateleira, cama do gato)
  - `sculta-scene.sh scenes/room.sculta` → 12 partes

## Fase 3 — Calibração

- [x] **T3.1** `npm run calibrate` → 176,00 px/m; origem (1024, 1439)
- [x] **T3.2** `calibrate --verify` em B e C → drift 0,000%
- [x] **T3.3** `npm run key` → 3 stills RGBA (40,2% de geometria cada)

## Fase 4 — Personagens

- [x] **T4.1** Fichas REX/MIA/SOMBRA em `cast.ts` (A8 verde)
- [x] **T4.2** Poses/expressões usadas existem no `Stickman`
  - `npx tsc --noEmit` limpo
- [x] **T4.3** Identidade constante: mesma ficha em A, B e C (sem cor avulsa)

## Fase 5 — Ritmo

- [x] **T5.1** `timing.ts` com 6 beats contíguos (A3/A4 verdes)
- [x] **T5.2** Legendas ≤ 2 linhas e dentro da largura (A7 verde)
- [x] **T5.3** Câmera por beat; ninguém fora do quadro (L2 verde)

## Fase 6 — Composição

- [x] **T6.1** `Scene3D` com still + personagens + patch de oclusão (L3 ativo no beat 2)
- [x] **T6.2** Título em `TITLE_BAND` (L7: 2 linhas)
- [x] **T6.3** `SafeCaption` karaokê na faixa (A6/L5 verdes)
- [x] **T6.4** Partículas/wipe determinísticos (A1/A2 verdes)

## Fase 7 — Áudio

- [x] **T7.1** Narração por beat ≤ 85% da duração (tabela de `spec.md` §6)
- [x] **T7.2** Cues de SFX declarados no beat map
- [ ] **T7.3** Mixagem final (voz/trilha/ducking) — depende da narração gerada

## Fase 8 — Provas

- [x] **T8.1** `npx tsc --noEmit`
- [x] **T8.2** `npm run check:bbox`
- [x] **T8.3** `npm run calibrate` + `--verify` (B e C)
- [x] **T8.4** `npm run key`
- [x] **T8.5** `npm run check:layout --sheet` (L1–L9 verdes)
- [x] **T8.6** `npm run audit` (A1–A12 verdes)
- [x] **T8.7** `npm run proof` → APROVADO, G7/G8 **SKIP** (sandbox sem browser)
- [x] **T8.8** Revisão dos sheets `out/proof/layout-<história>-*.png`
- [x] **T8.9** `references/failure-memory.md` atualizado (9 entradas)
- [ ] **T8.10** Render final de vídeo em máquina com Chrome/ffmpeg

---

## Bloqueios

| Tarefa | Bloqueio | Ciclos | Resolução |
|---|---|---|---|
| T2.1 | puxador dentro da porta (`Intersecting`) | 1/3 | encostar na face (`align(y, max, 2.86)`) |
| T2.4 | porta abrindo "para dentro" estourava o envelope | 2/3 | girar -100° (para a câmera) |
| T3.1 | régua inexistente na 1ª tentativa | 1/3 | criar `rodape` neon em z=0 nas 3 cenas |
| T8.7 | Chrome do Remotion não baixa no sandbox | 1/3 | G7/G8 SKIP declarado + prova de layout |
