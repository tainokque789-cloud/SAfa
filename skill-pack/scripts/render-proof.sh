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
#   G7  remotion stills      frames-chave em out/stills + prova de PIXEL
#                            (browser vem de scripts/setup-browser.mjs —
#                            NÃO de remotion.media, que é bloqueado)
#   G8  remotion render      vídeo 1080x1920 h264/yuv420p/tv + faixa de áudio
#   G9  áudio                bed + SFX + locução por beat (roda ANTES do G8)
#   G10 relatório            out/proof/report.md com veredito e artefatos
#
# Uso:
#   bash scripts/render-proof.sh              # história de 15 s (ProofTest15s)
#   bash scripts/render-proof.sh --story cidade   # 1 min (NaMinhaCidade)
#   bash scripts/render-proof.sh --quick      # só gates estáticos (sem vídeo)
#   bash scripts/render-proof.sh --frames 0,120,240,420
#
# Exit: 0 = aprovado (G7/G8 podem constar SKIP), 1 = reprovado.
# =============================================================================
set -uo pipefail
cd "$(dirname "$0")/.."

QUICK=0
STORY="porta"
FRAMES=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --quick) QUICK=1; shift ;;
    --story) STORY="$2"; shift 2 ;;
    --frames) FRAMES="$2"; shift 2 ;;
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
    *) echo "flag desconhecida: $1" >&2; exit 2 ;;
  esac
done

# História alvo: composição, mapa de beats e duração esperada saem do CÓDIGO
# (out/tsc compilado no G5), nunca de número digitado no shell.
resolve_story() {
  node -e '
    const t = require("./out/tsc/src/timing.js");
    const c = require("./out/tsc/src/stories/cidade.js");
    const k = require("./out/tsc/src/stories/cozinha.js");
    const story = process.argv[1];
    const cfg = {
      porta: {id: "ProofTest15s", frames: t.DURATION_FRAMES, beats: t.BEATS, prefix: "proof-frame", out: "out/video/proof.mp4"},
      cidade: {id: "NaMinhaCidade", frames: c.CIDADE_DURATION_FRAMES, beats: c.CIDADE_BEATS, prefix: "cidade", out: "out/video/cidade.mp4"},
      cozinha: {id: "CozinhaDoUrso", frames: k.COZINHA_DURATION_FRAMES, beats: k.COZINHA_BEATS, prefix: "cozinha", out: "out/video/cozinha.mp4"},
    }[story];
    if (!cfg) { console.error(`história desconhecida: ${story}`); process.exit(3); }
    const what = process.argv[2];
    if (what === "id") process.stdout.write(cfg.id);
    if (what === "out") process.stdout.write(cfg.out);
    if (what === "prefix") process.stdout.write(cfg.prefix);
    if (what === "seconds") process.stdout.write((cfg.frames / 30).toFixed(1));
    if (what === "frames") {
      const f = [];
      for (const b of cfg.beats) { f.push(b.start); f.push(Math.floor((b.start + b.end) / 2)); }
      process.stdout.write([...new Set(f)].sort((a, b) => a - b).join(","));
    }
  ' "$STORY" "$1"
}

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

# Alvo resolvido AQUI (depois do G5, que compila out/tsc): composição, arquivo
# de vídeo, prefixo dos stills, frames de prova e duração esperada vêm do código.
if ! COMP_ID=$(resolve_story id 2>>"$LOG"); then
  echo "história inválida: $STORY (use porta|cidade|cozinha)" >&2
  exit 2
fi
VIDEO_OUT=$(resolve_story out)
STILL_PREFIX=$(resolve_story prefix)
EXPECTED_DUR=$(resolve_story seconds)
if [[ -z "$FRAMES" ]]; then FRAMES=$(resolve_story frames); fi
echo "história: $STORY ($COMP_ID, ${EXPECTED_DUR}s) | stills: out/stills/$STILL_PREFIX-*.png | vídeo: $VIDEO_OUT" | tee -a "$LOG"

echo "── G7 browser + stills do Remotion ───────────────────────"
BROWSER_OK=0
BEXE=""
BLD=""
BVER=""
if [[ $QUICK -eq 0 ]]; then
  # setup-browser.mjs: Chrome do sistema → senão @sparticuz/chromium (npm),
  # shim NSS derivado do próprio binário e smoke test CDP que exige pixels.
  BJSON=$(node scripts/setup-browser.mjs --json 2>>"$LOG")
  echo "$BJSON" >> "$LOG"
  if [[ -n "$BJSON" ]] && node -e 'process.exit(JSON.parse(process.argv[1]).ok?0:1)' "$BJSON" >/dev/null 2>&1; then
    BROWSER_OK=1
    BEXE=$(node -e 'process.stdout.write(JSON.parse(process.argv[1]).executable||"")' "$BJSON")
    BLD=$(node -e 'process.stdout.write(JSON.parse(process.argv[1]).ldLibraryPath||"")' "$BJSON")
    BVER=$(node -e 'process.stdout.write(JSON.parse(process.argv[1]).version||"")' "$BJSON")
  fi
fi

# wrapper: LD_LIBRARY_PATH só quando existe shim (Chrome do sistema não precisa)
render_env() {
  if [[ -n "$BLD" ]]; then
    env LD_LIBRARY_PATH="$BLD" "$@"
  else
    "$@"
  fi
}

# G9 roda ANTES do G8 de propósito: o render do Remotion quebra se faltar
# arquivo de áudio declarado, e a entrega não pode sair muda.
echo "── G9 áudio (antes do render) ────────────────────────────"
if node scripts/make-audio.mjs >> "$LOG" 2>&1 && node scripts/check-audio.mjs --story "$STORY" >> "$LOG" 2>&1; then
  BEDSEC=$(node -e "const{spawnSync}=require('child_process');const r=spawnSync('$PWD/node_modules/@remotion/compositor-linux-x64-gnu/ffprobe',['-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1','public/audio/bed.mp3'],{encoding:'utf8'});process.stdout.write((r.stdout||'0').trim())" 2>/dev/null || echo "?")
  VON=$(find "public/audio/vo/$STORY" -name '*.mp3' 2>/dev/null | wc -l | tr -d ' ')
  gate G9 PASS "bed.mp3 ${BEDSEC}s + ${VON} locuções em public/audio/vo/$STORY + SFX do beat map"
else
  gate G9 FAIL "áudio incompleto (trilha/SFX/voz) — veja $LOG e rode: node scripts/make-audio.mjs && node scripts/check-audio.mjs --story $STORY"
fi
echo "── G8 vídeo / G7 stills ──────────────────────────────────"
if [[ $QUICK -eq 1 ]]; then
  gate G7 SKIP "--quick: stills pulados"
  gate G8 SKIP "--quick: vídeo pulado"
elif [[ $BROWSER_OK -eq 1 ]]; then
  echo "$BVER" >> "$LOG"
  IFS=',' read -ra FRAME_ARR <<< "$FRAMES"
  STILL_OK=1
  for f in "${FRAME_ARR[@]}"; do
    if ! render_env npx remotion still src/index.ts "$COMP_ID" "out/stills/$STILL_PREFIX-$f.png" \
        --frame="$f" --browser-executable="$BEXE" >> "$LOG" 2>&1; then
      STILL_OK=0
      gate G7 FAIL "still do frame $f ($BVER)"
      break
    fi
  done
  if [[ $STILL_OK -eq 1 ]]; then
    if node scripts/check-stills.mjs --story "$STORY" --glob "$STILL_PREFIX-*.png" >> "$LOG" 2>&1; then
      gate G7 PASS "${#FRAME_ARR[@]} stills de $COMP_ID, prova de pixel ok ($BVER)"
    else
      gate G7 FAIL "stills gerados mas a prova de pixel reprovou (out/proof/stills.json)"
    fi
  fi

  echo "── G7b determinismo ──────────────────────────────────────"
  # Mesmo frame, duas execuções independentes → mesmos BYTES. É a prova de que
  # nenhum componente lê relógio/aleatório (o que quebraria o frame a frame).
  rm -rf out/det/a out/det/b
  if render_env npx remotion render src/index.ts "$COMP_ID" out/det/a \
      --frames=0-9 --sequence --image-format=png --browser-executable="$BEXE" >> "$LOG" 2>&1 \
     && render_env npx remotion render src/index.ts "$COMP_ID" out/det/b \
      --frames=0-9 --sequence --image-format=png --browser-executable="$BEXE" >> "$LOG" 2>&1; then
    HA=$(md5sum out/det/a/*.png 2>/dev/null | awk '{print $1}' | sort | md5sum | cut -d' ' -f1)
    HB=$(md5sum out/det/b/*.png 2>/dev/null | awk '{print $1}' | sort | md5sum | cut -d' ' -f1)
    NFILES=$(ls out/det/a/*.png 2>/dev/null | wc -l)
    if [[ "$HA" == "$HB" && "$NFILES" -eq 10 ]]; then
      gate G7b PASS "10 frames (0-9) idênticos byte a byte em 2 renders independentes"
    else
      gate G7b FAIL "frames divergiram entre renders (${NFILES} arquivos) — algo lê relógio/aleatório"
    fi
  else
    gate G7b FAIL "segundo render de determinismo falhou — veja $LOG"
  fi

  echo "── G8 vídeo ──────────────────────────────────────────────"
  FFPROBE="$(command -v ffprobe || true)"
  if [[ -z "$FFPROBE" && -x node_modules/@remotion/compositor-linux-x64-gnu/ffprobe ]]; then
    FFPROBE="node_modules/@remotion/compositor-linux-x64-gnu/ffprobe"
  fi
  if render_env npx remotion render src/index.ts "$COMP_ID" "$VIDEO_OUT" \
      --codec=h264 --pixel-format=yuv420p --browser-executable="$BEXE" >> "$LOG" 2>&1; then
    # Entrega: o compositor sai em yuvj420p/full-range (player que ignora a tag
    # mostra preto lavado). finalize-video.mjs converte p/ yuv420p+tv, liga
    # faststart e PROVA por PSNR que não perdeu cor.
    DELIVERY="${VIDEO_OUT%.mp4}-entrega.mp4"
    if node scripts/finalize-video.mjs "$VIDEO_OUT" --out "$DELIVERY" >> "$LOG" 2>&1; then
      VIDEO_OUT="$DELIVERY"
    else
      gate G8 FAIL "vídeo renderizado mas a entrega (yuv420p/tv + PSNR) reprovou — veja $LOG"
    fi
    if [[ -n "$FFPROBE" ]]; then
      DUR=$("$FFPROBE" -v error -show_entries format=duration -of default=nw=1:nk=1 "$VIDEO_OUT" 2>/dev/null || echo "?")
      WH=$("$FFPROBE" -v error -select_streams v:0 -show_entries stream=width,height -of default=nw=1:nk=1 "$VIDEO_OUT" 2>/dev/null | paste -sd x - || echo "?")
      FPS=$("$FFPROBE" -v error -select_streams v:0 -show_entries stream=r_frame_rate -of default=nw=1:nk=1 "$VIDEO_OUT" 2>/dev/null || echo "?")
      CODEC=$("$FFPROBE" -v error -select_streams v:0 -show_entries stream=codec_name -of default=nw=1:nk=1 "$VIDEO_OUT" 2>/dev/null || echo "?")
      PIXFMT=$("$FFPROBE" -v error -select_streams v:0 -show_entries stream=pix_fmt -of default=nw=1:nk=1 "$VIDEO_OUT" 2>/dev/null || echo "?")
      RANGE=$("$FFPROBE" -v error -select_streams v:0 -show_entries stream=color_range -of default=nw=1:nk=1 "$VIDEO_OUT" 2>/dev/null || echo "?")
      ACODEC=$("$FFPROBE" -v error -select_streams a:0 -show_entries stream=codec_name -of default=nw=1:nk=1 "$VIDEO_OUT" 2>/dev/null || true)
      if [[ "$DUR" != "?" ]] && awk "BEGIN{exit !($DUR > $EXPECTED_DUR - 0.1 && $DUR < $EXPECTED_DUR + 0.1)}" \
         && [[ "$WH" == "1080x1920" ]] && [[ "$CODEC" == "h264" ]] \
         && [[ "$PIXFMT" == "yuv420p" ]] && [[ "$RANGE" == "tv" ]] && [[ -n "$ACODEC" ]]; then
        gate G8 PASS "$(basename "$VIDEO_OUT") ${WH} ${FPS}fps ${DUR}s ${CODEC}/${PIXFMT}/${RANGE}+${ACODEC} ($(du -h "$VIDEO_OUT" | cut -f1))"
      else
        gate G8 FAIL "vídeo fora do spec: ${WH:-?} ${FPS:-?}fps ${DUR:-?}s ${CODEC:-?}/${PIXFMT:-?}/${RANGE:-?} áudio=${ACODEC:-MUDO} (esperado 1080x1920, ${EXPECTED_DUR}s, h264/yuv420p/tv + faixa de áudio)"
      fi
    else
      gate G8 FAIL "vídeo gerado mas sem ffprobe para verificar duração/tamanho"
    fi
  else
    gate G8 FAIL "remotion render — veja $LOG"
  fi
else
  gate G7 SKIP "sem browser: setup-browser.mjs não conseguiu um Chrome utilizável (veja out/browser/env.json)"
  gate G8 SKIP "sem browser: render de vídeo indisponível — a prova de layout em out/proof/ continua válida"
fi

# ---------------------------------------------------------------------------
# G10 — relatório
# ---------------------------------------------------------------------------
{
  echo "# Relatório de prova — TikTok Stickman + Sculta"
  echo ""
  echo "- Data: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "- Veredito: $([[ $FAILED -eq 0 ]] && echo 'APROVADO' || echo 'REPROVADO')"
  echo "- Node: $(node -v) | Sculta: $(npx -y sculta-3d version 2>/dev/null | head -1)"
  echo "- Browser: ${BVER:-não preparado} via scripts/setup-browser.mjs"
  echo "- História: ${STORY} (${COMP_ID:-?}, ${EXPECTED_DUR:-?} s)"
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
  echo "- Prova de layout: \`out/proof/layout-<história>-*.png\`"
  echo "- Auditoria: \`out/proof/audit.md\`, \`out/proof/sculta-bbox.json\`"
  echo "- Stills do Remotion: \`out/stills/proof-frame-*.png\` | prova de pixel: \`out/proof/stills.json\`"
  echo "- Vídeo: \`out/video/proof.mp4\` | browser: \`out/browser/env.json\`"
  echo "- Determinismo: 2 renders de frames 0-9 comparados byte a byte (gate G7b)"
  echo ""
  echo "## Leitura obrigatória antes do render final"
  echo ""
  echo "1. Abra 2 ou 3 \`out/proof/layout-<história>-*.png\`: personagem tem que estar com o pé na linha branca e dentro das caixas verdes."
  echo "2. Abra \`out/proof/audit.md\`: qualquer ERRO é bloqueante."
  echo "3. Se G7/G8 estiverem SKIP, o vídeo NÃO foi verificado: rode \`node scripts/setup-browser.mjs\` e veja o motivo em \`out/browser/env.json\`."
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
