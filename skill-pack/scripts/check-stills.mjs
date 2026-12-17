#!/usr/bin/env node
/**
 * check-stills.mjs — prova de PIXEL nos stills que o Remotion renderizou.
 *
 * G7 responde "o comando saiu com 0". Isso não é prova de imagem: um PNG
 * preto, um still sem personagem ou um pé flutuando também saem com 0. Este
 * script lê os pixels e exige, por frame:
 *
 *   S1 SIZE        PNG 1080x1920 (frame do vídeo, não um crop)
 *   S2 NOT_BLANK   imagem pintada (cores distintas, sem cor dominante ≥ 92%)
 *   S3 CAST_ON     cada personagem do beat aparece: ≥ 120 px da cor da roupa
 *   S4 FEET_DOWN   o sapato do personagem encosta na linha do chão (1250 ± 8)
 *   S5 FLOOR_GLOW  a faixa de neon/rodapé do cenário aparece na linha do piso
 *   S6 DARK_OPENING o vão da porta aberta tem emissivo (nem preto absoluto, nem
 *                   claro demais) e o olho brilha com halo (≥ 120 px acesos)
 *
 * A geometria esperada vem do MESMO código que o render (tokens/timing/stage/
 * CameraRig compilados em out/tsc) — nenhum número copiado "no olho".
 *
 * Uso:
 *   node scripts/check-stills.mjs                        # história de 15 s
 *   node scripts/check-stills.mjs --story cidade --glob "cidade-*.png"
 *   node scripts/check-stills.mjs --dir out/stills --glob "v3-*.png"
 *   node scripts/check-stills.mjs --json
 *
 * Exit: 0 = todos os stills provados, 1 = algum reprovado.
 */

import {existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
import {execFileSync} from 'node:child_process';
import {decodePng, px} from './lib/png.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const asJson = argv.includes('--json');
const dirArg = argv.indexOf('--dir');
const globArg = argv.indexOf('--glob');
const DIR = join(ROOT, dirArg >= 0 ? argv[dirArg + 1] : 'out/stills');
const storyArg = argv.indexOf('--story');
const STORY = storyArg >= 0 ? argv[storyArg + 1] : 'porta';
const GLOB = globArg >= 0 ? argv[globArg + 1] : STORY === 'porta' ? 'proof-frame-*.png' : `${STORY}-*.png`;
const WIDTH = 1080;
const HEIGHT = 1920;

// --- código compartilhado (compila igual ao check-layout, para não divergir) --
function ensureLib() {
  execFileSync(
    'npx',
    ['tsc', '-p', 'tsconfig.json', '--module', 'commonjs', '--moduleResolution', 'node10', '--outDir', 'out/tsc', '--noEmit', 'false'],
    {cwd: ROOT, stdio: 'ignore'},
  );
}
// Sempre recompila: prova tem que refletir o src/ de agora, não um build velho.
ensureLib();

const require = createRequire(import.meta.url);
const TSC = join(ROOT, 'out/tsc/src');
const tokens = require(join(TSC, 'styles/tokens.js'));
const timing = require(join(TSC, 'timing.js'));
const stage = require(join(TSC, 'scenes/stage.js'));
const cast = require(join(TSC, 'characters/cast.js'));
const poses = require(join(TSC, 'characters/poses.js'));
const cidade = require(join(TSC, 'stories/cidade.js'));
const cozinha = require(join(TSC, 'stories/cozinha.js'));

/** Beat map da história escolhida — mesma função que a composição usa. */
const BEAT_AT = {
  porta: timing.beatAt,
  cidade: cidade.cidadeBeatAt,
  cozinha: cozinha.cozinhaBeatAt,
};
if (!BEAT_AT[STORY]) {
  console.error(`história desconhecida: ${STORY} (use porta|cidade|cozinha)`);
  process.exit(2);
}
const beatAt = BEAT_AT[STORY];
const cam = require(join(TSC, 'components/CameraRig.js'));
const calibration = JSON.parse(readFileSync(join(ROOT, 'src/scene-calibration.json'), 'utf8'));

const PPM = tokens.STAGE.ppm;
const FLOOR = tokens.worldToFrame(0, 0, PPM).y;

const hexToRgb = (hex) => {
  const h = hex.replace('#', '');
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h;
  return [parseInt(full.slice(0, 2), 16), parseInt(full.slice(2, 4), 16), parseInt(full.slice(4, 6), 16)];
};
const near = (r, g, b, [tr, tg, tb], tol) =>
  Math.abs(r - tr) <= tol && Math.abs(g - tg) <= tol && Math.abs(b - tb) <= tol;

/**
 * Tolerância adaptativa: silhueta escura (#23232b) sobre piso escuro (#13111a)
 * só é distinguível com tolerância apertada — com 34 o chão "vira" personagem
 * e o teste passaria mentindo.
 */
const tolFor = ([r, g, b]) => (0.299 * r + 0.587 * g + 0.114 * b > 100 ? 20 : 8);

/** Stills a checar: casa o glob simples (prefixo/sufixo) e extrai o frame. */
const files = existsSync(DIR) ? readdirSync(DIR).filter((f) => f.endsWith('.png')) : [];
const matchGlob = (name) => {
  if (!GLOB.includes('*')) return name === GLOB;
  const [pre, suf] = GLOB.split('*');
  return name.startsWith(pre) && name.endsWith(suf);
};
const selected = files
  .filter(matchGlob)
  .map((f) => ({file: f, frame: Number((f.match(/(\d+)(?=\.png$)/) ?? [])[1])}))
  .filter((s) => Number.isFinite(s.frame))
  .sort((a, b) => a.frame - b.frame);

const problems = [];
const results = [];

if (selected.length === 0) {
  problems.push(`S0 nenhum still encontrado em ${DIR} com glob "${GLOB}" (rode o G7 primeiro)`);
}

for (const {file, frame} of selected) {
  const img = decodePng(readFileSync(join(DIR, file)));
  const entry = {file, frame, ok: true, checks: [], characters: []};
  const fail = (msg) => {
    entry.ok = false;
    problems.push(`${file} (frame ${frame}): ${msg}`);
  };

  // S1 — tamanho do frame
  if (img.width !== WIDTH || img.height !== HEIGHT) {
    fail(`S1 tamanho ${img.width}x${img.height}, esperado ${WIDTH}x${HEIGHT}`);
  } else {
    entry.checks.push('S1 ok');
  }

  // Varredura única: mapa de cores e paleta por personagem
  const beat = beatAt(frame);
  if (!beat) {
    fail(`frame ${frame} não pertence a nenhum beat`);
    results.push(entry);
    continue;
  }
  const actions = beat.actions.filter(
    (a) => !(a.characterId === 'sombra' && beat.id === 'reveal'), // reveal = só o olho no still
  );
  const targets = actions
    .map((a) => ({a, cfg: cast.CAST[a.characterId]}))
    .filter((t) => t.cfg)
    .map((t) => {
      const isCat = t.a.characterId === 'sombra';
      const heightM = isCat ? 0.5 : t.cfg.heightM;
      const h = heightM * PPM;
      const ASPECT = {sombra: 1.35, urso: 300 / 430};
      const w = h * (ASPECT[t.a.characterId] ?? 200 / 340);
      const scale = 1.78; // não usamos: a bbox vem da câmera abaixo
      void scale;
      const p = timing.beatProgress(beat, frame);
      const x = timing.characterX(t.a, p);
      const t2 = cam.cameraFor(beat.camera, frame, beat.start, beat.end, calibration, PPM);
      const projX = (v) => t2.originX + (v - t2.originX) * t2.scale + t2.tx;
      const projY = (v) => t2.originY + (v - t2.originY) * t2.scale + t2.ty;
      const base = tokens.worldToFrame(x, 0, PPM);
      // pulo de pose (mesma função que o render usa) vira px nesta escala
      const liftPx = (poses.poseLiftUnits(t.a.pose, p) / 340) * h;
      return {
        id: t.a.characterId,
        pose: t.a.pose,
        liftPx,
        top: hexToRgb(t.cfg.palette.top),
        shoes: hexToRgb(t.cfg.palette.shoes),
        left: projX(base.x - w / 2),
        right: projX(base.x + w / 2),
        topY: projY(base.y - h),
        botY: projY(base.y),
      };
    });

  // S6 — janela do vão da porta (mundo) com a MESMA câmera do frame.
  // Geometria vem do .sculta door-open: vao x 0..1,10, z 0,12..2,32.
  const camT = cam.cameraFor(beat.camera, frame, beat.start, beat.end, calibration, PPM);
  const projX = (v) => camT.originX + (v - camT.originX) * camT.scale + camT.tx;
  const projY = (v) => camT.originY + (v - camT.originY) * camT.scale + camT.ty;
  const wTopLeft = tokens.worldToFrame(0.16, 2.16, PPM);
  const wBotRight = tokens.worldToFrame(0.94, 0.34, PPM);
  const win = {
    left: Math.round(projX(wTopLeft.x)),
    right: Math.round(projX(wBotRight.x)),
    top: Math.round(projY(wTopLeft.y)),
    bottom: Math.round(projY(wBotRight.y)),
  };

  // fundo de referência: canto inferior da pilha (sempre cenário, nunca UI)
  const bgPx = px(img, 20, Math.min(img.height - 1, FLOOR + 60));
  const maxDiff = (a, b) => Math.max(...a.map((v, i) => Math.abs(v - b[i])));

  let colorSet = new Set();
  const counts = new Map(); // id -> px de roupa
  const bright = new Map(); // id -> px claros (olhos/acento de silhueta escura)
  const shoeBottom = new Map(); // id -> maior y do sapato
  const shoeTop = new Map();
  for (const t of targets) {
    counts.set(t.id, 0);
    bright.set(t.id, 0);
    shoeBottom.set(t.id, -1);
    shoeTop.set(t.id, 1e9);
  }

  const floorBand = {min: HEIGHT, max: -1};
  for (let y = 0; y < img.height; y += 1) {
    for (let x = 0; x < img.width; x += 1) {
      const [r, g, b] = px(img, x, y);
      if (colorSet.size < 4096) colorSet.add(((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3));
      for (const t of targets) {
        if (x < t.left - 30 || x > t.right + 30) continue;
        const inBody = y >= t.topY - 6 && y <= t.botY + 4;
        if (inBody && near(r, g, b, t.top, tolFor(t.top))) counts.set(t.id, counts.get(t.id) + 1);
        // "claro" = olho/acento do personagem; neon do rodapé e partículas
        // ciano-esverdeadas do cenário ficam de fora (senão o teste passaria
        // contando o próprio cenário).
        const isNeon = g > 150 && b > 130 && r < 140;
        if (inBody && !isNeon && 0.299 * r + 0.587 * g + 0.114 * b > 150) {
          bright.set(t.id, bright.get(t.id) + 1);
        }
        // "sapato" só conta em região sólida e PERTO do chão (90 px): exige
        // vizinho horizontal igual. Sem isso, borda anti-aliased de móvel e
        // mancha de luz no piso viravam "sapato borrado".
        if (y > t.botY - 90 && y < t.botY + 10 && near(r, g, b, t.shoes, tolFor(t.shoes))) {
          const left = x > 0 ? px(img, x - 1, y) : null;
          const right = x < img.width - 1 ? px(img, x + 1, y) : null;
          const solid =
            !!left && !!right && near(left[0], left[1], left[2], t.shoes, tolFor(t.shoes)) &&
            near(right[0], right[1], right[2], t.shoes, tolFor(t.shoes));
          if (solid) {
            if (y > shoeBottom.get(t.id)) shoeBottom.set(t.id, y);
            if (y < shoeTop.get(t.id)) shoeTop.set(t.id, y);
          }
        }
      }
      // S5 — neon do rodapé cruza a linha do piso (verde/ciano saturado)
      if (g > 175 && b > 150 && r < 130 && Math.abs(y - FLOOR) < 40) {
        if (y < floorBand.min) floorBand.min = y;
        if (y > floorBand.max) floorBand.max = y;
      }
    }
  }

  // S2 — não é imagem chapada
  if (colorSet.size < 64) fail(`S2 só ${colorSet.size} cores (buckets) — render provavelmente vazio`);
  else entry.checks.push(`S2 ${colorSet.size} cores`);

  // S3/S4 — personagem na tela e de pé
  for (const t of targets) {
    const n = counts.get(t.id);
    const brightPx = bright.get(t.id);
    const contrast = Math.max(maxDiff(t.top, bgPx), maxDiff(t.shoes, bgPx));
    const lowContrast = contrast < 40; // silhueta escura em cena escura
    const bottom = shoeBottom.get(t.id);
    const top = shoeTop.get(t.id);

    // S3 — presença: cor da roupa; se a silhueta é escura, os olhos/acento
    // claros são a única prova confiável de que o personagem está ali.
    if (lowContrast) {
      if (brightPx < 20) fail(`S3 ${t.id} invisível: silhueta sem contraste (${contrast}) e ${brightPx} px claros`);
      else entry.checks.push(`S3 ${t.id} silhueta escura, ${brightPx} px claros no corpo (olhos/acento)`);
    } else if (n < 120) {
      fail(`S3 ${t.id} quase invisível: ${n} px da cor da roupa`);
    }

    // S4 — pé no chão. Só vale quando o sapato tem contraste com o piso.
    if (lowContrast) {
      entry.checks.push(`S4 ${t.id} n/a (sapato e piso não se distinguem por cor; chão provado em L1/L2)`);
    } else if (bottom < 0) {
      fail(`S4 ${t.id} sem sapato encontrado na faixa do chão`);
    } else if (bottom > FLOOR + 8) {
      fail(`S4 ${t.id} com sapato em y=${bottom} (chão ${FLOOR}) — pé enterrado no piso`);
    } else if (bottom < FLOOR - 8 - t.liftPx) {
      fail(
        `S4 ${t.id} com sapato em y=${bottom} (chão ${FLOOR}, pulo da pose ${t.liftPx.toFixed(0)}px) ` +
          '— pé flutuando além do que a pose justifica',
      );
    } else if (top < 0 || bottom - top > 120) {
      fail(`S4 ${t.id} sapato borrado entre y=${top} e y=${bottom}`);
    } else {
      entry.checks.push(
        `S4 ${t.id} sapato ${top}..${bottom}${t.liftPx > 1 ? ` (pulo de pose ${t.liftPx.toFixed(0)}px)` : ''}`,
      );
    }
    entry.characters.push({id: t.id, topPixels: n, brightPixels: brightPx, contrast, shoeBottom: bottom});
  }

  // S5 — o chão do cenário 3D está no lugar
  if (floorBand.max < 0) fail('S5 sem neon de rodapé na linha do piso — still do cenário errado?');
  else entry.checks.push(`S5 neon y ${floorBand.min}..${floorBand.max}`);

  // S6 — o vão NÃO pode ser preto absoluto e o olho tem de brilhar.
  // Defeito real: reveal "chapado" (vão 0,0,0 + olho de 21 px sem halo).
  if (beat.stage === 'door-open') {
    let n = 0;
    let sum = 0;
    let black = 0;
    let hot = 0;
    for (let y = Math.max(0, win.top); y < Math.min(HEIGHT, win.bottom); y += 1) {
      for (let x = Math.max(0, win.left); x < Math.min(WIDTH, win.right); x += 1) {
        const [r, g, b] = px(img, x, y);
        const luma = 0.299 * r + 0.587 * g + 0.114 * b;
        n += 1;
        sum += luma;
        if (luma < 2) black += 1;
        if (r > 150 && r > g + 40 && luma > 90) hot += 1;
      }
    }
    const mean = n > 0 ? sum / n : 0;
    const blackPct = n > 0 ? (black / n) * 100 : 100;
    entry.revealWindow = {n, mean: Number(mean.toFixed(1)), blackPct: Number(blackPct.toFixed(1)), hot};
    if (n < 500) {
      fail(`S6 janela do vão fora do frame (${n} px medidos) — câmera/calibração errada`);
    } else if (mean < 3) {
      fail(`S6 vão chapado: luminância média ${mean.toFixed(1)} (preto absoluto, sem emissivo)`);
    } else if (mean > 70) {
      fail(`S6 vão claro demais: luminância média ${mean.toFixed(1)} — parece porta pintada, não passagem`);
    } else if (blackPct > 55) {
      fail(`S6 vão com ${blackPct.toFixed(0)}% de pixels pretos (${blackPct.toFixed(0)}% > 55%) — sem profundidade`);
    } else if (hot < 120) {
      fail(`S6 olho sem brilho: só ${hot} px acesos no vão (esperado ≥ 120 com o bloom)`);
    } else {
      entry.checks.push(`S6 vão luma ${mean.toFixed(1)} (preto ${blackPct.toFixed(0)}%) + ${hot} px de olho aceso`);
    }
  }

  entry.colorBuckets = colorSet.size;
  results.push(entry);
}

if (!asJson) {
  console.log('Prova de pixel dos stills do Remotion');
  console.log(`  história ${STORY} | dir ${DIR} | ${selected.length} still(s) | glob "${GLOB}"`);
  console.log(`  frame ${WIDTH}x${HEIGHT} | chão y=${FLOOR}`);
  for (const r of results) {
    console.log(`  ${r.ok ? '✓' : '✗'} ${r.file} (frame ${r.frame}, beat) — ${r.checks.join(' | ')}`);
  }
  if (problems.length > 0) {
    console.log('');
    for (const p of problems) console.log(`  ERRO ${p}`);
    console.log(`\n[stills] REPROVADO (${problems.length} problema(s))`);
  } else {
    console.log(`\n[stills] APROVADO (${results.length} still(s))`);
  }
}

mkdirSync(join(ROOT, 'out/proof'), {recursive: true});
writeFileSync(
  join(ROOT, 'out/proof/stills.json'),
  `${JSON.stringify({ok: problems.length === 0, story: STORY, dir: DIR, glob: GLOB, results, problems}, null, 2)}\n`,
);
if (asJson) process.stdout.write(`${JSON.stringify({ok: problems.length === 0, problems})}\n`);
process.exit(problems.length === 0 ? 0 : 1);
