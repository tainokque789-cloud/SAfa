# Relatório de prova — TikTok Stickman + Sculta

- Data: 2026-12-16T23:37:44Z
- Veredito: APROVADO
- Node: v22.22.3 | Sculta: sculta 0.4.7

| Gate | Status | Detalhe |
|------|--------|---------|
| G0 | PASS | node v22.22.3, sculta 0.4.7 |
| G1 | PASS | tsc --noEmit (zero erro) |
| G2 | PASS | 3 cena(s), primária door-closed.sculta |
| G3 | PASS | calibrate (px/m e origem medidos do render) |
| G3 | PASS | calibrate --verify door-open (mesmo envelope) |
| G3 | PASS | calibrate --verify room (mesmo envelope) |
| G4 | PASS | key-still --all (alfa recortado no envelope) |
| G5 | PASS | check-layout --sheet (pés, enquadramento, oclusão) |
| G6 | PASS | audit-code (determinismo, beats, safe zones, cast) |
| G2 | PASS | check-bbox (água-tight, envelope, apoios, contatos) |
| G7 | SKIP | sem browser (Chrome do Remotion indisponível) — use a prova de layout em out/proof/ |
| G8 | SKIP | sem browser — rode este script numa máquina com Chrome/ffmpeg para o vídeo |

## Artefatos

- Cenas: `scenes/*.sculta` -> `public/models/*.glb`
- Stills com alfa: `public/stills/*-front.png`
- Renders crus + iso + blueprint: `out/sculta/`
- Prova de layout: `out/proof/layout-frame-*.png`
- Auditoria: `out/proof/audit.md`, `out/proof/sculta-bbox.json`
- Stills do Remotion: `out/stills/` | vídeo: `out/video/proof.mp4`

## Leitura obrigatória antes do render final

1. Abra 2 ou 3 `out/proof/layout-frame-*.png`: personagem tem que estar com o pé na linha branca e dentro das caixas verdes.
2. Abra `out/proof/audit.md`: qualquer ERRO é bloqueante.
3. Se G7/G8 estiverem SKIP, o vídeo NÃO foi verificado — rode de novo numa máquina com browser.
