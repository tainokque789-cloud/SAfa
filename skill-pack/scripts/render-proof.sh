#!/usr/bin/env bash
# =============================================================================
# render-proof.sh — PORTA ÚNICA de aprovação da skill.
#
# Nada é "entregue" sem passar por aqui. A ordem importa: cada etapa valida a
# anterior, e a primeira falha para o pipeline (fail-fast, sem fallback mudo).
#
#   G0  ambiente             node/npx/sculta presentes
#   G1  tsc --noEmit         tipos estritos, zero erro
#   G2  sculta eval strict   malha água-tight + contatos (check-bbox.mjs)
#   G3  calibrate            px/m e origem do mundo medidos do próprio render
#   G4  key-still            stills com alfa (public/stills)
#   G5  check-layout         pés no chão, enquadramento, oclusão, legenda
#   G6  audit-code           determinismo, beats, safe zones, cast, assets
#   G7  remotion stills      frames-chave em out/stills (precisa de browser)
#   G8  remotion render      vídeo + ffprobe (precisa de browser/ffmpeg)
#   G9  relatório            out/proof/report.md com veredito e artefatos
#
# Uso:
#   bash scripts/render-proof.sh              # tudo (pula G7/G8 se não houver browser)
#   bash scripts/render-proof.sh --quick      # só gates estáticos (sem vídeo)
#   bash scripts/render-proof.sh --frames 0,120,240,420
#
# Exit: 0 = aprovado (G7/G8 podem constar SKIP), 1 = reprovado.
# =============================================================================
set -uo pipefail
cd "$(dirname "$0")/.."

QUICK=0
FRAMES="0,40,100,190,260,300,370,430"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --quick) QUICK=1; shift ;;
    --frames) FRAMES="$2"; shift 2 ;;
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
    *) echo "flag desconhecida: $1" >&2; exit 2 ;;
  esac
done

mkdir -p out/proof out/stills out/video out/sculta public/stills public/models
REPORT="out/proof/report.md"
LOG="out/proof/pipeline.log"
: > "$LOG"
FAILED=0
GATES=()

gate() { # gate <id> <status> <detalhe>
  GATES+=("| $1 | $2 | $3 |")
  printf '%-6s %-8s %s\n' "$1" "$2" "$3" | tee -a "$LOG"
  if [[ "$2" == "FAIL" ]]; then FAILED=1; fi
}

run_step() { # run_step <gate-id> <descrição> <comando...>
  local id="$1"; shift
  local desc="$1"; shift
  local out
  if out=$("$@" 2>&1); then
    echo "$out" >> "$LOG"
    gate "$id" "PASS" "$desc"
  else
    echo "$out" >> "$LOG"
    echo "--- $id ($desc) ---" >&2
    echo "$out" | tail -25 >&2
    gate "$id" "FAIL" "$desc"
  fi
}

echo "── G0 ambiente ───────────────────────────────────────────"
NODE_OK=0
if command -v node >/dev/null 2>&1; then NODE_OK=1; fi
SCULTA_OK=0
if npx -y sculta-3d version >/dev/null 2>&1; then SCULTA_OK=1; fi
if [[ $NODE_OK -eq 1 && $SCULTA_OK -eq 1 ]]; then
  gate G0 PASS "node $(node -v), $(npx -y sculta-3d version 2>/dev/null | head -1)"
else
  gate G0 FAIL "node=$NODE_OK sculta=$SCULTA_OK"
fi

echo "── G1 tipos ──────────────────────────────────────────────"
run_step G1 "tsc --noEmit (zero erro)" npx tsc --noEmit

echo "── G2 geometria Sculta (strict) ──────────────────────────"
MAPFILE=()
if [[ -d scenes ]]; then
  while IFS= read -r f; do MAPFILE+=("$f"); done < <(find scenes -maxdepth 1 -name '*.sculta' | sort)
fi
if [[ ${#MAPFILE[@]} -eq 0 ]]; then
  gate G2 FAIL "nenhuma cena em scenes/"
else
  PRIMARY="scenes/door-closed.sculta"
  [[ -f "$PRIMARY" ]] || PRIMARY="${MAPFILE[0]}"
  echo "cenas: ${MAPFILE[*]}" >> "$LOG"
  if bash scripts/sculta-scene.sh "$PRIMARY" --calibrate >> "$LOG" 2>&1; then
    gate G2 PASS "${#MAPFILE[@]} cena(s), primária $(basename "$PRIMARY")"
  else
    gate G2 FAIL "sculta eval/export da cena primária — veja $LOG"
  fi
  for f in "${MAPFILE[@]}"; do
    [[ "$f" == "$PRIMARY" ]] && continue
    bash scripts/sculta-scene.sh "$f" >> "$LOG" 2>&1 || gate G2 FAIL "sculta eval de $f"
  done
fi

echo "── G3 calibração ─────────────────────────────────────────"
run_step G3 "calibrate (px/m e origem medidos do render)" node scripts/calibrate.mjs
for f in "${MAPFILE[@]}"; do
  NAME="$(basename "$f" .sculta)"
  [[ "$NAME" == "door-closed" ]] && continue
  if [[ -f "out/sculta/$NAME-front.png" ]]; then
    run_step G3 "calibrate --verify $NAME (mesmo envelope)" node scripts/calibrate.mjs --verify "out/sculta/$NAME-front.png"
  fi
done

echo "── G4 stills com alfa ────────────────────────────────────"
run_step G4 "key-still --all (alfa recortado no envelope)" node scripts/key-still.mjs --all

echo "── G5 layout 2D-em-3D ────────────────────────────────────"
run_step G5 "check-layout --sheet (pés, enquadramento, oclusão)" node scripts/check-layout.mjs --sheet

echo "── G6 auditoria de código ────────────────────────────────"
run_step G6 "audit-code (determinismo, beats, safe zones, cast)" node scripts/audit-code.mjs --report out/proof/audit.md

echo "── G2b envelope numérico ─────────────────────────────────"
run_step G2 "check-bbox (água-tight, envelope, apoios, contatos)" node scripts/check-bbox.mjs

echo "── G7 stills do Remotion ─────────────────────────────────"
BROWSER_OK=0
if [[ -d node_modules ]] && node -e "require('remotion');" >/dev/null 2>&1; then
  if npx remotion browser ensure >/dev/null 2>&1; then BROWSER_OK=1; fi
fi

if [[ $QUICK -eq 1 ]]; then
  gate G7 SKIP "--quick: stills pulados"
  gate G8 SKIP "--quick: vídeo pulado"
elif [[ $BROWSER_OK -eq 1 ]]; then
  IFS=',' read -ra FRAME_ARR <<< "$FRAMES"
  STILL_OK=1
  for f in "${FRAME_ARR[@]}"; do
    if ! npx remotion still src/index.ts ProofTest15s "out/stills/proof-frame-$f.png" --frame="$f" >> "$LOG" 2>&1; then
      STILL_OK=0
      gate G7 FAIL "still do frame $f"
      break
    fi
  done
  [[ $STILL_OK -eq 1 ]] && gate G7 PASS "${#FRAME_ARR[@]} stills em out/stills/"

  echo "── G8 vídeo ──────────────────────────────────────────────"
  if npx remotion render src/index.ts ProofTest15s out/video/proof.mp4 --codec=h264 --pixel-format=yuv420p >> "$LOG" 2>&1; then
    if command -v ffprobe >/dev/null 2>&1; then
      DUR=$(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 out/video/proof.mp4 2>/dev/null || echo "?")
      WH=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0:s=x out/video/proof.mp4 2>/dev/null || echo "?")
      FPS=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of default=nw=1:nk=1 out/video/proof.mp4 2>/dev/null || echo "?")
      if [[ "$DUR" != "?" ]] && awk "BEGIN{exit !($DUR > 14.9 && $DUR < 15.1)}"; then
        gate G8 PASS "proof.mp4 ${WH} ${FPS}fps ${DUR}s"
      else
        gate G8 FAIL "duração inesperada: ${DUR}s (esperado 15,0)"
      fi
    else
      gate G8 PASS "proof.mp4 gerado (ffprobe ausente: duração não verificada)"
    fi
  else
    gate G8 FAIL "remotion render — veja $LOG"
  fi
else
  gate G7 SKIP "sem browser (Chrome do Remotion indisponível) — use a prova de layout em out/proof/"
  gate G8 SKIP "sem browser — rode este script numa máquina com Chrome/ffmpeg para o vídeo"
fi

# ---------------------------------------------------------------------------
# G9 — relatório
# ---------------------------------------------------------------------------
{
  echo "# Relatório de prova — TikTok Stickman + Sculta"
  echo ""
  echo "- Data: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "- Veredito: $([[ $FAILED -eq 0 ]] && echo 'APROVADO' || echo 'REPROVADO')"
  echo "- Node: $(node -v) | Sculta: $(npx -y sculta-3d version 2>/dev/null | head -1)"
  echo ""
  echo "| Gate | Status | Detalhe |"
  echo "|------|--------|---------|"
  for g in "${GATES[@]}"; do echo "$g"; done
  echo ""
  echo "## Artefatos"
  echo ""
  echo "- Cenas: \`scenes/*.sculta\` -> \`public/models/*.glb\`"
  echo "- Stills com alfa: \`public/stills/*-front.png\`"
  echo "- Renders crus + iso + blueprint: \`out/sculta/\`"
  echo "- Prova de layout: \`out/proof/layout-frame-*.png\`"
  echo "- Auditoria: \`out/proof/audit.md\`, \`out/proof/sculta-bbox.json\`"
  echo "- Stills do Remotion: \`out/stills/\` | vídeo: \`out/video/proof.mp4\`"
  echo ""
  echo "## Leitura obrigatória antes do render final"
  echo ""
  echo "1. Abra 2 ou 3 \`out/proof/layout-frame-*.png\`: personagem tem que estar com o pé na linha branca e dentro das caixas verdes."
  echo "2. Abra \`out/proof/audit.md\`: qualquer ERRO é bloqueante."
  echo "3. Se G7/G8 estiverem SKIP, o vídeo NÃO foi verificado — rode de novo numa máquina com browser."
} > "$REPORT"

echo ""
echo "── resultado ─────────────────────────────────────────────"
for g in "${GATES[@]}"; do echo "$g"; done
echo ""
if [[ $FAILED -eq 0 ]]; then
  echo "APROVADO — relatório em $REPORT"
  exit 0
else
  echo "REPROVADO — detalhes em $LOG e $REPORT" >&2
  echo "Corrija a causa raiz (sem afrouxar checks) e registre em references/failure-memory.md" >&2
  exit 1
fi
