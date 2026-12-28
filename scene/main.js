// main.js — orquestra a cena, o rig e o pipeline de pós; expõe renderAt(t) para o Node.
import * as THREE from 'three';
import { buildWorld, createContactShadow, LAYOUT } from './world.js';
import { createStickman } from './character.js';
import { cameraFor, poseStick1, poseStick2, acState, portalState, CAPTIONS, CUT_T, IMPACT_T } from './shots.js';
import { createPost, makeCaption } from './post.js';
import { clamp, smoothstep, lerp, noise1 } from './util.js';

export const W = 1080;
export const H = 1920;
const SS = Number(window.__SS ?? 1.0); // supersampling interno (saída continua 1080×1920)

export async function init() {
  const glCanvas = document.getElementById('gl');
  const out = document.getElementById('out');
  glCanvas.width = W;
  glCanvas.height = H;
  out.width = W;
  out.height = H;

  const renderer = new THREE.WebGLRenderer({
    canvas: glCanvas,
    antialias: false,
    alpha: false,
    powerPreference: 'high-performance',
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.autoClear = true;
  renderer.setClearColor(0x0b1020, 1);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(54.4, W / H, 0.05, 140);

  const world = buildWorld(scene, renderer);

  const stick1 = createStickman({ name: 'stickman1' });
  const stick2 = createStickman({ name: 'stickman2' });
  scene.add(stick1.root, stick2.root);

  // sombras de contato (piso)
  const shStick1 = createContactShadow(scene, 0.7, 0.34);
  const shStick2 = createContactShadow(scene, 0.7, 0.3);
  const shAC = createContactShadow(scene, 1.15, 0.42);

  // pós-processamento em resolução interna maior
  const post = createPost(renderer, Math.round(W * SS), Math.round(H * SS));

  // legendas pré-renderizadas
  const captionCanvases = CAPTIONS.map((c) => ({ ...c, cv: makeCaption(c.text, W, H) }));
  const ctx = out.getContext('2d');
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';

  const camState = { pos: new THREE.Vector3(), tgt: new THREE.Vector3(), fov: 54.4 };

  function renderAt(t) {
    // ---- câmera
    cameraFor(t, null, camState);
    if (window.__overview) {
      camState.pos.set(4.6, 2.1, 2.6);
      camState.tgt.set(-0.2, 1.0, -3.0);
      camState.fov = 54.4;
    }
    camera.position.copy(camState.pos);
    camera.fov = camState.fov;
    camera.updateProjectionMatrix();
    camera.lookAt(camState.tgt);
    camera.updateMatrixWorld();

    // ---- personagens
    stick1.apply(poseStick1(t));
    stick2.apply(poseStick2(t));

    // ---- portal
    const ps = portalState(t);
    const P = world.portal;
    P.group.visible = ps.alive > 0;
    P.ring.scale.setScalar(Math.max(0.001, ps.scale));
    P.ring2.scale.setScalar(Math.max(0.001, ps.scale * (1.02 + 0.02 * Math.sin(t * 5))));
    P.ring2.rotation.z = t * 1.4 * ps.spin;
    P.ring.rotation.z = t * 0.25;
    P.ringMat.emissiveIntensity = 3.2 * ps.intensity + ps.flash * 10;
    P.disc.scale.setScalar(Math.max(0.001, ps.scale));
    P.discMat.uniforms.uTime.value = t * ps.spin;
    P.discMat.uniforms.uOpen.value = ps.alive * (1 - ps.contraction * 0.96);
    P.halo.scale.setScalar(3.5 * (0.35 + 0.65 * ps.scale));
    P.haloMat.opacity = 0.38 * ps.intensity;
    P.orbit.visible = ps.alive > 0;
    if (P.orbit.visible) {
      const arr = P.pg.attributes.position.array;
      for (let i = 0; i < P.N; i++) {
        const a = P.seeds[i * 3] + t * 0.9 * ps.spin;
        const rad = P.R * P.seeds[i * 3 + 1] * (0.35 + 0.65 * ps.scale) * (1 + 0.08 * Math.sin(t * 2 + i));
        arr[i * 3] = Math.cos(a) * rad;
        arr[i * 3 + 1] = Math.sin(a) * rad;
        arr[i * 3 + 2] = Math.sin(P.seeds[i * 3 + 2] + t * 0.7) * 0.18;
      }
      P.pg.attributes.position.needsUpdate = true;
    }

    // ---- luz do portal
    const dark = t >= CUT_T;
    world.lighting.portalLight.intensity = dark ? 0 : ps.lightI;
    world.lighting.portalLight.position.copy(LAYOUT.portal);

    // ---- reflexo úmido do portal (poça aditiva)
    world.pools.portalPool.material.opacity = 0.15 * clamp(ps.intensity) * (dark ? 0 : 1);
    // brilho pulsante dos postes
    const flick = 0.9 + 0.1 * noise1(t * 6.0, 4);
    world.props.lamps.forEach((l, i) => {
      l.glow.material.opacity = 0.65 * flick;
      l.bulb.material.emissiveIntensity = 4.2 * flick;
    });

    // ---- ar-condicionado
    const ac = acState(t);
    world.ac.group.position.set(ac.x, ac.y, ac.z);
    world.ac.group.rotation.set(ac.rotX, ac.rotY, ac.rotZ);

    // ---- impacto
    const since = t - IMPACT_T;
    world.impact.update(Math.max(0, since), since >= 0);
    if (since < 0) {
      world.impact.mat.opacity = 0;
      world.impact.flash.intensity = 0;
      world.impact.puffs.forEach((p) => (p.material.opacity = 0));
    }

    // ---- sombras de contato
    shStick1.position.set(stick1.root.position.x, 0.008, stick1.root.position.z);
    shStick2.position.set(stick2.root.position.x, 0.008, stick2.root.position.z);
    shAC.position.set(ac.x, 0.008, ac.z);
    const acH = Math.max(0, ac.y - 0.25);
    shAC.material.opacity = 0.42 * clamp(1 - acH / 3.0) * (0.35 + 0.65 * clamp(1 - acH / 1.2));
    shAC.scale.setScalar(1 + acH * 0.25);

    // ---- partículas no ar
    world.air.update(t);

    // olhos ganham brilho no escuro (senão o rosto desaparece no plano 4b)
    const eyeBoost = t >= CUT_T ? 0.55 : 0.08;
    stick1.parts.eyes.l.white.material.emissiveIntensity = eyeBoost;
    stick1.parts.eyes.r.white.material.emissiveIntensity = eyeBoost;

    // ---- iluminação do plano final (escuro)
    const wl = world.lighting;
    if (dark) {
      wl.key.intensity = 7;
      wl.spill.intensity = 1.0;
      wl.hemi.intensity = 0.22;
      wl.windowLight.intensity = 2;
      wl.rim.intensity = 2.6;
    } else {
      wl.key.intensity = 34;
      wl.spill.intensity = 5;
      wl.hemi.intensity = 0.3;
      wl.windowLight.intensity = 11;
      wl.rim.intensity = 2.2;
    }

    // ---- render
    post.render(scene, camera, t);

    // ---- composição: frame + legenda
    ctx.clearRect(0, 0, W, H);
    ctx.drawImage(glCanvas, 0, 0, W, H);
    let activeCaption = null;
    for (const c of captionCanvases) {
      if (t >= c.t0 && t <= c.t1) {
        const fadeIn = clamp((t - c.t0) / 0.12);
        const fadeOut = clamp((c.t1 - t) / 0.12);
        ctx.globalAlpha = Math.min(fadeIn, fadeOut);
        ctx.drawImage(c.cv, 0, 0);
        ctx.globalAlpha = 1;
        activeCaption = c.text;
      }
    }
    return activeCaption;
  }

  await document.fonts.ready;
  // pré-aquece shaders (evita custo no primeiro frame)
  renderAt(0.0);
  renderAt(1.0);

  const gl = renderer.getContext();
  const px = new Uint8Array(4);
  window.__renderFrame = (t) => {
    const a = performance.now();
    renderAt(t);
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); // força sync real do pipeline
    gl.finish();
    const b = performance.now();
    const url = out.toDataURL('image/png');
    const c = performance.now();
    window.__lastTiming = { render: Math.round(b - a), encode: Math.round(c - b) };
    return url;
  };
  window.__timing = () => window.__lastTiming;
  window.__dbg = { renderer, scene, camera, world, stick1, stick2, post, renderAt };
  window.__ready = true;
  return { renderAt, scene, camera, world, stick1, stick2 };
}
