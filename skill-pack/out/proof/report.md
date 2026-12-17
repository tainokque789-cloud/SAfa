# Relatório de prova — TikTok Stickman + Sculta

- Data: 2026-12-17T09:24:02Z
- Veredito: APROVADO
- Node: v22.22.3 | Sculta: sculta 0.4.7
- Browser: Chromium 158.0.8127.0 via scripts/setup-browser.mjs
- História: cidade (NaMinhaCidade, 60.0 s)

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
| G7 | PASS | 26 stills de NaMinhaCidade, prova de pixel ok (Chromium 158.0.8127.0) |
| G7b | PASS | 10 frames (0-9) idênticos byte a byte em 2 renders independentes |
| G8 | PASS | cidade-entrega.mp4 1080x1920 30/1fps 60.000000s h264/yuv420p/tv (17M) |

## Artefatos

- Cenas: `scenes/*.sculta` -> `public/models/*.glb`
- Stills com alfa: `public/stills/*-front.png`
- Renders crus + iso + blueprint: `out/sculta/`
- Prova de layout: `out/proof/layout-<história>-*.png`
- Auditoria: `out/proof/audit.md`, `out/proof/sculta-bbox.json`
- Stills do Remotion: `out/stills/proof-frame-*.png` | prova de pixel: `out/proof/stills.json`
- Vídeo: `out/video/proof.mp4` | browser: `out/browser/env.json`
- Determinismo: 2 renders de frames 0-9 comparados byte a byte (gate G7b)

## Leitura obrigatória antes do render final

1. Abra 2 ou 3 `out/proof/layout-<história>-*.png`: personagem tem que estar com o pé na linha branca e dentro das caixas verdes.
2. Abra `out/proof/audit.md`: qualquer ERRO é bloqueante.
3. Se G7/G8 estiverem SKIP, o vídeo NÃO foi verificado: rode `node scripts/setup-browser.mjs` e veja o motivo em `out/browser/env.json`.
