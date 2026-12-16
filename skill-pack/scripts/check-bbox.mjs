#!/usr/bin/env node
/**
 * check-bbox.mjs — AVALIADOR da geometria 3D (Sculta).
 *
 * Roda TODAS as cenas em modo estrito e prova, com números, que:
 *   G1  `--strict` aceitou: água-tight, sem não-manifold, sem borda aberta, sem NaN
 *   G2  a cena cabe no envelope (scenes/envelope.json) — se um prop vaza, o
 *       auto-enquadramento muda, a escala muda e o stickman passa a flutuar
 *   G3  a parte de referência (`rodape`) existe, está no z=0 e tem a largura
 *       nominal — é a régua da calibração
 *   G4  existe chão e ele está em z=0 (pés do stickman)
 *   G5  peças não se interpenetram (lint de contato `Intersecting`) — z-fighting
 *       e sombra errada vêm daí
 *   G6  todo prop está apoiado (contato com chão/parede/outro prop) — nada flutua
 *
 * Sem estes 6, nenhum still entra na composição.
 *
 * Uso:
 *   node scripts/check-bbox.mjs                  # todas as cenas
 *   node scripts/check-bbox.mjs scenes/x.sculta  # uma cena
 *   node scripts/check-bbox.mjs --json
 *
 * Exit: 0 = todas aprovadas, 1 = alguma reprovada.
 */

import {readFileSync, writeFileSync, existsSync, readdirSync, mkdirSync} from 'node:fs';
import {basename, dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const jsonOut = argv.includes('--json');
const explicit = argv.filter((a) => a.endsWith('.sculta'));

const ENVELOPE = JSON.parse(readFileSync(join(ROOT, 'scenes/envelope.json'), 'utf8'));
const EPS = 1e-3;

function scenes() {
  if (explicit.length) return explicit.map((p) => resolve(ROOT, p));
  const dir = join(ROOT, 'scenes');
  return readdirSync(dir)
    .filter((f) => f.endsWith('.sculta'))
    .map((f) => join(dir, f))
    .sort();
}

function runSculta(file) {
  let raw;
  try {
    raw = execFileSync(
      'npx',
      ['-y', 'sculta-3d', 'eval', '--strict', '--scene', '--critique', '--json', file],
      {encoding: 'utf8', cwd: ROOT, stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 64 * 1024 * 1024},
    );
  } catch (err) {
    const out = (err.stdout || '') + (err.stderr || '');
    let parsed = null;
    try {
      parsed = JSON.parse(out);
    } catch {
      /* não é JSON */
    }
    return {
      ok: false,
      exitCode: err.status ?? -1,
      error: parsed?.error ?? out.trim().slice(0, 800) ?? 'falha sem saída',
    };
  }
  try {
    return JSON.parse(raw);
  } catch {
    return {ok: false, exitCode: 0, error: `saída não-JSON: ${raw.slice(0, 300)}`};
  }
}

const inside = (min, max, env) =>
  min[0] >= env.min[0] - EPS &&
  min[1] >= env.min[1] - EPS &&
  min[2] >= env.min[2] - EPS &&
  max[0] <= env.max[0] + EPS &&
  max[1] <= env.max[1] + EPS &&
  max[2] <= env.max[2] + EPS;

const fmt = (v) => v.map((n) => Number(n.toFixed(2)));

function check(file) {
  const name = basename(file, '.sculta');
  const d = runSculta(file);
  const problems = [];
  const notes = [];

  if (!d.ok) {
    problems.push(`G0 eval falhou (exit ${d.exitCode}): ${d.error}`);
    return {name, file: file.replace(ROOT + '/', ''), ok: false, problems, notes, parts: [], data: d};
  }

  const parts = Object.entries(d.parts ?? {}).map(([id, p]) => ({id, ...p}));
  if (parts.length === 0) problems.push('nenhuma parte nomeada — `--scene` exportaria vazio');

  // G1 — manifold
  for (const p of parts) {
    if (!p.watertight) problems.push(`G1 ${p.id}: não é água-tight`);
    if (p.non_manifold_edges > 0) problems.push(`G1 ${p.id}: ${p.non_manifold_edges} aresta(s) não-manifold`);
    if (p.boundary_edges > 0) problems.push(`G1 ${p.id}: ${p.boundary_edges} borda(s) aberta(s)`);
    if (p.nan_verts > 0) problems.push(`G1 ${p.id}: vértice NaN`);
    if (p.degenerate_faces > 0) notes.push(`G1 ${p.id}: ${p.degenerate_faces} face(s) degenerada(s)`);
  }

  // G2 — envelope
  let gMin = [Infinity, Infinity, Infinity];
  let gMax = [-Infinity, -Infinity, -Infinity];
  for (const p of parts) {
    gMin = gMin.map((v, i) => Math.min(v, p.bbox_min[i]));
    gMax = gMax.map((v, i) => Math.max(v, p.bbox_max[i]));
    if (!inside(p.bbox_min, p.bbox_max, ENVELOPE)) {
      problems.push(
        `G2 ${p.id} (${fmt(p.bbox_min)}..${fmt(p.bbox_max)}) vaza o envelope ` +
          `(${fmt(ENVELOPE.min)}..${fmt(ENVELOPE.max)}) — reenquadra a cena inteira`,
      );
    }
  }
  const envMatches =
    Math.abs(gMin[0] - ENVELOPE.min[0]) < 0.02 &&
    Math.abs(gMax[0] - ENVELOPE.max[0]) < 0.02 &&
    Math.abs(gMax[2] - ENVELOPE.max[2]) < 0.02;
  if (!envMatches) {
    problems.push(
      `G2 cena não preenche o envelope: global ${fmt(gMin)}..${fmt(gMax)} vs ` +
        `${fmt(ENVELOPE.min)}..${fmt(ENVELOPE.max)} — parede/chão fora de posição`,
    );
  }

  // G3 — referência (rodapé)
  const refId = ENVELOPE.reference.part;
  const ref = parts.find((p) => p.id === refId);
  if (!ref) {
    problems.push(`G3 parte de referência "${refId}" ausente — calibração impossível`);
  } else {
    if (Math.abs(ref.bbox_min[2]) > 0.005) {
      problems.push(`G3 ${refId} não começa em z=0 (z=${ref.bbox_min[2].toFixed(3)})`);
    }
    const w = ref.bbox_max[0] - ref.bbox_min[0];
    if (Math.abs(w - ENVELOPE.reference.widthM) > 0.02) {
      problems.push(`G3 ${refId} com ${w.toFixed(2)} m de largura (esperado ${ENVELOPE.reference.widthM} m)`);
    }
    if (Math.abs((ref.bbox_min[0] + ref.bbox_max[0]) / 2) > 0.02) {
      problems.push(`G3 ${refId} descentralizado em x (${ref.bbox_min[0]}..${ref.bbox_max[0]})`);
    }
  }

  // G4 — chão
  const floor = parts.find((p) => /^(chao|floor)/.test(p.id));
  if (!floor) {
    problems.push('G4 parte de chão ("chao") ausente — stickman flutuaria');
  } else if (Math.abs(floor.bbox_max[2]) > 0.005) {
    problems.push(`G4 chão não termina em z=0 (z=${floor.bbox_max[2].toFixed(3)})`);
  }

  // G5 — interpenetração
  const contacts = d.lint?.contacts ?? [];
  const allowed = new Set(
    (ENVELOPE.allowedIntersections ?? ['batente<->porta', 'chao<->parede']).flatMap((s) => {
      const [a, b] = s.split('<->');
      return [`${a}<->${b}`, `${b}<->${a}`];
    }),
  );
  for (const c of contacts) {
    if (c.kind === 'Intersecting') {
      const key = `${c.a}<->${c.b}`;
      if (!allowed.has(key)) {
        problems.push(`G5 ${c.a} interpenetra ${c.b} — adicione clearance ou una com add()`);
      } else {
        notes.push(`G5 ${c.a}<->${c.b} interpenetram (permitido: encaixe intencional)`);
      }
    }
    if (c.kind === 'DISJOINT' && c.min_distance > 0.02) {
      notes.push(`G6 ${c.a} e ${c.b} separados por ${c.min_distance.toFixed(3)} m`);
    }
  }
  if (d.lint && d.lint.clean === false && problems.length === 0) {
    notes.push('lint não está "clean" (apenas contatos permitidos/semânticos)');
  }

  // G6 — props apoiados: cada parte precisa de ao menos um contato
  const touching = new Set();
  for (const c of contacts) {
    if (c.kind === 'FlushContact' || c.kind === 'Intersecting' || c.min_distance < 0.02) {
      touching.add(c.a);
      touching.add(c.b);
    }
  }
  for (const p of parts) {
    if (!touching.has(p.id) && p.id !== refId) {
      problems.push(`G6 ${p.id} não toca em nada (prop flutuando)`);
    }
  }

  return {
    name,
    file: file.replace(ROOT + '/', ''),
    ok: problems.length === 0,
    problems,
    notes,
    parts: parts.map((p) => ({
      id: p.id,
      verts: p.verts,
      tris: p.tris,
      volume: Number((p.volume ?? 0).toFixed(3)),
      bbox: [fmt(p.bbox_min), fmt(p.bbox_max)],
    })),
    global: {min: fmt(gMin), max: fmt(gMax)},
    contacts: contacts.length,
  };
}

// ---------------------------------------------------------------------------

const files = scenes();
if (files.length === 0) {
  console.error('[bbox] nenhuma cena .sculta em scenes/');
  process.exit(1);
}

const results = files.map(check);
const failed = results.filter((r) => !r.ok);

if (existsSync(join(ROOT, 'out'))) {
  mkdirSync(join(ROOT, 'out/proof'), {recursive: true});
  writeFileSync(join(ROOT, 'out/proof/sculta-bbox.json'), JSON.stringify(results, null, 2) + '\n');
}

if (jsonOut) {
  process.stdout.write(JSON.stringify({ok: failed.length === 0, scenes: results}, null, 2) + '\n');
} else {
  for (const r of results) {
    const totalV = r.parts.reduce((a, p) => a + p.verts, 0);
    console.log(`${r.ok ? '✓' : '✗'} ${r.name}  ${r.parts.length} partes, ${totalV} vértices, ${r.contacts} contatos`);
    if (r.global) console.log(`   envelope global ${JSON.stringify(r.global.min)}..${JSON.stringify(r.global.max)}`);
    for (const n of r.notes) console.log(`   · ${n}`);
    for (const p of r.problems) console.log(`   ERRO ${p}`);
  }
  console.log('');
  console.log(
    failed.length === 0
      ? `[bbox] ${results.length} cena(s) aprovada(s) — geometria pronta para composição.`
      : `[bbox] ${failed.length} de ${results.length} cena(s) REPROVADA(S).`,
  );
}

process.exit(failed.length === 0 ? 0 : 1);
