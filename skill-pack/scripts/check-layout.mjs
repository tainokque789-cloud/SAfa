#!/usr/bin/env node
/**
 * check-layout.mjs — prova determinística de LAYOUT (sem browser).
 *
 * O render de vídeo do Remotion precisa de Chrome. Em ambiente sem browser
 * (CI, sandbox, servidor headless) a verificação visual não pode virar
 * "confia que está certo". Este script fecha essa lacuna: importa o MESMO
 * código compilado que o Remotion usa (tokens.ts, timing.ts, stage.ts) e
 * prova, numericamente, que o palco está montado:
 *
 *   L1 FLOOR_LOCK          pés do stickman exatamente em STAGE.floorY
 *   L2 IN_FRAME            personagem inteiro dentro do frame em TODO frame e
 *                          SOB a transformada da câmera (push/pull/pan/punch)
 *   L3 OCCLUSION_EXERCISED existe frame em que a oclusão 2D/3D é acionada
 *   L4 STAGE_COVERAGE      o still cobre a largura do frame e o piso fica
 *                          acima da UI do TikTok
 *   L5 CAPTION_CLEARANCE   legenda abaixo dos pés, acima da UI
 *   L6 CHARACTER_SPACING   personagens não se fundem em um borrão
 *   L7 TITLE_FIT           gancho cabe em <= 3 linhas na largura segura
 *   L8 STILL_ALPHA         PNG tem alfa recortado e bbox == blanckBox
 *   L9 STAGE_ASSETS        existe still (public/) e .glb (public/models) por cena
 *   L10 STAGE_FILL         o palco OCUPA o quadro: piso abaixo de 70% da altura
 *                          e no máximo 60 px entre os pés e a legenda (defeito
 *                          real: ~35% de rodapé vazio abaixo da legenda)
 *
 * Com --sheet, gera out/proof/layout-frame-XXX.png: o still do Sculta com as
 * caixas de personagem, oclusores, faixa de legenda e linha do chão por cima.
 * É a prova visual possível sem browser — e a mesma imagem que o agente deve
 * revisar antes de pedir o render final.
 *
 * Uso:
 *   node scripts/check-layout.mjs            # checagens
 *   node scripts/check-layout.mjs --sheet    # + PNGs de prova em out/proof
 *   node scripts/check-layout.mjs --json
 *
 * Exit: 0 = aprovado, 1 = reprovado.
 */

import {readFileSync, writeFileSync, existsSync, mkdirSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
import {execFileSync} from 'node:child_process';
import {decodePng, encodePng} from './lib/png.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const jsonOut = argv.includes('--json');
const wantSheet = argv.includes('--sheet');

// ---------------------------------------------------------------------------
// Código compartilhado (compilado do mesmo src/)
// ---------------------------------------------------------------------------

const TSC_OUT = join(ROOT, 'out/tsc');

/**
 * Compila src/ para CommonJS e importa o MESMO código que o Remotion usa.
 * Sempre recompila (~3 s): garante que a prova reflete o estado atual do código.
 */
function ensureLib() {
  execFileSync(
    'npx',
    ['tsc', '-p', 'tsconfig.json', '--module', 'commonjs', '--moduleResolution', 'node10', '--outDir', 'out/tsc', '--noEmit', 'false'],
    {cwd: ROOT, stdio: 'ignore'},
  );
}
ensureLib();

const require = createRequire(import.meta.url);
const tokens = require(join(TSC_OUT, 'src/styles/tokens.js'));
const timing = require(join(TSC_OUT, 'src/timing.js'));
const stage = require(join(TSC_OUT, 'src/scenes/stage.js'));
const calibration = JSON.parse(readFileSync(join(ROOT, 'src/scene-calibration.json'), 'utf8'));
const cidade = require(join(TSC_OUT, 'src/stories/cidade.js'));
const cozinha = require(join(TSC_OUT, 'src/stories/cozinha.js'));

/**
 * Todas as histórias do projeto. Cada beat map é auditado (audit-code) e
 * provado aqui — a skill faz vídeo, no plural: 15 s de exemplo e 1 min de
 * TikTok correm pelo mesmo motor (StoryPlayer).
 */
const MAPS = [
  {name: 'porta', beats: timing.BEATS, beatAt: timing.beatAt, duration: timing.DURATION_FRAMES},
  {name: 'cidade', beats: cidade.CIDADE_BEATS, beatAt: cidade.cidadeBeatAt, duration: cidade.CIDADE_DURATION_FRAMES},
  {name: 'cozinha', beats: cozinha.COZINHA_BEATS, beatAt: cozinha.cozinhaBeatAt, duration: cozinha.COZINHA_DURATION_FRAMES},
];

const {STAGE, WIDTH, HEIGHT, SAFE, CAPTION_BAND, TITLE_BAND, FONT_SIZE, worldToFrame, stageImageRect} = tokens;
const PPM = STAGE.ppm;

const problems = [];
const notes = [];
const add = (id, level, msg) => (level === 'error' ? problems : notes).push(`${id} ${msg}`);

// ---------------------------------------------------------------------------
// L1/L2/L3/L6 — personagens por beat
// ---------------------------------------------------------------------------

// Aspecto do DESENHO por personagem (tem de casar com o componente):
// stickman 200/340, gato 1.35, urso 300/430 (viewBox do Bear.tsx).
const ASPECT = {sombra: 1.35, urso: 300 / 430};
const charWidth = (heightM, id) => heightM * PPM * (ASPECT[id] ?? 200 / 340);
const floorY = worldToFrame(0, 0, PPM).y;

for (const map of MAPS) {
for (const beat of map.beats) {
  for (const action of beat.actions) {
    const cfg = require(join(TSC_OUT, 'src/characters/cast.js')).CAST[action.characterId];
    if (!cfg) {
      add('L2', 'error', `beat "${beat.id}": personagem "${action.characterId}" fora do CAST`);
      continue;
    }
    const isCat = action.characterId === 'sombra';
    const heightM = isCat ? 0.5 : cfg.heightM;
    const w = charWidth(heightM, action.characterId);
    const positions = [action.fromX ?? 0, action.toX ?? action.fromX ?? 0];

    for (const x of positions) {
      const px = worldToFrame(x, 0, PPM);
      if (Math.abs(px.y - floorY) > 0.001) {
        add('L1', 'error', `beat "${beat.id}": ${action.characterId} não está no chão (y=${px.y})`);
      }
      const headTop = floorY - heightM * PPM;
      if (headTop < SAFE.top * 0.5) {
        add('L1', 'warn', `beat "${beat.id}": cabeça de ${action.characterId} em y=${headTop.toFixed(0)} (colada no topo)`);
      }
    }

    // L3 — a profundidade do personagem precisa cruzar algum oclusor do cenário.
    const def = stage.STAGES[beat.stage];
    const wM = w / PPM; // largura em METROS (x do mundo também está em metros)
    for (const o of def.occluders) {
      const inX = positions.some((x) => x + wM / 2 > o.x0 && x - wM / 2 < o.x1);
      if (inX && (action.depth ?? 0.5) < o.depth) {
        notes.push(`L3 oclusão ativa: ${action.characterId} atrás de "${o.id}" no beat "${beat.id}"`);
      }
    }
  }

  // L6 — dois personagens no mesmo beat não podem se sobrepor.
  const chars = beat.actions
    .map((a) => {
      const cfg = require(join(TSC_OUT, 'src/characters/cast.js')).CAST[a.characterId];
      const isCat = a.characterId === 'sombra';
      const h = isCat ? 0.5 : cfg?.heightM ?? 1.7;
      const from = a.fromX ?? 0;
      const to = a.toX ?? from;
      return {id: a.characterId, x: (from + to) / 2, w: charWidth(h, a.characterId) / PPM};
    })
    .filter((c) => c.w > 0);
  for (let i = 0; i < chars.length; i += 1) {
    for (let j = i + 1; j < chars.length; j += 1) {
      const gap = Math.abs(chars[i].x - chars[j].x);
      const minGap = ((chars[i].w + chars[j].w) / 2) * 0.65;
      if (gap < minGap) {
        add(
          'L6',
          'warn',
          `beat "${beat.id}": ${chars[i].id} e ${chars[j].id} a ${gap.toFixed(2)}m — silhuetas podem se fundir`,
        );
      }
    }
  }
}

}

const occlusionExercised = notes.some((n) => n.startsWith('L3'));
if (!occlusionExercised) {
  add('L3', 'error', 'nenhum personagem passa atrás de um oclusor — a integração 2D/3D não é exercitada');
}

// ---------------------------------------------------------------------------
// L2 — IN_FRAME sob a câmera, frame a frame
// ---------------------------------------------------------------------------
// A câmera é aplicada ao palco inteiro (Scene3D): `originX + (px - originX) *
// scale + tx`. Checar só em scale=1 esconde o erro clássico "personagem
// cortado na borda durante o push" — então a varredura usa a MESMA função que
// o render usa (cameraFor) e o MESMO characterX do timing.
const FRAME_MARGIN = 16; // px de respiro na borda (nada de silhueta colada)
const cam = require(join(TSC_OUT, 'src/components/CameraRig.js'));
const camPpm = PPM;

const projectX = (px, t) => t.originX + (px - t.originX) * t.scale + t.tx;
const projectY = (py, t) => t.originY + (py - t.originY) * t.scale + t.ty;

for (const map of MAPS) {
for (const beat of map.beats) {
  const worst = new Map();
  for (let f = beat.start; f < beat.end; f += 1) {
    const t = cam.cameraFor(beat.camera, f, beat.start, beat.end, calibration, camPpm);
    const progress = timing.beatProgress(beat, f);
    for (const action of beat.actions) {
      // No reveal a ameaça é só o olho emissivo do still 3D (regra do roteiro).
      if (action.characterId === 'sombra' && beat.id === 'reveal') continue;
      const cfg = require(join(TSC_OUT, 'src/characters/cast.js')).CAST[action.characterId];
      if (!cfg) continue;
      const isCat = action.characterId === 'sombra';
      const heightM = isCat ? 0.5 : cfg.heightM;
      const h = heightM * PPM;
      const w = h * (ASPECT[action.characterId] ?? 200 / 340);
      const cx = timing.characterX(action, progress);
      const p = worldToFrame(cx, 0, PPM);
      const left = projectX(p.x - w / 2, t);
      const right = projectX(p.x + w / 2, t);
      const top = projectY(p.y - h, t);
      // folga assinada: negativa = sai do frame (ou cola na margem)
      const slack = Math.min(left - FRAME_MARGIN, WIDTH - FRAME_MARGIN - right, top - FRAME_MARGIN);
      const key = action.characterId;
      // corte DECLARADO no beat (close-up de horror) não conta para L2
      if (action.crop) continue;
      if (!worst.has(key) || slack < worst.get(key).slack) {
        worst.set(key, {slack, f, left, right, top, cx, scale: t.scale});
      }
    }
  }
  for (const [id, v] of worst) {
    if (v.slack >= 0) continue;
    add(
      'L2',
      'error',
      `beat "${beat.id}": ${id} sai do frame no frame ${v.f} ` +
        `(x=${v.cx.toFixed(2)}m, câmera ${v.scale.toFixed(2)}×, ` +
        `borda ${v.left.toFixed(0)}..${v.right.toFixed(0)}px / topo ${v.top.toFixed(0)}px, ` +
        `margem exigida ${FRAME_MARGIN}px)`,
    );
  }
  if (worst.size > 0) {
    const s = [...worst.values()].reduce((a, b) => (b.slack < a.slack ? b : a));
    notes.push(
      `L2 ${map.name} beat "${beat.id}": folga mín. ${s.slack.toFixed(0)}px na borda ` +
        `(${s.scale.toFixed(2)}× no frame ${s.f})`,
    );
  }
}
}

// ---------------------------------------------------------------------------
// L4/L5/L7/L9 — palco, legenda, título, assets
// ---------------------------------------------------------------------------

const img = stageImageRect(calibration, PPM);
if (img.left > 0 || img.left + img.width < WIDTH) {
  add('L4', 'error', `still não cobre a largura do frame (${img.left.toFixed(0)}..${(img.left + img.width).toFixed(0)}px)`);
}
const floorBottom = worldToFrame(0, -STAGE.floorDrop, PPM).y;
if (floorBottom > HEIGHT - SAFE.bottom) {
  add('L4', 'error', `piso (y=${floorBottom.toFixed(0)}) entra na UI inferior do TikTok (${HEIGHT - SAFE.bottom})`);
}
if (CAPTION_BAND.top < floorBottom) {
  add('L5', 'error', `legenda (y=${CAPTION_BAND.top}) sobrepõe os pés (y=${floorBottom.toFixed(0)})`);
}
if (CAPTION_BAND.bottom > HEIGHT - SAFE.bottom) {
  add('L5', 'error', `legenda (y=${CAPTION_BAND.bottom}) invade a UI inferior`);
}
// L10 — ocupação vertical do palco (o "rodapé vazio" não pode voltar)
const feetGap = CAPTION_BAND.top - floorBottom;
if (floorBottom < HEIGHT * 0.7) {
  add(
    'L10',
    'error',
    `palco ocupa só ${((floorBottom / HEIGHT) * 100).toFixed(0)}% da altura (chão em ${floorBottom.toFixed(0)}px) ` +
      `— sobe floorY/ppm; abaixo disso sobra banda morta`,
  );
}
if (feetGap > 60) {
  add('L10', 'error', `${feetGap.toFixed(0)}px entre os pés (${floorBottom.toFixed(0)}) e a legenda (${CAPTION_BAND.top}) — máx 60`);
} else {
  notes.push(`L10 palco em ${((floorBottom / HEIGHT) * 100).toFixed(0)}% da altura, ${feetGap.toFixed(0)}px pés→legenda`);
}
if (worldToFrame(0, STAGE_ENVELOPE_MAXZ(), PPM).y < TITLE_BAND.bottom) {
  notes.push('L7 parede (5 m) passa por trás do título — esperado: título sobre a parede');
}

function STAGE_ENVELOPE_MAXZ() {
  return tokens.STAGE_ENVELOPE.maxZ;
}

// L7 — título em no máximo 3 linhas
const titlePerLine = Math.floor((WIDTH - SAFE.left - SAFE.right) / (FONT_SIZE.title * 0.55));
for (const map of MAPS) {
for (const beat of map.beats) {
  if (!beat.title) continue;
  const words = beat.title.split(/\s+/);
  let lines = 1;
  let cur = 0;
  for (const word of words) {
    const wlen = word.length + 1;
    if (cur + wlen > titlePerLine) {
      lines += 1;
      cur = wlen;
    } else cur += wlen;
    if (word.length > titlePerLine) add('L7', 'error', `beat "${beat.id}": palavra "${word}" maior que a linha`);
  }
  if (lines > 3) add('L7', 'error', `beat "${beat.id}": título em ${lines} linhas (máx 3)`);
  else notes.push(`L7 ${map.name}/${beat.id}: título em ${lines} linha(s) a ${FONT_SIZE.title}px`);
}
}

// L9 — assets
for (const def of Object.values(stage.STAGES)) {
  if (!existsSync(join(ROOT, 'public', def.still))) {
    add('L9', 'error', `still ausente: public/${def.still} (rode npm run sculta:scene)`);
  }
  if (!existsSync(join(ROOT, 'public', def.glb))) {
    add('L9', 'warn', `.glb ausente: public/${def.glb}`);
  }
}
for (const stageName of new Set(MAPS.flatMap((m) => m.beats.map((b) => b.stage)))) {
  if (!stage.STAGES[stageName]) add('L9', 'error', `beat aponta para cenário inexistente: ${stageName}`);
}

// ---------------------------------------------------------------------------
// L8 — alfa do still
// ---------------------------------------------------------------------------

for (const def of Object.values(stage.STAGES)) {
  const file = join(ROOT, 'public', def.still);
  if (!existsSync(file)) continue;
  const png = decodePng(readFileSync(file));
  if (png.channels !== 4) {
    add('L8', 'error', `${def.still}: ${png.channels} canais (precisa ser RGBA — rode key-still.mjs)`);
    continue;
  }
  let opaque = 0;
  let minX = png.width;
  let minY = png.height;
  let maxX = 0;
  let maxY = 0;
  for (let y = 0; y < png.height; y += 2) {
    for (let x = 0; x < png.width; x += 2) {
      if (png.data[(y * png.width + x) * 4 + 3] > 8) {
        opaque += 1;
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }
  const frac = opaque / ((png.width / 2) * (png.height / 2));
  if (frac < 0.1) add('L8', 'error', `${def.still}: só ${(frac * 100).toFixed(1)}% opaco — keying agressivo demais`);
  const box = calibration.blankBox;
  const tol = 4;
  if (Math.abs(minX - box.left) > tol || Math.abs(maxX - box.right) > tol || Math.abs(minY - box.top) > tol || Math.abs(maxY - box.bottom) > tol) {
    add(
      'L8',
      'error',
      `${def.still}: bbox opaco ${minX},${minY}..${maxX},${maxY} != blankBox ${box.left},${box.top}..${box.right},${box.bottom}`,
    );
  }
}

// ---------------------------------------------------------------------------
// Prova visual (--sheet): desenha o palco no frame
// ---------------------------------------------------------------------------

function drawSheet(frameNumber, map = MAPS[0]) {
  const beat = map.beatAt(frameNumber);
  if (!beat) return null;
  const def = stage.STAGES[beat.stage];
  const stillPath = join(ROOT, 'public', def.still);
  if (!existsSync(stillPath)) return null;
  const src = decodePng(readFileSync(stillPath));

  const out = new Uint8Array(WIDTH * HEIGHT * 4);
  // fundo
  for (let i = 0; i < WIDTH * HEIGHT; i += 1) {
    out[i * 4] = 11;
    out[i * 4 + 1] = 16;
    out[i * 4 + 2] = 38;
    out[i * 4 + 3] = 255;
  }
  const blend = (x, y, r, g, b, a) => {
    if (x < 0 || y < 0 || x >= WIDTH || y >= HEIGHT) return;
    const i = (y * WIDTH + x) * 4;
    const k = a / 255;
    out[i] = Math.round(out[i] * (1 - k) + r * k);
    out[i + 1] = Math.round(out[i + 1] * (1 - k) + g * k);
    out[i + 2] = Math.round(out[i + 2] * (1 - k) + b * k);
  };
  const rect = (x0, y0, x1, y1, r, g, b, a) => {
    for (let y = Math.max(0, Math.round(y0)); y < Math.min(HEIGHT, Math.round(y1)); y += 1) {
      for (let x = Math.max(0, Math.round(x0)); x < Math.min(WIDTH, Math.round(x1)); x += 1) blend(x, y, r, g, b, a);
    }
  };
  const stroke = (x0, y0, x1, y1, r, g, b, a, t = 3) => {
    rect(x0, y0, x1, y0 + t, r, g, b, a);
    rect(x0, y1 - t, x1, y1, r, g, b, a);
    rect(x0, y0, x0 + t, y1, r, g, b, a);
    rect(x1 - t, y0, x1, y1, r, g, b, a);
  };

  // 1) still do Sculta (downscale nearest, sem blur: é prova de geometria)
  const s = img.width / src.width;
  for (let y = Math.max(0, Math.floor(img.top)); y < Math.min(HEIGHT, Math.ceil(img.top + img.height)); y += 1) {
    for (let x = Math.max(0, Math.floor(img.left)); x < Math.min(WIDTH, Math.ceil(img.left + img.width)); x += 1) {
      const sx = Math.floor((x - img.left) / s);
      const sy = Math.floor((y - img.top) / s);
      if (sx < 0 || sy < 0 || sx >= src.width || sy >= src.height) continue;
      const i = (sy * src.width + sx) * src.channels;
      const a = src.channels === 4 ? src.data[i + 3] : 255;
      if (a > 8) blend(x, y, src.data[i], src.data[i + 1], src.data[i + 2], a);
    }
  }

  // 2) linha do chão (z=0)
  rect(0, floorY - 1, WIDTH, floorY + 1, 255, 255, 255, 220);
  // 3) faixa da UI do TikTok
  rect(0, HEIGHT - SAFE.bottom, WIDTH, HEIGHT, 255, 60, 80, 40);
  rect(WIDTH - SAFE.right, 0, WIDTH, HEIGHT, 255, 60, 80, 30);
  // 4) faixas de título e legenda
  stroke(SAFE.left, TITLE_BAND.top, WIDTH - SAFE.right, TITLE_BAND.bottom, 255, 210, 63, 150);
  stroke(SAFE.left, CAPTION_BAND.top, WIDTH - SAFE.right, CAPTION_BAND.bottom, 63, 200, 255, 170);
  // 5) caixas dos personagens
  for (const action of beat.actions) {
    if (action.characterId === 'sombra' && beat.id === 'reveal') continue;
    const cfg = require(join(TSC_OUT, 'src/characters/cast.js')).CAST[action.characterId];
    if (!cfg) continue;
    const isCat = action.characterId === 'sombra';
    const h = (isCat ? 0.5 : cfg.heightM) * PPM;
    const w = charWidth(isCat ? 0.5 : cfg.heightM, action.characterId);
    const progress = (frameNumber - beat.start) / Math.max(1, beat.end - beat.start);
    const x = timing.characterX(action, progress);
    const p = worldToFrame(x, 0, PPM);
    stroke(p.x - w / 2, p.y - h, p.x + w / 2, p.y, 46, 230, 168, 200, 2);
  }
  // 6) oclusores
  for (const o of def.occluders) {
    const tl = worldToFrame(o.x0, o.z1, PPM);
    const br = worldToFrame(o.x1, o.z0, PPM);
    stroke(tl.x, tl.y, br.x, br.y, 255, 210, 63, 220, 2);
  }
  // 7) origem do mundo
  rect(WIDTH / 2 - 6, floorY - 6, WIDTH / 2 + 6, floorY + 6, 255, 255, 255, 255);

  const file = join(
    ROOT,
    `out/proof/layout-${map.name}-${String(frameNumber).padStart(4, '0')}.png`,
  );
  mkdirSync(dirname(file), {recursive: true});
  writeFileSync(file, encodePng(WIDTH, HEIGHT, out));
  return file.replace(ROOT + '/', '');
}

const sheets = [];
if (wantSheet) {
  // Duas amostras por beat (início + meio): cobre a entrada e o clímax de cada
  // beat sem gerar 60 PNGs. O nome do arquivo carrega a história.
  for (const map of MAPS) {
    const frames = [];
    for (const beat of map.beats) {
      frames.push(beat.start);
      frames.push(Math.floor((beat.start + beat.end) / 2));
    }
    for (const frameNumber of [...new Set(frames)].sort((a, b) => a - b)) {
      const f = drawSheet(frameNumber, map);
      if (f) sheets.push(f);
    }
  }
}

// ---------------------------------------------------------------------------
// Relatório
// ---------------------------------------------------------------------------

const ok = problems.length === 0;
const report = {
  ok,
  fps: tokens.FPS,
  size: {width: WIDTH, height: HEIGHT},
  ppm: PPM,
  floorY,
  calibration: {scale: calibration.scale, originX: calibration.originX, originY: calibration.originY},
  stageRect: {left: Math.round(img.left), top: Math.round(img.top), width: Math.round(img.width), height: Math.round(img.height)},
  beats: Object.fromEntries(MAPS.map((m) => [m.name, m.beats.length])),
  problems,
  notes,
  sheets,
};

if (jsonOut) {
  process.stdout.write(JSON.stringify(report, null, 2) + '\n');
} else {
  console.log('Prova de layout (sem browser) — mesmas fórmulas do Remotion');
  console.log(`  frame ${WIDTH}x${HEIGHT} @${tokens.FPS}fps | ${PPM} px/m | chão y=${floorY}`);
  console.log(`  still posicionado em ${Math.round(img.left)},${Math.round(img.top)} (${Math.round(img.width)}x${Math.round(img.height)})`);
  console.log(
    `  histórias: ${MAPS.map((m) => `${m.name} ${m.beats.length} beats/${m.duration}f`).join(' | ')}` +
      ` | calibração ${calibration.scale} px/m`,
  );
  for (const n of notes) console.log(`  · ${n}`);
  for (const p of problems) console.log(`  ERRO ${p}`);
  if (sheets.length) {
    console.log('');
    for (const s of sheets) console.log(`  prova visual: ${s}`);
  }
  console.log('');
  console.log(ok ? '[layout] APROVADO' : `[layout] REPROVADO (${problems.length} erro(s))`);
}

process.exit(ok ? 0 : 1);
