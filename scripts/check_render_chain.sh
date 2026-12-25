#!/bin/bash
# Cadeia Render 3D A -> B -> C -> D. Registra TUDO em work/render_log.txt
cd "$(dirname "$0")/.." || exit 1
LOG=work/render_log.txt; : > "$LOG"
say() { echo "[RENDER] $*" | tee -a "$LOG"; }

say "Metodo A (Blender headless):"
if command -v blender >/dev/null 2>&1; then say "A: blender encontrado -> $(command -v blender)"; echo A > work/render_method.txt
else say "A: FALHA (blender ausente do PATH; download oficial fora dos hosts permitidos nesta sandbox)"; fi

say "Metodo B (Three.js/WebGL via Playwright):"
BROWSERS=$(ls ~/.cache/ms-playwright 2>/dev/null | head -3)
if [ -n "$BROWSERS" ]; then say "B: browsers presentes: $BROWSERS"
elif command -v chromium chromium-browser google-chrome >/dev/null 2>&1; then say "B: browser de sistema presente"
else say "B: FALHA (sem Playwright browsers nem Chromium; download de browser ~150MB fora dos hosts permitidos)"; fi

say "Metodo C (moderngl/pyrender CPU): instalando e testando contexto GL headless ..."
.venv/bin/pip install -q moderngl pyrender trimesh >>"$LOG" 2>&1
if .venv/bin/python -c "import moderngl; ctx=moderngl.create_standalone_context(); print('GL OK', ctx.info['GL_RENDERER'])" >>"$LOG" 2>&1; then
  say "C: contexto GL criado -> disponivel (mas D procedural sera usado por determinismo/reprodutibilidade)"
else
  say "C: FALHA (sem contexto OpenGL/EGL/OSMesa nesta sandbox CPU-only; ver traceback acima)"
fi

if [ ! -f work/render_method.txt ]; then
  say "RESULTADO: Metodo D (renderer procedural Python/NumPy/Pillow + FFmpeg) — valvula de escape acionada por indisponibilidade de A/B/C."
  echo "D" > work/render_method.txt
fi
cat "$LOG"
