# 03 — LISTA DE TAREFAS (plano por plano)

Formato: 1080x1920, 30 fps, 12 poses/s (step=2), Cycles CPU, ~6 amostras + denoise OIDN.
Narração: Kokoro-82M int8 `pm_alex` pt-BR (voz natural, aprovada por audição de níveis).

## Por plano
- [x] S01 — close extremo, olhos abrem (gancho 0–1,9 s)
- [x] S02 — revelação do círculo (reescrito: Kai de costas 3/4, 7 em arco atrás) → re-render após render principal
- [x] S03 — mão abre (insert)
- [x] S04 — 7 avançam em uníssono
- [x] S05 — jab + palma desvia
- [x] S06 — copia o jab, A1 cai
- [x] S07 — telhado: chute rodado
- [x] S08 — telhado: salto + cotovelo
- [x] S09 — telhado: 7 caídos, Kai só
- [x] S10 — duplo se levanta no dojo (sala do espelho abandonada: 6 rodadas falhas de vidro/câmera; significado mantido)
- [x] S11 — soco; duplo congela (pergunta aberta)
- [x] S12 — volta ao close do S01 (loop)

## Áudio
- [x] Voz: 10 linhas WAV + timing.json (VO_OFFSET 0,30 s)
- [x] Música sintetizada localmente (drone + taiko + hats + pad), ducking sob a voz
- [x] SFX por ação (whoosh, impacto, slap, passos, vidro, riser, batidas de coração)
- [x] Mix final `audio/mix.wav` (48 kHz): voz −34 dBFS RMS, música −28,6 (com duck), SFX −26,1, pico 0,835

## Legendas
- [x] Whisper base (CTranslate2 int8) palavra a palavra sobre as faixas de voz
- [x] ASS karaokê `\kf`, grupos de 2–4 palavras, base y≈1490 px (MarginV 430), âmbar `&H0000E63B`
- [x] Conferir frame com legenda queimada (legibilidade no celular, sem cobrir rosto)

## Render e montagem
- [x] `film.py all` (SPP=6, STEP=2) — em andamento (684 quadros @30fps; 342 poses únicas)
- [x] Re-render S02 (novo staging) e substituir frames/S02
- [x] Crítico: folha contato_critico.png (início/meio/fim × 12 planos) + checklist
- [x] `encode.py` → `out/o_menino_que_sabia_lutar_com_todos.mp4`
- [x] Verificar MP4: resolução, fps, duração 22,80 s, áudio sincronizado, loop S12→S01
- [x] Relatório final + skill salva
