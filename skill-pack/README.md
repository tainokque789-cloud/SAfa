# skill-pack — a skill em si

Ponto de entrada: **[`SKILL.md`](SKILL.md)**. Ele é escrito para um agente
executar sozinho, do roteiro do usuário ao vídeo aprovado.

```
SKILL.md                     fluxo completo + regras + self-healing + memória
references/styles-guide.md   design do stickman, 2D-sobre-3D, safe zones, ritmo
references/verification.md   contrato dos gates G0–G9 e dos checks A#/L#
references/failure-memory.md memória append-only: falha -> regra permanente
assets/templates/            spec.md, plan.md, tasks.md (SDD)
examples/                    "A Porta que Não Devia Abrir" ponta a ponta
scenes/                      cenários Sculta + envelope.json (contrato de escala)
src/                         Remotion: tokens, timing, cast, Stickman, Scene3D, ...
scripts/                     audit, check-bbox, check-layout, calibrate, key, proof
public/                      stills com alfa, .glb, áudio
out/                         renders, provas e relatórios
```

## Começo rápido

```bash
npm install
npm run proof            # G0–G9 (sem browser: G7/G8 SKIP explícito)
npm run studio           # preview interativo (precisa de browser)
npm run render           # vídeo final em out/video/proof.mp4
```

## Regra de ouro

Nada entra em `public/` sem passar por `scripts/sculta-scene.sh`
(que roda `--strict --scene --critique` e faz o keying por calibração).
Nada é entregue sem `out/proof/report.md` = **APROVADO**.
