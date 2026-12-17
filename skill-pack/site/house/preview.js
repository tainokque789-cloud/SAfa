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
  {
    id: 'aviso', start: 0, end: 10, room: 'corredor', title: 'NÃO SE MOVA', dur: 8.688,
    text: 'Se você ver o urso na sua cozinha no escuro, não corra. Fique imóvel e encoste o mel no chão.',
  },
  {
    id: 'regra', start: 10, end: 19.667, room: 'sala', title: 'ESCUTE', dur: 8.448,
    text: 'Ele não corre atrás de quem foge. Ele segue o som da respiração. E odeia quando você tenta esconder o doce.',
  },
  {
    id: 'passos', start: 19.667, end: 29.667, room: 'garagem', title: 'SEM PASSOS', dur: 8.904,
    text: 'A primeira coisa que você vai notar é que não há passos. O chão de cerâmica não faz barulho, mesmo quando ele está a dois metros de você.',
  },
  {
    id: 'pote-vazio', start: 29.667, end: 40.667, room: 'cozinha', title: 'POTE VAZIO', dur: 9.984,
    text: 'Se o pote estiver vazio, o sorriso dele não muda. Só a cabeça vira devagar na sua direção, como se estivesse escutando o seu pulso.',
  },
  {
    id: 'nao-olhe', start: 40.667, end: 50.333, room: 'banheiro', title: 'NÃO OLHE', dur: 7.848,
    text: 'Não olhe nos olhos dele quando ele abaixar. Se você desviar o olhar antes da hora, ele sabe que você está com medo.',
  },
  {
    id: 'fareja', start: 50.333, end: 59.667, room: 'banheiro', title: 'ELE FAREJA', dur: 7.824,
    text: 'Ele vai farejar a tampa devagar. Se a sua mão tremer e o vidro bater, o clima muda na mesma hora.',
  },
  {
    id: 'fim', start: 59.667, end: 70, room: 'quarto', title: 'NÃO PISQUE', dur: 8.976,
    text: 'Deixe ele levar o pote e não pisque até ouvir a porta bater. Se você ver o urso na sua cozinha, não corra.',
  },
];

const TOTAL = 70;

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

const TIMED = BEATS.map((b) => ({...b, words: wordTimings(b)}));

// ─────────────────────────────────────────────────────────── roteiro de câmera
// pos = olho (y é sempre a altura do olho), look = alvo do olhar.
const PATH = [
  // corredor (sul) — o urso está na porta de entrada, olhando para dentro
  {t: 0.0, pos: [0, 1.72, 6.35], look: [0, 1.55, 2.2]},
  {t: 4.5, pos: [0, 1.72, 5.05], look: [0, 1.55, 1.2]},
  {t: 7.5, pos: [-0.05, 1.72, 4.35], look: [-3.4, 1.5, 3.95]},
  // entra na SALA pelo vão em (-1.1, 3.9)
  {t: 10.0, pos: [-0.45, 1.72, 3.9], look: [-2.6, 1.5, 3.85]},
  {t: 10.6, pos: [-1.6, 1.72, 3.88], look: [-4.5, 1.5, 3.8]},
  {t: 13.0, pos: [-3.6, 1.72, 3.75], look: [-7.2, 1.45, 3.6]},
  {t: 15.5, pos: [-5.4, 1.7, 3.7], look: [-8.6, 1.5, 3.5]},
  {t: 18.0, pos: [-6.6, 1.68, 3.5], look: [-8.7, 1.35, 2.6]},
  {t: 19.667, pos: [-6.2, 1.7, 3.6], look: [-8.2, 1.45, 4.3]},
  // volta para o corredor
  {t: 21.5, pos: [-3.2, 1.72, 3.85], look: [-1.4, 1.6, 3.9]},
  {t: 23.0, pos: [-1.3, 1.72, 3.88], look: [0, 1.6, 2.4]},
  {t: 24.5, pos: [-0.3, 1.72, 2.8], look: [0, 1.6, 0.2]},
  {t: 26.5, pos: [-0.2, 1.72, -1.6], look: [-3.5, 1.55, -3.4]},
  {t: 28.0, pos: [-0.5, 1.72, -3.6], look: [-2.5, 1.55, -4.15]},
  // COZINHA
  {t: 29.667, pos: [-1.7, 1.72, -3.95], look: [-6.5, 1.5, -4.2]},
  {t: 32.0, pos: [-4.6, 1.72, -4.0], look: [-9.5, 1.45, -4.2]},
  // GARAGEM (vão em x = -9, z = -4.2)
  {t: 34.0, pos: [-8.6, 1.72, -4.1], look: [-12.5, 1.35, -4.2]},
  {t: 35.5, pos: [-10.6, 1.72, -2.6], look: [-13.6, 1.15, -4.3]},
  {t: 37.0, pos: [-10.4, 1.7, -2.0], look: [-14.2, 1.1, -4.8]},
  {t: 38.5, pos: [-12.4, 1.7, -2.2], look: [-16.0, 1.15, -6.0]},
  // volta para o POTE
  {t: 40.0, pos: [-9.3, 1.72, -4.15], look: [-6.0, 1.2, -3.4]},
  {t: 40.667, pos: [-8.4, 1.72, -3.9], look: [-5.6, 1.1, -3.3]},
  {t: 43.5, pos: [-7.2, 1.68, -3.5], look: [-5.5, 1.02, -3.25]},
  {t: 46.5, pos: [-6.35, 1.6, -2.45], look: [-5.45, 1.0, -3.2]},
  {t: 49.0, pos: [-5.75, 1.56, -2.3], look: [-5.45, 0.99, -3.2]},
  // BANHEIRO (vão em x = 1.1, z = -4.2)
  {t: 50.333, pos: [-4.8, 1.66, -3.3], look: [-1.5, 1.6, -4.1]},
  {t: 52.0, pos: [-1.6, 1.72, -4.15], look: [-0.6, 1.6, -4.2]},
  {t: 53.5, pos: [0.6, 1.72, -4.2], look: [4.5, 1.55, -5.6]},
  {t: 55.5, pos: [2.6, 1.72, -4.6], look: [5.6, 1.55, -6.5]},
  {t: 57.5, pos: [3.9, 1.7, -5.2], look: [4.6, 1.55, -6.9]},
  // ESPELHO
  {t: 59.667, pos: [4.3, 1.68, -5.75], look: [4.6, 1.5, -6.92]},
  {t: 62.5, pos: [4.4, 1.66, -5.92], look: [4.6, 1.48, -6.94]},
  {t: 64.5, pos: [4.4, 1.62, -5.95], look: [4.6, 1.45, -6.95]},
  // QUARTO (arco em x = 7, z = 0.5)
  {t: 66.0, pos: [4.6, 1.68, -5.2], look: [6.6, 1.6, -1.6]},
  {t: 67.5, pos: [6.95, 1.7, -1.2], look: [7.0, 1.5, 1.2]},
  {t: 70.0, pos: [7.0, 1.7, 1.2], look: [7.0, 1.1, 3.2]},
];

const V3 = (a) => new THREE.Vector3(a[0], a[1], a[2]);

/** Câmera do tour: função pura de t (segundos). */
export function cameraAt(t) {
  const tt = clamp(t, 0, TOTAL);
  let i = 0;
  while (i < PATH.length - 2 && PATH[i + 1].t < tt) i++;
  const a = PATH[i];
  const b = PATH[i + 1];
  const k = smooth((tt - a.t) / Math.max(0.0001, b.t - a.t));
  const pos = V3(a.pos).lerp(V3(b.pos), k);
  const look = V3(a.look).lerp(V3(b.look), k);
  // respiração/andada: micro-oscilação determinística
  pos.y += Math.sin(tt * 2.1) * 0.0035;
  pos.x += Math.sin(tt * 1.3) * 0.002;
  return {pos, look};
}

// ──────────────────────────────────────────────────────────────────── o app
export function start() {
  const canvas = $('c');
  const renderer = new THREE.WebGLRenderer({canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;

  const world = buildHouse();
  const {scene} = world;
  const camera = new THREE.PerspectiveCamera(68, 1, 0.05, 60);
  scene.add(camera);

  // patas presas à câmera
  const paws = world.paws;
  paws.scale.setScalar(0.9);
  camera.add(paws);
  // luzinha na câmera para as patas não ficarem invisíveis no escuro
  const camLight = new THREE.PointLight(0xffd2a0, 1.1, 3.2, 2);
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

  function captionHTML(t) {
    const b = TIMED.find((x) => t >= x.start && t < x.end);
    if (!b) return {html: '', title: ''};
    const html = b.words
      .map((w) => {
        const on = t >= w.t0;
        const now = on && t < w.t1 + 0.25;
        return `<span class="w${on ? ' on' : ''}${now ? ' now' : ''}">${w.word}</span>`;
      })
      .join(' ');
    return {html, title: b.title, id: b.id, room: b.room};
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
          ? 'tour automático de 70 s — narração e legenda inclusas'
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
    if (mode === 'bear') {
      state.orbit.yaw = 0.75;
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

  // ── loop ───────────────────────────────────────────────────────────────
  let last = performance.now();
  let acc = 0;

  /** Um passo de simulação/render. Separado do rAF para poder ser chamado
   *  determinísticamente (screenshots e, depois, render quadro a quadro). */
  function tick(dt) {

    if (state.mode === 'tour') {
      if (state.playing) {
        state.t = Math.min(TOTAL, state.t + dt);
        if (state.t >= TOTAL) state.playing = false;
      }
      const {pos, look} = cameraAt(state.t);
      camera.position.copy(pos);
      camera.lookAt(look);
      paws.visible = false;
      const cap = captionHTML(state.t);
      capEl.innerHTML = cap.html;
      capEl.classList.toggle('empty', !cap.html);
      titleEl.textContent = cap.title ?? '';
      titleEl.classList.toggle('show', Boolean(cap.title));
      roomEl.textContent = cap.room ?? '';
      barEl.style.width = `${(state.t / TOTAL) * 100}%`;
      timeEl.textContent = `${fmt(state.t)} / 01:10`;
      world.bear.visible = false; // em 1ª pessoa o corpo é o de quem assiste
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
      scene.fog = null;
      capEl.classList.add('empty');
      titleEl.classList.remove('show');
      roomEl.textContent = 'urso · 3D';
      barEl.style.width = '0%';
      timeEl.textContent = 'modelo';
    } else {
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
      roomEl.textContent = room;
      capEl.classList.add('empty');
      titleEl.classList.remove('show');
      barEl.style.width = '0%';
      timeEl.textContent = `${state.pos.x.toFixed(1)} , ${state.pos.z.toFixed(1)}`;
      scene.fog = null;
    }

    // ESPELHO: o reflexo é o corpo de quem assiste — ele é a imagem espelhada
    // da câmera em relação ao plano do espelho. Custa um set por quadro.
    const MZ = -6.9;
    const ref = world.bearReflection;
    ref.visible = state.mode !== 'bear' && camera.position.z < -4.2;
    if (ref.visible) {
      ref.position.set(camera.position.x, 0, 2 * MZ - camera.position.z);
      ref.rotation.set(0, Math.PI, 0);
      const k = 1.95 / 2.02;
      ref.scale.set(k, k, -k);
    }
    world.bear.visible = state.mode === 'bear';
    renderer.render(scene, camera);
  }

  function frame(now) {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    tick(dt);
    requestAnimationFrame(frame);
  }

  requestAnimationFrame(frame);
  // ganchos de inspeção (headless não dispara rAF de forma confiável)
  window.__tick = (dt = 1 / 30) => tick(dt);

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
