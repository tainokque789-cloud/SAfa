/**
 * preview.js — a CASA em primeira pessoa, no navegador.
 *
 * Três modos:
 *   · ANDAR   — WASD/setas + mouse (pointer lock) ou arrastar; você é o urso.
 *   · ASSISTIR— tour automático de 70 s SEM corte, com a narração e a legenda
 *               palavra por palavra (mesma grade do vídeo de 70 s).
 *   · URSO    — órbita 3D no personagem, para aprovar o modelo.
 *
 * Determinismo: a câmera do tour é uma função pura de `t` (keyframes +
 * smoothstep). Nada de Math.random() no estado — o mesmo t dá o mesmo quadro,
 * e é isso que permite renderizar o vídeo depois sem "câmera diferente".
 */

import * as THREE from '../vendor/three.module.js';
import {buildHouse} from './house.js';
import {bearPose, POT_IN_HAND} from './world.js';
import {PATH, BEAR_CUES, TOTAL as TOTAL_S, cameraAt as planCameraAt, bearAt, toCam, POT_BEAT, lightFx, CUTS} from './plan.js';

const $ = (id) => document.getElementById(id);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = (x) => {
  const t = clamp(x, 0, 1);
  return t * t * (3 - 2 * t);
};

// ───────────────────────────────────────────────────────── grade da narração
// start/end em SEGUNDOS (a mesma grade de 70 s: 0,10,19.667,29.667,40.667,
// 50.333,59.667,70). `dur` é a duração REAL do mp3 (ffprobe), usada para
// distribuir as palavras — legenda acompanha a voz, não o contrário.
export const BEATS = [
  // ── INTRODUÇÃO: o personagem está na SALA e só chega na cozinha no 23º s.
  // (o roteiro antigo começava na cozinha com o personagem já lá dentro)
  {
    id: 'int-sala', start: 0, end: 9, room: 'sala', title: 'A CASA FICA QUIETA', dur: 8.016,
    text: 'Você está na sala quando a casa fica quieta. A televisão perde o sinal e ninguém trocou de canal.',
  },
  {
    id: 'int-corredor', start: 9, end: 16.8, room: 'corredor', title: 'O CHEIRO', dur: 6.816,
    text: 'Você levanta. O corredor está mais escuro do que ontem, e tem um cheiro doce vindo da cozinha.',
  },
  {
    id: 'int-cozinha', start: 16.8, end: 23, room: 'cozinha', title: 'A PORTA ABERTA', dur: 5.208,
    text: 'A porta da cozinha está aberta e a luz está acesa. Alguém esteve aqui.',
  },
  // ── A PARTIR DAQUI: os 7 blocos originais, agora começando na cozinha ────
  {
    id: 'aviso', start: 23, end: 33, room: 'cozinha', title: 'NÃO SE MOVA', dur: 8.688,
    text: 'Se você ver o urso na sua cozinha no escuro, não corra. Fique imóvel e encoste o mel no chão.',
  },
  {
    id: 'regra', start: 33, end: 42.667, room: 'cozinha', title: 'ESCUTE', dur: 8.448,
    text: 'Ele não corre atrás de quem foge. Ele segue o som da respiração. E odeia quando você tenta esconder o doce.',
  },
  {
    id: 'passos', start: 42.667, end: 52.667, room: 'garagem', title: 'SEM PASSOS', dur: 8.904,
    text: 'A primeira coisa que você vai notar é que não há passos. O chão de cerâmica não faz barulho, mesmo quando ele está a dois metros de você.',
  },
  {
    id: 'pote-vazio', start: 52.667, end: 63.667, room: 'cozinha', title: 'POTE VAZIO', dur: 9.984,
    text: 'Se o pote estiver vazio, o sorriso dele não muda. Só a cabeça vira devagar na sua direção, como se estivesse escutando o seu pulso.',
  },
  {
    id: 'nao-olhe', start: 63.667, end: 73.333, room: 'banheiro', title: 'NÃO OLHE', dur: 7.848,
    text: 'Não olhe nos olhos dele quando ele abaixar. Se você desviar o olhar antes da hora, ele sabe que você está com medo.',
  },
  {
    id: 'fareja', start: 73.333, end: 82.667, room: 'banheiro', title: 'ELE FAREJA', dur: 7.824,
    text: 'Ele vai farejar a tampa devagar. Se a sua mão tremer e o vidro bater, o clima muda na mesma hora.',
  },
  {
    id: 'fim', start: 82.667, end: 93, room: 'quarto', title: 'NÃO PISQUE', dur: 8.976,
    text: 'Deixe ele levar o pote e não pisque até ouvir a porta bater. Se você ver o urso na sua cozinha, não corra.',
  },
];

const TOTAL = TOTAL_S; // 93 s — a fonte da verdade é site/house/plan.js
if (Math.abs(BEATS[BEATS.length - 1].end - TOTAL) > 0.01) console.warn('[casa] grade dos beats ≠ plano');

/** Palavras do beat com início/fim em segundos (proporcional ao tamanho). */
function wordTimings(beat) {
  const words = beat.text.split(/\s+/).filter(Boolean);
  const gap = 0.28;
  const available = Math.max(1, beat.dur - gap);
  const weights = words.map((w) => Math.max(2, w.replace(/[^\p{L}\p{N}]/gu, '').length));
  const sum = weights.reduce((a, b) => a + b, 0);
  let acc = beat.start + gap;
  return words.map((w, i) => {
    const d = (weights[i] / sum) * available;
    const item = {word: w, t0: acc, t1: acc + d};
    acc += d;
    return item;
  });
}

/**
 * FATIA em pedaços de 3–6 palavras (gate 1): o vídeo é TikTok, a legenda tem
 * de trocar dentro do ritmo da fala, no máximo 2 linhas. Corta de preferência
 * na pontuação; se sobrar 1–2 palavras no fim, reequilibra com o pedaço
 * anterior em vez de deixar um "flah" de duas palavras sozinho.
 */
function chunkWords(words) {
  const parts = [];
  let cur = [];
  for (const w of words) {
    cur.push(w);
    const pontua = /[.!?,;:]$/.test(w.word);
    if (cur.length >= 6 || (pontua && cur.length >= 3)) {
      parts.push(cur);
      cur = [];
    }
  }
  if (cur.length) parts.push(cur);
  // reequilíbrio: nenhum pedaço com menos de 3 palavras
  for (let i = parts.length - 1; i > 0; i--) {
    while (parts[i].length < 3 && parts[i - 1].length > 4) parts[i].unshift(parts[i - 1].pop());
    // ainda sobrou 1-2 (o vizinho também não pode ceder): FUNDE, e se passar de
    // 6 divide no meio — melhor uma troca de 5 do que um "não corra." sozinho
    if (parts[i].length < 3) {
      const merged = [...parts[i - 1], ...parts[i]];
      if (merged.length <= 6) {
        parts.splice(i - 1, 2, merged); // 4 ou 5 juntas: um pedaço só
      } else {
        const half = Math.ceil(merged.length / 2);
        parts.splice(i - 1, 2, merged.slice(0, half), merged.slice(half));
      }
    }
  }
  if (parts.length > 1 && parts[0].length < 3) parts[1].unshift(...parts.shift());
  return parts;
}

const TIMED = BEATS.map((b, bi) => {
  const words = wordTimings(b);
  const parts = chunkWords(words);
  const chunks = parts.map((ws, i) => ({
    beat: b.id,
    bi,
    i,
    words: ws,
    t0: ws[0].t0 - 0.05,
    // o fim é FECHADO depois, no pedaço seguinte: sem isso sobrava um buraco
    // de 0,23 s sem legenda em toda troca de bloco
    t1: b.end,
  }));
  return {...b, words, chunks};
});

/** Todos os pedaços, em ordem — é o que a legenda do quadro procura. */
const CHUNKS = TIMED.flatMap((b) => b.chunks);
// legenda CONTÍNUA: cada pedaço dura até o começo do próximo (sem buraco)
for (let i = 0; i < CHUNKS.length - 1; i++) CHUNKS[i].t1 = CHUNKS[i + 1].t0;

/** Câmera do tour (reexportada do plano): {pos:[x,y,z], look:[x,y,z]}. */
export const cameraAt = planCameraAt;
export {BEAR_CUES};

// ──────────────────────────────────────────────────────────────────── o app
export function start() {
  const canvas = $('c');
  const params = new URLSearchParams(location.search);
  const renderer = new THREE.WebGLRenderer({
    canvas,
    // ?aa=0 desliga o MSAA — usado no render offline (software GL paga caro por amostra)
    antialias: params.get('aa') !== '0',
    powerPreference: 'high-performance',
    preserveDrawingBuffer: true,
  });
  let pixelCap = 1.25;
  renderer.setPixelRatio(Math.min(devicePixelRatio, pixelCap));
  console.info('[casa] build', window.__BUILD ?? 'dev');
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.5;

  const world = buildHouse();
  const {scene} = world;
  const camera = new THREE.PerspectiveCamera(68, 1, 0.05, 60);
  scene.add(camera);

  // patas presas à câmera
  const paws = world.paws;
  paws.scale.setScalar(0.9);
  camera.add(paws);
  // luzinha na câmera para as patas não ficarem invisíveis no escuro
  // luz da câmera: só para a mão não sumir no escuro. Com 1,1 de intensidade a
  // 0,4 m ela ESTOURAVA o braço em branco no close-up da pegada.
  const camLight = new THREE.PointLight(0xffd2a0, 0.5, 2.6, 2);
  camLight.position.set(0, -0.1, 0.2);
  camera.add(camLight);

  const state = {
    mode: 'walk', // walk | tour | bear
    t: 0,
    playing: true,
    keys: new Set(),
    yaw: 0,
    pitch: -0.02,
    pos: new THREE.Vector3(0, 1.72, 6.2),
    orbit: {yaw: 0.6, pitch: 0.12, dist: 3.6},
    audio: null,
    started: false,
  };

  // ── áudio: voz por beat + trilha ───────────────────────────────────────
  const voice = BEATS.map((b) => {
    const a = new Audio(`../media/audio/vo/${b.id}.mp3`);
    a.preload = 'auto';
    return a;
  });
  const bed = new Audio('../media/audio/bed-horror.mp3');
  bed.loop = true;
  bed.volume = 0.32;
  state.audio = {voice, bed};

  function seekAudio(t) {
    const b = BEATS.findIndex((x) => t >= x.start && t < x.end);
    voice.forEach((a, i) => {
      if (i === b) {
        const local = clamp(t - BEATS[b].start, 0, BEATS[b].dur);
        if (Math.abs(a.currentTime - local) > 0.35) a.currentTime = local;
        if (state.playing && state.started) a.play().catch(() => {});
      } else if (!a.paused) {
        a.pause();
      }
    });
    if (state.playing && state.started) bed.play().catch(() => {});
    else bed.pause();
  }

  // ── legendas ───────────────────────────────────────────────────────────
  const capEl = $('cap');
  const titleEl = $('title');
  const roomEl = $('room');
  const barEl = $('bar');
  const timeEl = $('time');
  let lastStamp = '';
  let lastRoom = '';

  // A legenda era reconstruída com innerHTML a cada quadro (layout thrash →
  // era ISSO que travava a reprodução). Agora: um DOM por beat, e por quadro
  // só trocamos classes de no máximo 2 spans.
  const capCache = {id: null, spans: [], on: -1, now: -1};

  function updateCaption(t) {
    let b = null;
    for (const x of TIMED) if (t >= x.start && t < x.end) { b = x; break; }
    if (!b) {
      capEl.classList.add('empty');
      titleEl.classList.remove('show');
      return null;
    }
    if (capCache.id !== b.id) {
      capEl.innerHTML = b.words.map((w) => `<span class="w">${w.word}</span>`).join(' ');
      capCache.id = b.id;
      capCache.spans = Array.from(capEl.querySelectorAll('.w'));
      capCache.on = -1;
      capCache.now = -1;
      titleEl.textContent = b.title ?? '';
      titleEl.classList.toggle('show', Boolean(b.title));
      capEl.classList.remove('empty');
    }
    let on = 0;
    let now = -1;
    for (let i = 0; i < b.words.length; i++) {
      if (t >= b.words[i].t0) {
        on = i + 1;
        if (t < b.words[i].t1 + 0.25) now = i;
      }
    }
    if (on !== capCache.on) {
      for (let i = 0; i < capCache.spans.length; i++) capCache.spans[i].classList.toggle('on', i < on);
      capCache.on = on;
    }
    if (now !== capCache.now) {
      if (capCache.now >= 0) capCache.spans[capCache.now]?.classList.remove('now');
      if (now >= 0) capCache.spans[now]?.classList.add('now');
      capCache.now = now;
    }
    return b;
  }

  function roomAt(x, z) {
    for (const l of world.labels) {
      const [x0, z0, x1, z1] = l.box;
      if (x >= x0 && x <= x1 && z >= z0 && z <= z1) return l.name;
    }
    return 'casa';
  }

  // ── input ──────────────────────────────────────────────────────────────
  canvas.addEventListener('click', () => {
    if (state.mode === 'walk') canvas.requestPointerLock?.();
  });
  document.addEventListener('pointerlockchange', () => {
    $('hint').classList.toggle('hidden', document.pointerLockElement === canvas);
  });
  document.addEventListener('mousemove', (e) => {
    if (document.pointerLockElement !== canvas) return;
    state.yaw -= e.movementX * 0.0022;
    state.pitch = clamp(state.pitch - e.movementY * 0.0022, -1.1, 1.1);
  });
  // arrastar (touch / sem pointer lock)
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => {
    drag = {x: e.clientX, y: e.clientY};
  });
  addEventListener('pointerup', () => (drag = null));
  addEventListener('pointermove', (e) => {
    if (!drag || document.pointerLockElement === canvas) return;
    const dx = e.clientX - drag.x;
    const dy = e.clientY - drag.y;
    drag = {x: e.clientX, y: e.clientY};
    if (state.mode === 'bear') {
      state.orbit.yaw -= dx * 0.006;
      state.orbit.pitch = clamp(state.orbit.pitch - dy * 0.005, -0.5, 1.1);
    } else if (state.mode === 'walk') {
      state.yaw -= dx * 0.004;
      state.pitch = clamp(state.pitch - dy * 0.004, -1.1, 1.1);
    }
  });
  addEventListener('keydown', (e) => {
    state.keys.add(e.key.toLowerCase());
    if (e.key === 'Escape') setMode('walk');
    if (e.key === ' ') {
      e.preventDefault();
      togglePlay();
    }
  });
  addEventListener('keyup', (e) => state.keys.delete(e.key.toLowerCase()), true);

  // ── colisão: eixos separados contra as caixas das paredes ──────────────
  const RADIUS = 0.28;
  function blocked(x, z) {
    for (const b of world.colliders) {
      if (x > b.min.x - RADIUS && x < b.max.x + RADIUS && z > b.min.z - RADIUS && z < b.max.z + RADIUS) {
        if (b.max.y < 0.2 || b.min.y > 2.0) continue; // piso/teto não bloqueiam
        return true;
      }
    }
    return false;
  }
  function moveWithCollision(dx, dz) {
    if (!blocked(state.pos.x + dx, state.pos.z)) state.pos.x += dx;
    if (!blocked(state.pos.x, state.pos.z + dz)) state.pos.z += dz;
  }

  // ── modos ──────────────────────────────────────────────────────────────
  function setMode(mode) {
    state.mode = mode;
    for (const id of ['walk', 'tour', 'bear']) $(`m-${id}`).classList.toggle('on', mode === id);
    paws.visible = mode !== 'bear';
    $('hint').textContent =
      mode === 'walk'
        ? 'clique para travar o mouse · WASD/setas para andar · Shift corre'
        : mode === 'tour'
          ? 'tour automático de 93 s — sala → corredor → cozinha → banheiro, narração e legenda inclusas'
          : 'arraste para girar em volta do urso';
    if (mode === 'tour') {
      state.t = 0;
      state.playing = true;
      seekAudio(0);
    } else {
      voice.forEach((a) => a.pause());
      bed.pause();
    }
    if (mode === 'walk') {
      document.exitPointerLock?.();
    }
    // o urso está de frente para o espelho (-z): a órbita começa na FRENTE dele
    if (mode === 'bear') {
      state.orbit.yaw = 0.55;
      state.orbit.pitch = 0.1;
      state.orbit.dist = 3.0;
    }
  }

  function togglePlay() {
    state.playing = !state.playing;
    $('play').textContent = state.playing ? '❚❚' : '▶';
    seekAudio(state.t);
  }

  $('m-walk').onclick = () => setMode('walk');
  $('m-tour').onclick = () => setMode('tour');
  $('m-bear').onclick = () => setMode('bear');
  $('play').onclick = () => {
    state.started = true;
    if (state.mode !== 'tour') setMode('tour');
    else togglePlay();
  };
  addEventListener('resize', resize);

  function resize() {
    const w = innerWidth;
    const h = innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // 9:16 no palco: a câmera respeita o enquadramento vertical do vídeo
    camera.fov = w / h > 0.75 ? 52 : 68;
    camera.updateProjectionMatrix();
  }
  resize();

  // ── MÃOS + POTE ────────────────────────────────────────────────────────
  // Defeito do v3: "o personagem não pega nada na mão". Aqui a mão DIREITA sai
  // do repouso, desce até o pote na ilha, agarra (o pote passa a ser filho da
  // mão — `attach` preserva a pose no MUNDO, então o vidro não anda nenhum
  // pixel no instante da pegada) e ergue 0,4 m trazendo o pote para perto da
  // lente. Tudo é função de t: o mesmo t dá o mesmo quadro.
  const potHome = world.pot.position.clone();
  const potScaleHome = world.pot.scale.x;
  const POT_LOCAL = toCam(POT_BEAT.grab, [potHome.x, potHome.y, potHome.z]);
  const HAND_SCALE = 0.8;
  const HANDS_BASE = [
    {x: -0.27, y: -0.32, z: -0.62},
    {x: 0.25, y: -0.29, z: -0.62},
  ];
  const HELD = {x: 0.1, y: -0.19, z: -0.66};
  const DOWN_OUT = {x: 0.16, y: -0.7, z: -0.55};
  let holdingPot = false;
  // a mão da pegada gira ~40° para a esquerda: os dedos vêm pelo lado do vidro
  // (de frente eles ficavam escondidos atrás do pote e a mão virava uma espátula)
  const ROT_POT = new THREE.Euler(0.2, -0.5, 0.02);
  const PALM = new THREE.Vector3(0, 0.012, -0.022).multiplyScalar(HAND_SCALE).applyEuler(ROT_POT);
  const GRAB_OFF = new THREE.Vector3(0, 0.028, -0.012); // vidro no meio da palma: os dedos fecham na frente dele
  const GRAB_POS = new THREE.Vector3(POT_LOCAL[0], POT_LOCAL[1], POT_LOCAL[2]).add(GRAB_OFF).sub(PALM);

  function poseHands(t) {
    paws.scale.setScalar(HAND_SCALE);
    const rh = paws.children[1]; // makePaws: [-1, 1] → 1 é a DIREITA
    const bob = Math.sin(t * 1.9) * 0.007;
    // durante a pegada a mão esquerda desce para fora do quadro: com a câmera
    // inclinada 25° ela entrava na lente como um borrão branco
    const potBeat = clamp((t - 56.2) / 0.8, 0, 1) * clamp((65.4 - t) / 0.8, 0, 1);
    for (let i = 0; i < 2; i++) {
      const b = HANDS_BASE[i];
      const drop = i === 0 ? potBeat * 0.3 : 0;
      paws.children[i].position.set(b.x, b.y - drop + bob + Math.sin(t * 6.4 + i * Math.PI) * 0.004, b.z);
    }
    if (t >= POT_BEAT.ready && t < POT_BEAT.drop + 0.05) {
      const B = HANDS_BASE[1];
      const grab = {x: GRAB_POS.x, y: GRAB_POS.y, z: GRAB_POS.z};
      const lerp3 = (a, b, k) => ({x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, z: a.z + (b.z - a.z) * k});
      // a mão gira na direção do pote durante a aproximação
      const yaw = ROT_POT.y * smooth((t - POT_BEAT.ready) / (POT_BEAT.grab - POT_BEAT.ready));
      rh.rotation.set(ROT_POT.x * (yaw / ROT_POT.y || 0), yaw, ROT_POT.z * (yaw / ROT_POT.y || 0));
      let p;
      if (t < POT_BEAT.grab) p = lerp3(B, grab, smooth((t - POT_BEAT.ready) / (POT_BEAT.grab - POT_BEAT.ready)));
      else if (t < POT_BEAT.rise) p = lerp3(grab, HELD, smooth((t - POT_BEAT.grab) / (POT_BEAT.rise - POT_BEAT.grab)));
      else if (t < POT_BEAT.hold) p = {x: HELD.x, y: HELD.y + Math.sin(t * 1.7) * 0.006, z: HELD.z};
      else p = lerp3(HELD, DOWN_OUT, smooth((t - POT_BEAT.hold) / (POT_BEAT.drop - POT_BEAT.hold)));
      rh.position.set(p.x, p.y, p.z);
    } else {
      rh.rotation.set(0.28, -0.16, -0.1); // repouso (igual ao makePaws)
    }
    // posse do pote (idempotente: dá para arrastar a linha do tempo para trás)
    if (t >= POT_BEAT.grab && !holdingPot) {
      rh.attach(world.pot);
      holdingPot = true;
    } else if (t < POT_BEAT.grab && holdingPot) {
      scene.attach(world.pot);
      world.pot.position.copy(potHome);
      world.pot.rotation.set(0, 0, 0);
      world.pot.scale.setScalar(potScaleHome);
      holdingPot = false;
    }
  }

  // ── loop ───────────────────────────────────────────────────────────────
  let last = performance.now();
  let acc = 0;

  /** Um passo de simulação/render. Separado do rAF para poder ser chamado
   *  determinísticamente (screenshots e, depois, render quadro a quadro). */
  function tick(dt) {

    if (state.mode === 'tour') {
      renderer.toneMappingExposure = 1.5;
      if (state.playing) {
        state.t = Math.min(TOTAL, state.t + dt);
        if (state.t >= TOTAL) state.playing = false;
      }
      const {pos, look} = cameraAt(state.t);
      camera.position.set(pos[0], pos[1], pos[2]);
      camera.lookAt(look[0], look[1], look[2]);
      // MÃOS de PESSOA (não pata de urso): ficam presas à câmera, um pouco
      // abaixo do quadro, e balançam em função de t (determinístico).
      paws.visible = true;
      poseHands(state.t);
      // FX de luz preso ao tempo: corredor pisca, pendente da garagem balança
      {
        const fx = lightFx(state.t);
        // a lâmpada acesa é uma esfera EMISSIVA: apagar só o SpotLight deixa o
        // bulbo brilhando e o flicker não convence. Dim o bulbo junto.
        const dimLamp = (group, base, k) => {
          const spot = group?.children?.[2];
          const bulb = group?.children?.[1];
          if (spot) spot.intensity = base * k;
          if (bulb?.material?.color) bulb.material.color.setScalar(k < 1 ? 0.18 : 1);
        };
        dimLamp(world.corridorLamp, 13, fx.corridor);
        dimLamp(world.kitchenLamp, 38, fx.kitchen);
        renderer.toneMappingExposure = 1.5 * fx.exposure;
        if (world.garageLamp) world.garageLamp.position.x = -13 + fx.garageSway;
      }
      updateCaption(state.t);
      const where = roomAt(camera.position.x, camera.position.z);
      if (where !== lastRoom) {
        roomEl.textContent = where;
        lastRoom = where;
      }
      barEl.style.width = `${((state.t / TOTAL) * 100).toFixed(1)}%`;
      const stamp = `${fmt(state.t)} / ${fmt(TOTAL)}`;
      if (stamp !== lastStamp) {
        timeEl.textContent = stamp;
        lastStamp = stamp;
      }
      // O URSO: posição e passada vêm de bearAt() (plan.js) — ele ENTRA ANDANDO
      // e sai andando, sempre ≥3 m da lente. `bearPose` move pernas, braços,
      // tronco e cabeça; sem isso ele desliza pela casa como um recorte.
      const b = bearAt(state.t);
      world.bear.visible = Boolean(b);
      if (b) {
        world.bear.position.set(b.pos[0], 0, b.pos[2]);
        world.bear.rotation.y = b.yaw;
        bearPose(world.bear, b.phase, clamp(b.speed * 0.36, 0.05, 0.55), {
          headYaw: Math.sin(state.t * 0.55) * 0.14,
          lookUp: -0.05,
          lean: clamp(b.speed * 0.02, 0, 0.06),
        });
      }
    } else if (state.mode === 'bear') {
      const o = state.orbit;
      const target = world.bear.position.clone().add(new THREE.Vector3(0, 1.15, 0));
      const dist = o.dist;
      camera.position.set(
        target.x + Math.sin(o.yaw) * Math.cos(o.pitch) * dist,
        target.y + Math.sin(o.pitch) * dist,
        target.z + Math.cos(o.yaw) * Math.cos(o.pitch) * dist,
      );
      camera.lookAt(target);
      // no modo de inspeção o urso encara a câmera (não adianta girar em volta
      // e ver só as costas): a orientação é derivada da posição da câmera
      world.bear.rotation.y = Math.atan2(
        camera.position.x - world.bear.position.x,
        camera.position.z - world.bear.position.z,
      );
      scene.fog = null;
      renderer.toneMappingExposure = 1.5; // moda de inspeção: ver o modelo
      capEl.classList.add('empty');
      titleEl.classList.remove('show');
      if (lastRoom !== 'urso 3d') { roomEl.textContent = 'urso · 3D'; lastRoom = 'urso 3d'; }
      barEl.style.width = '0%';
      timeEl.textContent = 'modelo';
    } else {
      renderer.toneMappingExposure = 1.5;
      // andar
      const speed = (state.keys.has('shift') ? 3.1 : 1.5) * dt;
      let fwd = 0;
      let side = 0;
      if (state.keys.has('w') || state.keys.has('arrowup')) fwd += 1;
      if (state.keys.has('s') || state.keys.has('arrowdown')) fwd -= 1;
      if (state.keys.has('a') || state.keys.has('arrowleft')) side -= 1;
      if (state.keys.has('d') || state.keys.has('arrowright')) side += 1;
      const sin = Math.sin(state.yaw);
      const cos = Math.cos(state.yaw);
      moveWithCollision(-sin * fwd * speed - cos * side * speed, -cos * fwd * speed + sin * side * speed);
      if (state.keys.has('q')) state.pitch = clamp(state.pitch + dt * 0.6, -1.1, 1.1);
      if (state.keys.has('e')) state.pitch = clamp(state.pitch - dt * 0.6, -1.1, 1.1);

      camera.position.copy(state.pos);
      const dir = new THREE.Vector3(
        -Math.sin(state.yaw) * Math.cos(state.pitch),
        Math.sin(state.pitch),
        -Math.cos(state.yaw) * Math.cos(state.pitch),
      );
      camera.lookAt(state.pos.clone().add(dir));
      paws.visible = true;
      // passada: patas balançam com o andar
      const walking = fwd !== 0 || side !== 0;
      acc += dt * (walking ? 9 : 2.2);
      paws.children.forEach((arm, i) => {
        arm.position.y = -0.34 + Math.sin(acc + i * Math.PI) * (walking ? 0.035 : 0.008);
      });

      const room = roomAt(state.pos.x, state.pos.z);
      if (room !== lastRoom) {
        roomEl.textContent = room;
        lastRoom = room;
      }
      capEl.classList.add('empty');
      titleEl.classList.remove('show');
      barEl.style.width = '0%';
      timeEl.textContent = `${state.pos.x.toFixed(1)} , ${state.pos.z.toFixed(1)}`;
      scene.fog = null;
    }

    // TV: ligada com imagem fraca até 4,2 s, chuvisco até 5,0 s, depois preta.
    // A narração diz "a televisão perde o sinal" — então ela precisa começar
    // LIGADA. A tela é MeshBasic com textura de chuvisco: não depende de luz.
    if (world.tvScreen && world.tvMat) {
      const tt = state.mode === 'tour' ? state.t : performance.now() / 1000;
      const on = state.mode !== 'bear' && tt < 5.0;
      const hiss = tt >= 4.2 && tt < 5.0;
      world.tvScreen.visible = state.mode !== 'bear';
      world.tvMat.color.setHex(on ? (hiss ? 0xdfe6ea : 0x76858f) : 0x04070a);
      if (on) {
        const k = hiss ? 3.4 : 0.5;
        world.tvMat.map.offset.y = (tt * k) % 1;
        world.tvMat.map.offset.x = Math.sin(tt * (hiss ? 11 : 1.6)) * 0.06;
      }
    }

    // ESPELHO: o reflexo é o corpo de quem assiste — ele é a imagem espelhada
    // da câmera em relação ao plano do espelho. Custa um set por quadro.
    const MZ = -6.9;
    const ref = world.bearReflection;
    ref.visible = state.mode !== 'bear' && camera.position.z < -4.2;
    world.mirrorLamp.visible = ref.visible;
    if (ref.visible) {
      ref.position.set(camera.position.x, 0, 2 * MZ - camera.position.z);
      ref.rotation.set(0, Math.PI, 0);
      const k = 1.95 / 2.02;
      ref.scale.set(k, k, -k);
    }
    // fora do tour, o urso só aparece no modo de inspeção (no tour quem decide
    // é o BEAR_CUES — este set não pode sobrescrever o cue)
    if (state.mode !== 'tour') world.bear.visible = state.mode === 'bear';
    renderer.render(scene, camera);
  }

  // FPS: se o aparelho não segura 45+, baixa a resolução uma vez (nada de
  // "travado por causa de 4K num celular").
  let fpsAcc = 0;
  let fpsN = 0;
  let fpsShown = 0;
  let degradeStep = 0;
  function frame(now) {
    const raw = (now - last) / 1000;
    const dt = Math.min(0.05, raw);
    last = now;
    tick(dt);
    fpsAcc += raw;
    fpsN += 1;
    fpsShown += raw;
    if (fpsShown >= 0.5) {
      fpsShown = 0;
      const info = renderer.info.render;
      const el = document.getElementById('fps');
      if (el) el.textContent = `${Math.round(1 / Math.max(raw, 0.001))} fps · ${info.calls} draws`;
    }
    if (fpsN >= 45) {
      const fps = fpsN / fpsAcc;
      if (degradeStep < 2 && fps < 45) {
        degradeStep += 1;
        pixelCap = degradeStep === 1 ? 1 : 0.78;
        renderer.setPixelRatio(Math.min(devicePixelRatio, pixelCap));
        resize();
        console.info(`[casa] fps ${fps.toFixed(0)} → resolução ${pixelCap}x (passo ${degradeStep})`);
      }
      fpsAcc = 0;
      fpsN = 0;
    }
    requestAnimationFrame(frame);
  }

  requestAnimationFrame(frame);
  // ganchos de inspeção (headless não dispara rAF de forma confiável)
  window.__tick = (dt = 1 / 30) => tick(dt);
  window.__stats = () => ({...renderer.info.render, merge: world.mergeStats, pixelCap});
  // auditoria do trajeto: posição do olho em função de t (sem renderizar)
  window.__cues = BEAR_CUES;
  window.__camAt = (t) => {
    const {pos, look} = cameraAt(t);
    return {pos: [...pos], look: [...look]};
  };
  // estado do urso em t (mesma função que o render usa) — o portão confere
  window.__bearAt = (t) => bearAt(t);
  window.__cuts = CUTS;
  /**
   * Auditoria da LEGENDA (gate 1): devolve cada pedaço com nº de palavras,
   * nº de linhas de verdade (medindo a fonte) e a largura. É o que
   * scripts/audit-captions.mjs valida — 3 a 6 palavras, no máximo 2 linhas.
   */
  window.__captionAudit = (w = 1080, h = 1920) => {
    const ctx = document.createElement('canvas').getContext('2d');
    const bottom = h * 0.8;
    return CHUNKS.map((c) => {
      const L = layoutChunk(ctx, c, w);
      const widest = Math.max(...L.lines.map((l) => l.w));
      const top = bottom - (L.lines.length - 1) * L.size * 1.32 - L.size;
      return {
        beat: c.beat,
        t0: +c.t0.toFixed(2),
        t1: +c.t1.toFixed(2),
        dur: +(c.t1 - c.t0).toFixed(2),
        words: c.words.length,
        text: c.words.map((x) => x.word).join(' '),
        lines: L.lines.length,
        size: L.size,
        widest: Math.round(widest),
        maxW: Math.round(w * 0.84),
        topPct: +((top / h) * 100).toFixed(1),
        bottomPct: +((bottom / h) * 100).toFixed(1),
      };
    });
  };
  window.__captionCoverage = () => CHUNKS.map((c) => [c.t0, c.t1]);

  // ──────────────────────────────────────── RENDER OFFLINE (vídeo de entrega)
  // O ffmpeg deste ambiente não tem fontconfig, então legenda queimada por
  // drawtext não existe aqui. A legenda é desenhada em 2D por cima do quadro
  // WebGL, na MESMA geometria/tempos da legenda da página — o vídeo e o
  // preview mostram exatamente a mesma palavra no mesmo instante.
  let ov = null; // canvas de composição (WebGL → 2D → legenda → jpeg)
  let vig = null; // vinheta em cache (caro desenhar por quadro)
  let typo = {W: 0, key: null, lines: null};

  function offlineSetup(w, h) {
    renderer.setPixelRatio(1);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = w / h > 0.75 ? 52 : 68;
    camera.updateProjectionMatrix();
    if (!ov) ov = document.createElement('canvas');
    ov.width = w;
    ov.height = h;
    // vinheta: um gradiente por tamanho, reaproveitado em todos os quadros
    vig = document.createElement('canvas');
    vig.width = w;
    vig.height = h;
    const g = vig.getContext('2d');
    const rg = g.createRadialGradient(w / 2, h * 0.46, Math.min(w, h) * 0.16, w / 2, h * 0.5, Math.max(w, h) * 0.72);
    rg.addColorStop(0, 'rgba(0,0,0,0)');
    rg.addColorStop(0.62, 'rgba(0,0,0,0.16)');
    rg.addColorStop(1, 'rgba(0,0,0,0.78)');
    g.fillStyle = rg;
    g.fillRect(0, 0, w, h);
    typo = {W: 0, key: null, lines: null};
    return {w, h};
  }

  /**
   * Layout do PEDAÇO (3–6 palavras): escolhe o maior corpo de fonte em que
   * tudo caiba em no máximo 2 linhas. Antes a frase inteira do bloco virava
   * 4 linhas de texto pequeno no meio da ação.
   */
  function layoutChunk(ctx, chunk, W) {
    const maxW = W * 0.84;
    let best = null;
    for (let size = Math.round(W * 0.056); size >= Math.round(W * 0.032); size -= 2) {
      const font = `700 ${size}px "DejaVu Sans", system-ui, sans-serif`;
      ctx.font = font;
      const space = ctx.measureText(' ').width;
      const lines = [];
      let cur = {items: [], w: 0};
      for (const wd of chunk.words) {
        const w = ctx.measureText(wd.word).width;
        if (cur.items.length && cur.w + space + w > maxW) {
          lines.push(cur);
          cur = {items: [{wd, w}], w};
        } else {
          cur.w += (cur.items.length ? space : 0) + w;
          cur.items.push({wd, w});
        }
      }
      if (cur.items.length) lines.push(cur);
      best = {lines, size, font, space};
      if (lines.length <= 2) break;
    }
    return best;
  }

  /** Quebra a frase do beat em linhas, medindo de verdade a fonte. */
  function layoutCaption(ctx, beat, W) {
    const key = `${beat.id}@${W}`;
    if (typo.key === key) return typo;
    const size = Math.round(W * 0.0375);
    const font = `600 ${size}px "DejaVu Sans", system-ui, sans-serif`;
    ctx.font = font;
    const maxW = W * 0.86;
    const space = ctx.measureText(' ').width;
    const lines = [];
    let cur = {items: [], w: 0};
    for (const wd of beat.words) {
      const w = ctx.measureText(wd.word).width;
      if (cur.items.length && cur.w + space + w > maxW) {
        lines.push(cur);
        cur = {items: [{wd, w}], w};
      } else {
        cur.w += (cur.items.length ? space : 0) + w;
        cur.items.push({wd, w});
      }
    }
    if (cur.items.length) lines.push(cur);
    typo = {W, key, lines, size, font, space};
    return typo;
  }

  function drawCaptions(ctx, t) {
    const W = ctx.canvas.width;
    const H = ctx.canvas.height;
    let beat = null;
    for (const x of TIMED) if (t >= x.start && t < x.end) { beat = x; break; }
    ctx.save();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';

    // Nada de título de capítulo: o gate 1 proíbe texto na faixa central
    // (35–65% da altura) durante cena com personagem, e um rótulo de 1,2 s no
    // topo competia com a legenda. A narração já nomeia o bloco.
    const chunk = CHUNKS.find((c) => t >= c.t0 && t < c.t1) ?? null;
    const L = chunk ? layoutChunk(ctx, chunk, W) : null;
    if (L) {
      ctx.letterSpacing = '0px';
      ctx.font = L.font;
      const lineH = L.size * 1.32;
      // acima da UI do TikTok (a rodinha de botões ocupa o pé do quadro)
      const bottom = H * 0.80;
      const startY = bottom - (L.lines.length - 1) * lineH;
      for (let li = 0; li < L.lines.length; li++) {
        const line = L.lines[li];
        let x = (W - line.w) / 2;
        const y = startY + li * lineH;
        for (const {wd, w} of line.items) {
          const on = t >= wd.t0;
          const now = t < wd.t1 + 0.25 && t >= wd.t0;
          ctx.globalAlpha = on ? (now ? 1 : 0.95) : 0.42;
          ctx.fillStyle = now ? '#ffb347' : '#f1f3f9';
          ctx.shadowColor = 'rgba(0,0,0,0.95)';
          ctx.shadowBlur = L.size * 0.55;
          ctx.fillText(wd.word, x + w / 2, y);
          x += w + L.space;
        }
      }
    }

    // FADE de saída nos últimos 0,8 s: o vídeo termina com o urso em quadro, e
    // o fade fecha sem "pop" (o primeiro quadro NÃO escurece: é ele que decide
    // se a pessoa assiste).
    const fade = 1 - clamp((TOTAL - t) / 0.8, 0, 1);
    if (fade > 0.001) {
      ctx.globalAlpha = fade;
      ctx.shadowBlur = 0;
      ctx.fillStyle = '#000';
      ctx.fillRect(0, 0, W, H);
    }

    // fio de progresso, discreto, no pé do quadro
    ctx.globalAlpha = 0.85;
    ctx.shadowBlur = 0;
    const barY = H * 0.972;
    ctx.fillStyle = 'rgba(255,255,255,0.14)';
    ctx.fillRect(0, barY, W, Math.max(2, H * 0.0016));
    ctx.fillStyle = '#ffb347';
    ctx.fillRect(0, barY, W * clamp(t / TOTAL, 0, 1), Math.max(2, H * 0.0016));
    ctx.restore();
  }

  /** Um quadro de vídeo, determinístico: mesmo t → mesmo pixel. */
  window.__captureFrame = (t, opts = {}) => {
    const w = opts.w ?? 1080;
    const h = opts.h ?? 1920;
    if (ov === null || ov.width !== w || ov.height !== h) offlineSetup(w, h);
    if (state.mode !== 'tour') setMode('tour');
    state.playing = false;
    state.t = clamp(t, 0, TOTAL);
    tick(0);
    const ctx = ov.getContext('2d', {alpha: false});
    ctx.drawImage(canvas, 0, 0, w, h);
    ctx.drawImage(vig, 0, 0);
    drawCaptions(ctx, state.t);
    return ov.toDataURL('image/jpeg', opts.q ?? 0.95);
  };
  window.__captureAt = (t) => {
    state.playing = false;
    state.t = t;
    tick(0);
  };

  // primeira interação solta o áudio
  addEventListener('pointerdown', () => {
    state.started = true;
    if (state.mode === 'tour') seekAudio(state.t);
  }, {once: true});

  setMode('walk');
  window.__house = {scene, camera, state, world};
  return {scene, camera, renderer, world, state};
}

const fmt = (s) => `00:${String(Math.floor(s)).padStart(2, '0')}`;
