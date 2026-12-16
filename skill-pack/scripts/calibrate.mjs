#!/usr/bin/env node
/**
 * calibrate.mjs — mede o still `front` do Sculta e escreve a calibração que
 * alinha o stickman (2D) ao cenário (3D): `src/scene-calibration.json`.
 *
 * Por que existe: o stickman é desenhado em px, mas precisa pisar exatamente
 * no chão do cenário, na escala certa. Chutar números = stickman flutuando,
 * gigante ou deslizando. Aqui a medida vem do próprio render.
 *
 * Uso:
 *   node scripts/calibrate.mjs                       # cena primária
 *   node scripts/calibrate.mjs --scene room --in out/sculta/room-front.png
 *   node scripts/calibrate.mjs --verify out/sculta/door-open-front.png
 *   node scripts/calibrate.mjs --json
 *
 * Exit: 0 = medido e escrito (ou verificação ok), 1 = reprovado.
 */

import {readFileSync, writeFileSync, existsSync, mkdirSync} from 'node:fs';
import {basename, dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {decodePng} from './lib/png.mjs';
import {measureStill} from './lib/measure.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const flag = (name, fallback) => {
  const i = argv.indexOf(name);
  return i > -1 && argv[i + 1] ? argv[i + 1] : fallback;
};
const jsonOut = argv.includes('--json');

const ENVELOPE = JSON.parse(readFileSync(join(ROOT, 'scenes/envelope.json'), 'utf8'));
const INPUT = resolve(ROOT, flag('--in', 'out/sculta/door-closed-front.png'));
const OUTPUT = resolve(ROOT, flag('--out', 'src/scene-calibration.json'));
const SCENE = flag('--scene', basename(INPUT).replace(/-front\.png$/, ''));
const STILL = flag('--still', `stills/${SCENE}-front.png`);
const VERIFY = flag('--verify', null);

function measure(file) {
  if (!existsSync(file)) {
    throw new Error(
      `still não encontrado: ${file}\n  rode: npm run sculta:scene -- scenes/${basename(file).replace(/-front\.png$/, '')}.sculta`,
    );
  }
  const img = decodePng(readFileSync(file));
  const m = measureStill(img, ENVELOPE);
  return {img, ...m};
}

function main() {
  if (VERIFY) {
    const base = measure(INPUT);
    const other = measure(resolve(ROOT, VERIFY));
    const dScale = Math.abs(other.scale - base.scale) / base.scale;
    const dOriginX = Math.abs(other.originX - base.originX);
    const dOriginY = Math.abs(other.originY - base.originY);
    const ok = dScale < 0.002 && dOriginX <= 1 && dOriginY <= 1;
    const report = {
      ok,
      base: {scale: base.scale, originX: base.originX, originY: base.originY},
      other: {scale: other.scale, originX: other.originX, originY: other.originY},
      drift: {scalePct: Number((dScale * 100).toFixed(4)), originXPx: dOriginX, originYPx: dOriginY},
    };
    if (jsonOut) process.stdout.write(JSON.stringify(report, null, 2) + '\n');
    else if (ok) {
      console.log(
        `[calibrate] ✓ ${basename(VERIFY)} casa com ${basename(INPUT)} ` +
          `(escala ${base.scale.toFixed(2)} px/m, drift ${(dScale * 100).toFixed(3)}%)`,
      );
    } else {
      console.error('[calibrate] ✗ cenas com enquadramento diferente:');
      console.error(`  escala: ${base.scale.toFixed(2)} vs ${other.scale.toFixed(2)} px/m`);
      console.error(`  origem: (${base.originX}, ${base.originY}) vs (${other.originX}, ${other.originY})`);
      console.error('  causa provável: prop fora do envelope. Rode npm run check:bbox.');
    }
    process.exit(ok ? 0 : 1);
  }

  let m;
  try {
    m = measure(INPUT);
  } catch (err) {
    console.error(`[calibrate] ${err.message}`);
    process.exit(1);
  }

  const calibration = {
    scene: SCENE,
    imgW: m.img.width,
    imgH: m.img.height,
    scale: Number(m.scale.toFixed(4)),
    originX: Number(m.originX.toFixed(2)),
    originY: Number(m.originY.toFixed(2)),
    blankBox: m.blankBox,
    still: STILL,
  };

  const report = {
    ok: m.problems.length === 0,
    input: INPUT.replace(ROOT + '/', ''),
    measured: {
      stripWidthPx: m.stripWidthPx,
      scale: calibration.scale,
      originX: calibration.originX,
      originY: calibration.originY,
      thicknessPx: m.thicknessPx,
      thicknessExpectedPx: Number(m.thicknessExpectedPx.toFixed(2)),
      thicknessErrPct: Number((m.thicknessErr * 100).toFixed(2)),
      groups: m.groups,
      blankBox: m.blankBox,
    },
    calibration,
    problems: m.problems,
  };

  if (m.problems.length > 0) {
    if (jsonOut) process.stdout.write(JSON.stringify(report, null, 2) + '\n');
    else {
      console.error('[calibrate] REPROVADO — nada foi escrito:');
      for (const p of m.problems) console.error(`  - ${p}`);
    }
    process.exit(1);
  }

  mkdirSync(dirname(OUTPUT), {recursive: true});
  writeFileSync(OUTPUT, JSON.stringify(calibration, null, 2) + '\n');

  if (jsonOut) {
    process.stdout.write(JSON.stringify(report, null, 2) + '\n');
  } else {
    console.log(`[calibrate] ${INPUT.replace(ROOT + '/', '')} (${m.img.width}x${m.img.height})`);
    console.log(`[calibrate] rodapé: ${m.stripWidthPx}px / ${ENVELOPE.reference.widthM}m -> ${calibration.scale.toFixed(2)} px/m`);
    console.log(
      `[calibrate] contraprova: espessura ${m.thicknessPx}px (esperado ${m.thicknessExpectedPx.toFixed(1)}px, ` +
        `erro ${(m.thicknessErr * 100).toFixed(1)}%)`,
    );
    console.log(`[calibrate] origem do mundo: (${calibration.originX}, ${calibration.originY}) px`);
    console.log(`[calibrate] blankBox: ${m.blankBox.left},${m.blankBox.top} -> ${m.blankBox.right},${m.blankBox.bottom}`);
    console.log(`[calibrate] escrito em ${OUTPUT.replace(ROOT + '/', '')}`);
  }
}

main();
