#!/usr/bin/env bash
# =============================================================================
# sculta-scene.sh — constrói UMA cena Sculta de ponta a ponta.
#
#   bash scripts/sculta-scene.sh scenes/door-closed.sculta [--size 2048]
#
# O que faz (na ordem, falhando alto em qualquer etapa):
#   1. eval --strict --scene --critique --json  -> valida malha + contatos
#   2. exporta .glb  (public/models/<cena>.glb)
#   3. render front  (out/sculta/<cena>-front.png, 2048px) -> still do palco
#   4. render iso    (out/sculta/<cena>-iso.png)            -> referência de arte
#   5. blueprint SVG (out/sculta/<cena>-blueprint.svg)      -> checagem humana
#   6. key-still     (public/stills/<cena>-front.png)       -> PNG com alfa
#   7. caliberação   (só com --calibrate: escreve src/scene-calibration.json)
#
# Flags:
#   --size N       resolução do still front (default 2048)
#   --calibrate    usa esta cena como referência de calibração
#   --keep-raw     mantém o PNG cru em out/sculta (default: mantém, é o fonte)
# =============================================================================
set -euo pipefail

cd "$(dirname "$0")/.."

SCENES=()
SIZE=2048
CALIBRATE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --size) SIZE="$2"; shift 2 ;;
    --calibrate) CALIBRATE=1; shift ;;
    --keep-raw) shift ;;
    -h|--help) sed -n '2,24p' "$0"; exit 0 ;;
    *) SCENES+=("$1"); shift ;;
  esac
done

if [[ ${#SCENES[@]} -eq 0 ]]; then
  echo "uso: scripts/sculta-scene.sh scenes/<cena>.sculta [--size N] [--calibrate]" >&2
  exit 2
fi

mkdir -p out/sculta out/proof public/models public/stills

for SCENE in "${SCENES[@]}"; do
  if [[ ! -f "$SCENE" ]]; then
    echo "ERRO: cena inexistente: $SCENE" >&2
    exit 1
  fi
  NAME="$(basename "$SCENE" .sculta)"
  echo "── $NAME ─────────────────────────────────────────────────────────"
  echo "  1/6 eval --strict --scene --critique"
  # --scene é obrigatório: sem ele o Sculta exporta SÓ a última parte modificada.
  set +e
  npx -y sculta-3d eval --strict --scene --critique --json \
    --out "public/models/$NAME.glb" \
    --render "out/sculta/$NAME-front.png" --view front --size "$SIZE" \
    "$SCENE" > "out/sculta/$NAME.json" 2> "out/sculta/$NAME.err"
  STATUS=$?
  set -e
  case "$STATUS" in
    0) echo "  ✓ malha aprovada (strict)" ;;
    3) echo "  ✗ FAIL: invariante de manifold violado (exit 3). Veja out/sculta/$NAME.err" >&2
       grep -o '"error":"[^"]*"' "out/sculta/$NAME.json" || true
       exit 3 ;;
    *) echo "  ✗ FAIL: erro de script/IO (exit $STATUS). Veja out/sculta/$NAME.err" >&2
       head -20 "out/sculta/$NAME.err" >&2 || true
       exit "$STATUS" ;;
  esac

  # Resumo legível do JSON (sem depender de jq)
  node -e '
    const fs = require("fs");
    const d = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
    const parts = Object.entries(d.parts ?? {});
    const bad = parts.filter(([, p]) => !p.watertight || p.non_manifold_edges || p.boundary_edges);
    const inter = (d.lint?.contacts ?? []).filter((c) => c.kind === "Intersecting");
    console.log(`  · ${parts.length} partes, ${parts.reduce((a, [, p]) => a + p.verts, 0)} vértices`);
    console.log(`  · água-tight: ${bad.length === 0 ? "todas" : bad.map(([k]) => k).join(", ") + " FALHOU"}`);
    console.log(`  · interpenetrações: ${inter.length === 0 ? "nenhuma" : inter.map((c) => c.a + "<->" + c.b).join(", ")}`);
    if ((d.warnings ?? []).length) console.log(`  · warnings: ${d.warnings.join(" | ")}`);
  ' "out/sculta/$NAME.json"

  echo "  2/6 .glb -> public/models/$NAME.glb"
  echo "  3/6 still front 2048px -> out/sculta/$NAME-front.png"
  echo "  4/6 render iso -> out/sculta/$NAME-iso.png"
  npx -y sculta-3d render --strict --scene --out "out/sculta/$NAME-iso.png" --view iso --size 1024 "$SCENE" > /dev/null
  echo "  5/6 blueprint -> out/sculta/$NAME-blueprint.svg"
  npx -y sculta-3d draw --strict --scene --out "out/sculta/$NAME-blueprint.svg" "$SCENE" > /dev/null
  echo "  6/6 keying (alfa) -> public/stills/$NAME-front.png"
  node scripts/key-still.mjs --in "out/sculta/$NAME-front.png" --out "public/stills/$NAME-front.png"

  if [[ "$CALIBRATE" == "1" ]]; then
    node scripts/calibrate.mjs --scene "$NAME" --in "out/sculta/$NAME-front.png" \
      --still "stills/$NAME-front.png"
  fi
done

echo ""
echo "Pronto. Stills com alfa em public/stills/. Próximo: npm run calibrate && npm run audit"
