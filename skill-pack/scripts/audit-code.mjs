#!/usr/bin/env node
/**
 * audit-code.mjs — AVALIADOR determinístico (separado do gerador).
 *
 * Não renderiza nada: lê o código-fonte e os artefatos e reprova a build se
 * qualquer invariante da skill for violada. É o "juiz" que o agente nunca
 * deve contornar — falha aqui = corrigir código, nunca afrouxar a regra.
 *
 * Uso:
 *   node scripts/audit-code.mjs              # relatório humano no stdout
 *   node scripts/audit-code.mjs --json        # saída JSON (para CI/agente)
 *   node scripts/audit-code.mjs --report out/proof/audit.md
 *
 * Exit: 0 = aprovado (com ou sem warnings), 1 = erro bloqueante.
 *
 * Checks (IDs estáveis — cite-os na memória de falhas):
 *   A1  FORBIDDEN_API        Math.random / Date.now / new Date / performance.now / fetch / setTimeout em src/
 *   A2  REMOTE_ASSET         URL remota em código (fonte web, imagem externa, áudio hotlink)
 *   A3  BEATS_CONTIGUOUS     beats cobrem [0, DURATION) sem buraco nem sobreposição
 *   A4  BEAT_FIELDS          todo beat tem narration/caption/camera/actions não vazios
 *   A5  DURATION_SYNC        Composition.durationInFrames === DURATION_FRAMES, fps/format dos tokens
 *   A6  SAFE_ZONES           CAPTION_BAND/TITLE_BAND dentro das safe zones do TikTok
 *   A7  CAPTION_FIT          legenda cabe em 2 linhas na largura segura
 *   A8  CAST_IDENTITY        characterId de cada action existe no CAST; ficha completa
 *   A9  STILLS_PRESENT       todo staticFile() referenciado existe em public/
 *   A10 SCENE_CALIBRATION    scene-calibration.json válido e coerente (scale/origin dentro da imagem)
 *   A11 RENDER_DETERMINISM   remotion.config.ts sem código de saída não determinístico
 *   A12 SCULTA_SCENES        cada .sculta tem floor (chão) + `--strict` documentado no wrapper
 */

import {readFileSync, existsSync, readdirSync, mkdirSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SRC = join(ROOT, 'src');
const PUBLIC = join(ROOT, 'public');

const results = [];
const add = (id, level, message, file) => results.push({id, level, message, file});

// ---------------------------------------------------------------------------
// Helpers de leitura/parse (sem dependências)
// ---------------------------------------------------------------------------

const read = (rel) => {
  const p = join(ROOT, rel);
  return existsSync(p) ? readFileSync(p, 'utf8') : null;
};

function walk(dir, out = []) {
  if (!existsSync(dir)) return out;
  for (const entry of readdirSync(dir, {withFileTypes: true})) {
    const p = join(dir, entry.name);
    if (entry.isDirectory()) walk(p, out);
    else out.push(p);
  }
  return out;
}

/** Remove comentários de bloco e de linha (preserva strings). */
function stripComments(code) {
  let out = '';
  let i = 0;
  let quote = null;
  while (i < code.length) {
    const c = code[i];
    const n = code[i + 1];
    if (quote) {
      out += c;
      if (c === '\\') {
        out += n ?? '';
        i += 2;
        continue;
      }
      if (c === quote) quote = null;
      i += 1;
      continue;
    }
    if (c === '"' || c === "'" || c === '`') {
      quote = c;
      out += c;
      i += 1;
      continue;
    }
    if (c === '/' && n === '/') {
      while (i < code.length && code[i] !== '\n') i += 1;
      continue;
    }
    if (c === '/' && n === '*') {
      i += 2;
      while (i < code.length && !(code[i] === '*' && code[i + 1] === '/')) i += 1;
      i += 2;
      continue;
    }
    out += c;
    i += 1;
  }
  return out;
}

/** Extrai o bloco `[...]` que começa em `marker` (bracket matching). */
function extractArray(code, marker) {
  const at = code.indexOf(marker);
  if (at < 0) return null;
  // Pula o tipo (`: Beat[] =`) e procura o `[` DEPOIS do `=`.
  const eq = code.indexOf('=', at);
  if (eq < 0) return null;
  const start = code.indexOf('[', eq);
  if (start < 0) return null;
  let depth = 0;
  let quote = null;
  for (let i = start; i < code.length; i += 1) {
    const c = code[i];
    if (quote) {
      if (c === '\\') i += 1;
      else if (c === quote) quote = null;
      continue;
    }
    if (c === '"' || c === "'" || c === '`') quote = c;
    else if (c === '[' || c === '{' || c === '(') depth += 1;
    else if (c === ']' || c === '}' || c === ')') {
      depth -= 1;
      if (depth === 0) return code.slice(start, i + 1);
    }
  }
  return null;
}

/** Quebra o conteúdo de um array de objetos no nível superior. */
function splitTopLevelObjects(arrayLiteral) {
  const body = arrayLiteral.slice(1, -1);
  const items = [];
  let depth = 0;
  let quote = null;
  let cur = '';
  for (let i = 0; i < body.length; i += 1) {
    const c = body[i];
    if (quote) {
      cur += c;
      if (c === '\\') {
        cur += body[i + 1] ?? '';
        i += 1;
      } else if (c === quote) quote = null;
      continue;
    }
    if (c === '"' || c === "'" || c === '`') {
      quote = c;
      cur += c;
      continue;
    }
    if (c === '{' || c === '[' || c === '(') depth += 1;
    if (c === '}' || c === ']' || c === ')') depth -= 1;
    if (c === ',' && depth === 0) {
      if (cur.trim()) items.push(cur.trim());
      cur = '';
      continue;
    }
    cur += c;
  }
  if (cur.trim()) items.push(cur.trim());
  return items;
}

const numField = (obj, key) => {
  const m = obj.match(new RegExp(`\\b${key}\\s*:\\s*(-?\\d+(?:\\.\\d+)?)`));
  return m ? Number(m[1]) : null;
};

const strField = (obj, key) => {
  const m = obj.match(new RegExp(`\\b${key}\\s*:\\s*(['"\`])((?:\\\\.|(?!\\1).)*)\\1`));
  return m ? m[2] : null;
};

const numConst = (code, name) => {
  const m = code.match(new RegExp(`export const ${name}\\s*=\\s*(-?\\d+(?:\\.\\d+)?)`));
  return m ? Number(m[1]) : null;
};

const objConst = (code, name) => {
  const m = code.match(new RegExp(`export const ${name}\\s*=\\s*\\{([\\s\\S]*?)\\n\\}`));
  return m ? m[1] : null;
};

const numInObject = (body, key) => {
  if (!body) return null;
  const m = body.match(new RegExp(`\\b${key}\\s*:\\s*(-?\\d+(?:\\.\\d+)?)`));
  return m ? Number(m[1]) : null;
};


/** Avaliador mínimo de expressões (números, constantes e + - * /) — sem eval(). */
function evalExpr(src, env = {}) {
  const s = String(src);
  let i = 0;
  const skip = () => {
    while (i < s.length && /\s/.test(s[i])) i += 1;
  };
  function primary() {
    skip();
    if (s[i] === '(') {
      i += 1;
      const v = expr();
      skip();
      if (s[i] === ')') i += 1;
      return v;
    }
    if (s[i] === '-') {
      i += 1;
      return -primary();
    }
    const m = /^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?|^\d+(?:\.\d+)?/.exec(s.slice(i));
    if (!m) throw new Error(`expressão inválida: ${s}`);
    i += m[0].length;
    if (/^\d/.test(m[0])) return Number(m[0]);
    const v = m[0].split('.').reduce((o, k) => (o == null ? o : o[k]), env);
    if (typeof v !== 'number') throw new Error(`constante desconhecida: ${m[0]}`);
    return v;
  }
  function term() {
    let v = primary();
    for (;;) {
      skip();
      const c = s[i];
      if (c === '*' || c === '/') {
        i += 1;
        const r = primary();
        v = c === '*' ? v * r : v / r;
      } else return v;
    }
  }
  function expr() {
    let v = term();
    for (;;) {
      skip();
      const c = s[i];
      if (c === '+' || c === '-') {
        i += 1;
        const r = term();
        v = c === '+' ? v + r : v - r;
      } else return v;
    }
  }
  return expr();
}

/** Valor de uma chave dentro de um corpo `{a: 1, b: X + 2}`. */
function objValue(body, key, env) {
  if (!body) return null;
  const m = body.match(new RegExp(`\\b${key}\\s*:\\s*([^,\\n}]+)`));
  if (!m) return null;
  try {
    return evalExpr(m[1].trim(), env);
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Coleta de fontes
// ---------------------------------------------------------------------------

const sourceFiles = walk(SRC).filter((f) => /\.(ts|tsx)$/.test(f));
const relPath = (p) => p.replace(ROOT + '/', '');

// ---------------------------------------------------------------------------
// A1 / A2 — pureza e offline
// ---------------------------------------------------------------------------

const FORBIDDEN = [
  {re: /\bMath\.random\s*\(/, why: 'Math.random (use mulberry32 de tokens.ts)'},
  {re: /\bDate\.now\s*\(/, why: 'Date.now (frame é a única fonte de tempo)'},
  {re: /\bnew Date\s*\(/, why: 'new Date' },
  {re: /\bperformance\.now\s*\(/, why: 'performance.now'},
  {re: /\bfetch\s*\(/, why: 'fetch (assets são locais via staticFile)'},
  {re: /\bsetTimeout\s*\(/, why: 'setTimeout (timing vem do beat map)'},
  {re: /\bsetInterval\s*\(/, why: 'setInterval'},
  {re: /\buseEffect\s*\(/, why: 'useEffect (componente deve ser função pura do frame)'},
  {re: /\bdelayRender\s*\(/, why: 'delayRender (nada assíncrono no render)'},
];

for (const file of sourceFiles) {
  const code = stripComments(readFileSync(file, 'utf8'));
  for (const {re, why} of FORBIDDEN) {
    if (re.test(code)) add('A1', 'error', `API proibida: ${why}`, relPath(file));
  }
  for (const line of code.split('\n')) {
    const url = line.match(/https?:\/\/[^\s'"`)]+/);
    if (url) add('A2', 'error', `URL remota em código: ${url[0]}`, relPath(file));
    if (/@import\s+url|fonts\.googleapis|fonts\.gstatic/.test(line)) {
      add('A2', 'error', 'fonte web (quebra determinismo/offline)', relPath(file));
    }
  }
}

// ---------------------------------------------------------------------------
// A3 / A4 — beat map
// ---------------------------------------------------------------------------

// Cada história tem o seu beat map; todos passam pelas MESMAS regras.
const BEAT_MAPS = [
  {file: 'src/timing.ts', arrayName: 'export const BEATS', durationName: 'DURATION_FRAMES'},
  {
    file: 'src/stories/cidade.ts',
    arrayName: 'export const CIDADE_BEATS',
    durationName: 'CIDADE_DURATION_FRAMES',
  },
];

let fps = 30;

function auditBeatMap({file, arrayName, durationName}) {
  const timing = read(file);
  let beats = [];
if (!timing) {
  add('A3', 'error', 'src/timing.ts ausente', file);
} else {
  const literal = extractArray(timing, arrayName);
  if (!literal) {
    add('A3', 'error', `não encontrei \`${arrayName}: Beat[] = [...]\``, file);
  } else {
    const raw = splitTopLevelObjects(literal);
    beats = raw.map((obj, i) => ({
      index: i,
      id: strField(obj, 'id') ?? `beat-${i}`,
      start: numField(obj, 'start'),
      end: numField(obj, 'end'),
      narration: strField(obj, 'narration'),
      caption: strField(obj, 'caption'),
      emphasis: /emphasis\s*:/.test(obj),
      camera: (obj.match(/camera\s*:\s*\{\s*type\s*:\s*'([a-z]+)'/) ?? [])[1] ?? null,
      actions: (obj.match(/(?:^|[\s[,{])actions\s*:\s*\[([\s\S]*?)\]\s*,?\s*(?:title|stage|wipeAt|\}|$)/) ?? [])[1] ?? null,
      stage: strField(obj, 'stage'),
      title: strField(obj, 'title'),
      wipeAt: numField(obj, 'wipeAt'),
    }));

    // DURATION_FRAMES (aceita `15 * FPS`) e `end: DURATION_FRAMES` nos beats.
    const durationLiteral = timing.match(new RegExp(`export const ${durationName}\\s*=\\s*([^;]+);`));
    const dur = durationLiteral ? evalExpr(durationLiteral[1].replace(/\bFPS\b/g, '30').trim()) : null;
    for (const b of beats) {
      if (b.end === null) {
        const pos = timing.indexOf(`id: '${b.id}'`);
        const raw = pos >= 0 ? timing.slice(pos, pos + 900) : '';
        if (/\bend\s*:\s*[A-Z_]*DURATION_FRAMES/.test(raw)) b.end = dur;
      }
    }

    // A3 — continuidade
    if (beats.length < 2) add('A3', 'error', 'beat map com menos de 2 beats', file);
    if (beats[0]?.start !== 0) {
      add('A3', 'error', `primeiro beat começa em ${beats[0]?.start}, esperado 0`, file);
    }
    for (let i = 0; i < beats.length; i += 1) {
      const b = beats[i];
      if (b.start === null || b.end === null) {
        add('A3', 'error', `beat "${b.id}" sem start/end numérico`, file);
        continue;
      }
      if (b.end <= b.start) {
        add('A3', 'error', `beat "${b.id}" com end<=start (${b.start}..${b.end})`, file);
      }
      const next = beats[i + 1];
      if (next && next.start !== b.end) {
        add(
          'A3',
          'error',
          `buraco/sobreposição entre "${b.id}" (fim ${b.end}) e "${next.id}" (início ${next.start})`,
          file,
        );
      }
    }
    if (dur !== null && beats.length && beats[beats.length - 1].end !== dur) {
      add('A3', 'error', `último beat termina em ${beats[beats.length - 1].end}, DURATION=${dur}`, file);
    }

    // A4 — campos
    for (const b of beats) {
      if (!b.narration) add('A4', 'error', `beat "${b.id}" sem narration`, file);
      if (!b.caption) add('A4', 'error', `beat "${b.id}" sem caption`, file);
      if (!b.camera) add('A4', 'error', `beat "${b.id}" sem camera`, file);
      if (!b.actions) add('A4', 'error', `beat "${b.id}" sem actions`, file);
      if (!b.emphasis) add('A4', 'warn', `beat "${b.id}" sem emphasis (locução sem ênfase)`, file);
      if (b.caption && b.caption.length > 52) {
        add('A4', 'warn', `beat "${b.id}": caption com ${b.caption.length} chars (>52)`, file);
      }
      if (b.narration && b.end - b.start > 0) {
        const target = ((b.end - b.start) / 30) * 2.8; // ~2.8 palavras/s (narração TikTok ágil)
        const words = b.narration.split(/\s+/).filter(Boolean).length;
        if (words > target * 1.6) {
          add('A4', 'warn', `beat "${b.id}": ${words} palavras não cabem em ${((b.end - b.start) / 30).toFixed(1)}s`, file);
        }
      }
    }
  }
}
  return beats;
}


let beats = BEAT_MAPS.flatMap(auditBeatMap);
void beats;

// ---------------------------------------------------------------------------
// A5 / A6 / A7 — formato, safe zones, legenda
// ---------------------------------------------------------------------------

const tokens = read('src/styles/tokens.ts');
let WIDTH = 1080;
let HEIGHT = 1920;
if (!tokens) {
  add('A6', 'error', 'src/styles/tokens.ts ausente', 'src/styles/tokens.ts');
} else {
  WIDTH = numConst(tokens, 'WIDTH') ?? WIDTH;
  HEIGHT = numConst(tokens, 'HEIGHT') ?? HEIGHT;
  fps = numConst(tokens, 'FPS') ?? fps;
  if (WIDTH * 16 !== HEIGHT * 9) {
    add('A6', 'error', `formato ${WIDTH}x${HEIGHT} não é 9:16`, 'src/styles/tokens.ts');
  }
  if (fps !== 30) add('A6', 'warn', `fps=${fps} (padrão da skill: 30)`, 'src/styles/tokens.ts');

  const safe = objConst(tokens, 'SAFE');
  const capBand = objConst(tokens, 'CAPTION_BAND');
  const titleBand = objConst(tokens, 'TITLE_BAND');
  const env = {WIDTH, HEIGHT, FPS: fps};
  const sLeft = numInObject(safe, 'left') ?? 0;
  const sRight = numInObject(safe, 'right') ?? 0;
  const sTop = numInObject(safe, 'top') ?? 0;
  const sBottom = numInObject(safe, 'bottom') ?? 0;
  env.SAFE = {left: sLeft, right: sRight, top: sTop, bottom: sBottom};

  if (capBand) {
    const top = objValue(capBand, 'top', env);
    const bottom = objValue(capBand, 'bottom', env);
    if (top === null || bottom === null) {
      add('A6', 'error', 'CAPTION_BAND sem top/bottom numéricos', 'src/styles/tokens.ts');
    } else {
      if (bottom > HEIGHT - sBottom) {
        add('A6', 'error', `CAPTION_BAND.bottom=${bottom} invade a UI inferior (${HEIGHT - sBottom})`, 'src/styles/tokens.ts');
      }
      if (top < HEIGHT * 0.5) {
        add('A6', 'error', `CAPTION_BAND.top=${top} alto demais (legenda no meio da ação)`, 'src/styles/tokens.ts');
      }
      if (bottom - top < 100) {
        add('A6', 'warn', 'CAPTION_BAND com menos de 100px de altura', 'src/styles/tokens.ts');
      }
    }
  }
  if (titleBand) {
    const top = objValue(titleBand, 'top', env);
    if (top !== null && top < sTop) {
      add('A6', 'error', `TITLE_BAND.top=${top} invade a status bar (${sTop})`, 'src/styles/tokens.ts');
    }
  }

  // A7 — cabe em 2 linhas?
  const captionSize = numInObject(objConst(tokens, 'FONT_SIZE'), 'caption') ?? 58;
  const usable = WIDTH - sLeft - sRight - 24;
  const perLine = Math.floor(usable / (captionSize * 0.52));
  for (const b of beats) {
    if (!b.caption) continue;
    const words = b.caption.split(/\s+/).filter(Boolean);
    // Mesma regra do SafeCaption: 2 linhas se passar de 7 palavras OU da largura.
    const twoLines = words.length > 7 || b.caption.length > perLine;
    const mid = Math.ceil(words.length / 2);
    const lineA = twoLines ? words.slice(0, mid).join(' ') : b.caption;
    const lineB = twoLines ? words.slice(mid).join(' ') : '';
    for (const line of [lineA, lineB].filter(Boolean)) {
      if (line.length > perLine) {
        add('A7', 'error', `beat "${b.id}": linha "${line.slice(0, 24)}…" com ${line.length} chars (máx ${perLine})`, 'src/timing.ts');
      }
    }
    if (twoLines && words.length > 16) {
      add('A7', 'warn', `beat "${b.id}": ${words.length} palavras em 2 linhas`, 'src/timing.ts');
    }
  }
}

const root = read('src/Root.tsx');
if (!root) {
  add('A5', 'error', 'src/Root.tsx ausente', 'src/Root.tsx');
} else {
  const compositions = root.match(/durationInFrames=\{([A-Z_]*DURATION_FRAMES)\}/g) ?? [];
  if (compositions.length === 0) {
    add('A5', 'error', 'Composition sem durationInFrames={...DURATION_FRAMES}', 'src/Root.tsx');
  }
  if (!/durationInFrames=\{CIDADE_DURATION_FRAMES\}/.test(root)) {
    add('A5', 'warn', 'história de 1 min (NaMinhaCidade) não está registrada no Root', 'src/Root.tsx');
  }
  if (!/fps=\{FPS\}/.test(root) || !/width=\{WIDTH\}/.test(root) || !/height=\{HEIGHT\}/.test(root)) {
    add('A5', 'error', 'Composition não usa FPS/WIDTH/HEIGHT de tokens.ts', 'src/Root.tsx');
  }
}

// ---------------------------------------------------------------------------
// A8 — identidade do cast
// ---------------------------------------------------------------------------

const cast = read('src/characters/cast.ts');
if (!cast) {
  add('A8', 'error', 'src/characters/cast.ts ausente', 'src/characters/cast.ts');
} else {
  const castBlock = cast.slice(cast.indexOf('export const CAST'));
  const ids = [...castBlock.matchAll(/^\s*([a-z0-9_]+)\s*:\s*[A-Z_]+,/gm)].map((m) => m[1]);
  if (ids.length === 0) add('A8', 'error', 'CAST vazio', 'src/characters/cast.ts');

  // Fichas exportadas: cada uma precisa da paleta completa.
  for (const m of cast.matchAll(/export const ([A-Z_]+)\s*:\s*CharacterConfig\s*=\s*\{([\s\S]*?)\n\};/g)) {
    const [, name, body] = m;
    for (const key of ['skin', 'hair', 'top', 'bottom', 'shoes', 'accent']) {
      if (!new RegExp(`\\b${key}\\s*:\\s*'#[0-9a-fA-F]{3,8}'`).test(body)) {
        add('A8', 'error', `${name}: palette.${key} ausente ou não-hex`, 'src/characters/cast.ts');
      }
    }
    for (const key of ['hair', 'outfit', 'accessory']) {
      if (!new RegExp(`\\b${key}\\s*:\\s*'[a-z]+'`).test(body)) {
        add('A8', 'error', `${name}: ${key} ausente`, 'src/characters/cast.ts');
      }
    }
    const h = numField(body, 'heightM');
    if (h === null || h < 1.2 || h > 2.1) {
      add('A8', 'error', `${name}: heightM inválido (${h})`, 'src/characters/cast.ts');
    }
  }

  const used = new Set();
  // o CAST é global: um personagem usado em QUALQUER história está em uso
  const STORIES = readdirSync(join(SRC, 'stories')).filter((f) => f.endsWith('.ts'));
  const beatSources = [beats.map((b) => b.actions || '').join('\n'), ...STORIES.map((f) => read(`src/stories/${f}`) || '')];
  for (const b of beatSources) {
    if (!b) continue;
    for (const m of b.matchAll(/characterId\s*:\s*['"]([a-z0-9_]+)['"]/g)) used.add(m[1]);
  }
  for (const id of used) {
    if (!ids.includes(id)) {
      add('A8', 'error', `beat usa characterId "${id}" que não existe no CAST`, 'src/timing.ts');
    }
  }
  const unused = ids.filter((id) => !used.has(id));
  if (unused.length) add('A8', 'warn', `personagens no CAST sem uso: ${unused.join(', ')}`, 'src/characters/cast.ts');
}

// ---------------------------------------------------------------------------
// A9 — stills referenciados existem em public/
// ---------------------------------------------------------------------------

const referenced = new Set();
for (const file of sourceFiles) {
  const code = stripComments(readFileSync(file, 'utf8'));
  for (const m of code.matchAll(/staticFile\(\s*['"`]([^'"`]+)['"`]\s*\)/g)) referenced.add(m[1]);
  for (const m of code.matchAll(/src=\{?['"`](stills\/[^'"`]+)['"`]/g)) referenced.add(m[1]);
  for (const m of code.matchAll(/['"`](stills\/[a-z0-9\-]+\.png)['"`]/g)) referenced.add(m[1]);
}
for (const rel of referenced) {
  // Caminho DINÂMICO (template literal com ${...}): não dá para provar arquivo
  // por arquivo aqui — prova-se o DIRETÓRIO (o gate G9 prova cada beat).
  if (rel.includes('${')) {
    const dir = rel
      .split('/')
      .filter((seg) => !seg.includes('${'))
      .join('/')
      .replace(/\/[^/]*$/, '');
    if (!existsSync(join(PUBLIC, dir))) {
      add('A9', 'error', `diretório de áudio referenciado não existe: public/${dir}`, 'public/');
    }
    continue;
  }
  if (!existsSync(join(PUBLIC, rel))) {
    add('A9', 'error', `still referenciado não existe: public/${rel} (rode npm run sculta:scene)`, 'public/');
  }
}
if (referenced.size === 0) {
  add('A9', 'warn', 'nenhum still Sculta referenciado por staticFile()', 'src/');
}

// ---------------------------------------------------------------------------
// A10 — calibração
// ---------------------------------------------------------------------------

const calib = read('src/scene-calibration.json');
if (!calib) {
  add('A10', 'error', 'src/scene-calibration.json ausente', 'src/scene-calibration.json');
} else {
  let cal = null;
  try {
    cal = JSON.parse(calib);
  } catch (err) {
    add('A10', 'error', `JSON inválido: ${err.message}`, 'src/scene-calibration.json');
  }
  if (cal) {
    for (const key of ['imgW', 'imgH', 'scale', 'originX', 'originY']) {
      if (typeof cal[key] !== 'number' || !Number.isFinite(cal[key])) {
        add('A10', 'error', `campo ${key} ausente/inválido`, 'src/scene-calibration.json');
      }
    }
    if (cal.originX > cal.imgW || cal.originX < 0) {
      add('A10', 'error', `originX=${cal.originX} fora da imagem (${cal.imgW})`, 'src/scene-calibration.json');
    }
    if (cal.originY > cal.imgH || cal.originY < 0) {
      add('A10', 'error', `originY=${cal.originY} fora da imagem (${cal.imgH})`, 'src/scene-calibration.json');
    }
    if (typeof cal.scale === 'number' && (cal.scale < 20 || cal.scale > 400)) {
      add('A10', 'warn', `scale=${cal.scale} px/m suspeito (20..400)`, 'src/scene-calibration.json');
    }
    if (typeof cal.originY === 'number' && cal.originY < cal.imgH * 0.5) {
      add('A10', 'warn', 'originY na metade superior do still — chão muito alto?', 'src/scene-calibration.json');
    }
  }
}

// ---------------------------------------------------------------------------
// A11 — determinismo do render
// ---------------------------------------------------------------------------

const remotionCfg = read('remotion.config.ts');
if (!remotionCfg) {
  add('A11', 'error', 'remotion.config.ts ausente', 'remotion.config.ts');
} else {
  if (/Config\.setConcurrency\(\s*[2-9]/.test(remotionCfg)) {
    add('A11', 'warn', 'concurrency > 1 pode alterar ordem de frames', 'remotion.config.ts');
  }
  if (!/setPixelFormat\(\s*['"]yuv420p['"]\s*\)/.test(remotionCfg)) {
    add('A11', 'warn', "pixel format != yuv420p (compatibilidade TikTok)", 'remotion.config.ts');
  }
  if (/setChromiumOpenGlRenderer\(\s*['"](angle-egl|swiftshader)['"]/.test(remotionCfg)) {
    add('A11', 'warn', 'renderer não-Vulkan pode gerar diferença sub-pixel entre máquinas', 'remotion.config.ts');
  }
}

// ---------------------------------------------------------------------------
// A12 — cenas Sculta
// ---------------------------------------------------------------------------

const scenesDir = join(ROOT, 'scenes');
const scenes = existsSync(scenesDir) ? readdirSync(scenesDir).filter((f) => f.endsWith('.sculta')) : [];
if (scenes.length === 0) {
  add('A12', 'error', 'nenhuma cena .sculta em scenes/', 'scenes/');
}
for (const scene of scenes) {
  const body = stripComments(readFileSync(join(scenesDir, scene), 'utf8'));
  if (!/\bchao\b|\bfloor\b/.test(body)) {
    add('A12', 'error', `${scene}: sem parte de chão (stickman flutua sem piso 3D)`, `scenes/${scene}`);
  }
  if (!/^\s*[A-Za-z_][A-Za-z0-9_]*\s*=/m.test(body)) {
    add('A12', 'warn', `${scene}: nenhuma parte nomeada (--scene exporta nada)`, `scenes/${scene}`);
  }
  // Analisa cada parte pelo BLOCO até a próxima (o material vem nas linhas "| ...").
  const partRe = /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=/gm;
  const marks = [...body.matchAll(partRe)].map((m) => ({name: m[1], at: m.index}));
  for (let i = 0; i < marks.length; i += 1) {
    const from = marks[i].at;
    const to = i + 1 < marks.length ? marks[i + 1].at : body.length;
    const block = body.slice(from, to);
    if (/\b(mat|color)\s*\(/.test(block)) continue;
    add('A12', 'warn', `${scene}: parte "${marks[i].name}" sem material (renderiza cinza padrão)`, `scenes/${scene}`);
  }
}

const wrapper = read('scripts/sculta-scene.sh');
if (!wrapper) {
  add('A12', 'error', 'scripts/sculta-scene.sh ausente', 'scripts/sculta-scene.sh');
} else {
  if (!/--strict/.test(wrapper)) add('A12', 'error', 'wrapper Sculta não usa --strict', 'scripts/sculta-scene.sh');
  if (!/--critique/.test(wrapper)) add('A12', 'warn', 'wrapper Sculta não usa --critique', 'scripts/sculta-scene.sh');
  if (!/--scene/.test(wrapper)) add('A12', 'error', 'wrapper Sculta não usa --scene (exportaria só a última parte)', 'scripts/sculta-scene.sh');
}

// ---------------------------------------------------------------------------
// Relatório
// ---------------------------------------------------------------------------

const errors = results.filter((r) => r.level === 'error');
const warnings = results.filter((r) => r.level === 'warn');
const byId = new Map();
for (const r of results) {
  if (!byId.has(r.id)) byId.set(r.id, []);
  byId.get(r.id).push(r);
}

const lines = [];
lines.push('# Auditoria determinística (audit-code.mjs)');
lines.push('');
lines.push(`- Fonte: ${sourceFiles.length} arquivos em src/`);
lines.push(`- Beats: ${beats.length}`);
lines.push(`- Erros: ${errors.length} | Warnings: ${warnings.length}`);
lines.push(`- Veredito: ${errors.length === 0 ? 'APROVADO' : 'REPROVADO'}`);
lines.push('');
for (const [id, rows] of [...byId.entries()].sort()) {
  lines.push(`## ${id} (${rows.filter((r) => r.level === 'error').length} erro(s), ${rows.filter((r) => r.level === 'warn').length} warn)`);
  for (const r of rows) {
    lines.push(`- ${r.level === 'error' ? 'ERRO' : 'WARN'} \`${r.file ?? '-'}\` — ${r.message}`);
  }
  lines.push('');
}

const jsonFlag = process.argv.includes('--json');
const reportIdx = process.argv.indexOf('--report');
const reportPath = reportIdx > -1 ? process.argv[reportIdx + 1] : null;
if (reportPath) {
  mkdirSync(dirname(resolve(ROOT, reportPath)), {recursive: true});
  writeFileSync(resolve(ROOT, reportPath), lines.join('\n'));
}

if (jsonFlag) {
  process.stdout.write(JSON.stringify({ok: errors.length === 0, errors, warnings, beats: beats.map((b) => b.id), report: reportPath}, null, 2) + '\n');
} else {
  process.stdout.write(lines.join('\n') + '\n');
}
process.exit(errors.length === 0 ? 0 : 1);
