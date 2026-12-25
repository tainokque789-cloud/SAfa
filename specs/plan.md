# Plan — Plan-and-Solve+ / Skeleton-of-Thought

## Fase 0 — Esqueleto (antes do código)
1. `scenes/skeleton.json`: 4 cenas com t_start/t_end, câmera (pos/alvo/fov), personagens (X/Y/Z, cor, ação), props, variáveis numéricas, legenda, WPM.
2. `scenes/script.txt`: roteiro pt-BR derivado do esqueleto (gancho/re-gancho/loop).

## Fase 1 — Aquisição A→B→C→D (CPU-only)
- **Voz**: A API neural configurada (env) → B `edge-tts` (pt-BR) → C `piper-tts` pt_BR → D procedural (música+SFX, log explícito, narração = FALHA declarada).
  Script: `scripts/tts_chain.sh` (registra cada tentativa em `work/tts_log.txt`).
- **Render 3D**: A Blender headless → B Three.js/WebGL via Playwright → C `moderngl`/`pyrender` → D renderer procedural Python/NumPy/Pillow + FFmpeg.
  `scripts/check_render_chain.sh` registra a disponibilidade real de cada método.

## Fase 2 — Scripts modulares por cena (só após o esqueleto)
- `scripts/stickman3d.py`: projeção perspectiva, caixas 3D sombreadas (iluminação 3 pontos simulada), esferas, rig de stickman com cabeça branca expressiva, cenário em camadas.
- `scripts/scene_01.py` … `scene_04.py`: parâmetros do `skeleton.json` → frames PNG em `work/sceneNN/`.
- Concatenação: `ffmpeg` (imageio-ffmpeg) → `output/final_tiktok.mp4` (libx264, aac, peak normalizado).

## Fase 3 — Auditoria + Gauntlet (Construtor × Crítico cego)
- `scripts/audit.py`: contact sheet (30 frames), audio_check (peak/RMS/congelados/loop-diff), `audit/critic.json` (8 notas 0–10, `maior_lacuna`, `acao_corretiva_minima`).
- Correções ≤3/cena; regressão de nota ≥8 ⇒ revert + nota em `learned-rules.md`.

## Fase 5 — Entrega
- `output/final_tiktok.mp4` validado (AC-1/AC-2), resumo das notas, log A→B→C→D, regras aprendidas.
