# skill-pack — a skill em si

Ponto de entrada: **[`SKILL.md`](SKILL.md)**. Ele é escrito para um agente
executar sozinho, do roteiro do usuário ao vídeo aprovado.

```
SKILL.md                     fluxo completo + regras + self-healing + memória
references/styles-guide.md   design do stickman, 2D-sobre-3D, safe zones, ritmo
references/verification.md   contrato dos gates G0–G9 e dos checks A#/L#
references/failure-memory.md memória append-only: falha -> regra permanente
assets/templates/            spec.md, plan.md, tasks.md (SDD)
examples/                    "A Porta..." (15 s) e "Na minha cidade..." (1 min)
scenes/                      cenários Sculta + envelope.json (contrato de escala)
src/                         Remotion: tokens, timing, cast, Stickman, Scene3D, ...
scripts/                     audit, check-bbox, check-layout, check-stills,
                             calibrate, key, setup-browser, run-remotion, proof
public/                      stills com alfa, .glb, áudio
out/                         renders, provas e relatórios
```

## Começo rápido

```bash
npm install
npm run browser          # Chrome p/ Remotion: sistema → @sparticuz/chromium (npm)
npm run proof            # G0–G9 + determinismo (G7b) + vídeo de 15 s
npm run proof:cidade     # o mesmo para a história de 1 min (out/video/cidade.mp4)
npm run studio           # preview interativo
npm run render           # vídeo final em out/video/proof.mp4
```

`npm run proof` **roda o vídeo de verdade** mesmo em sandbox sem Chrome
instalado: `scripts/setup-browser.mjs` monta browser + shim NSS e prova o render
por CDP antes de liberar G7/G8 (detalhe em `SKILL.md` §3.9). Nada é baixado de
`remotion.media`.

## Regra de ouro

Nada entra em `public/` sem passar por `scripts/sculta-scene.sh`
(que roda `--strict --scene --critique` e faz o keying por calibração).
Nada é entregue sem `out/proof/report.md` = **APROVADO**.
