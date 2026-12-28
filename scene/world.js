// world.js — cenário noturno: calçada úmida, fachadas com janelas acesas, postes, fios,
// portal ciano, ar-condicionado caindo, partículas em camadas.
import * as THREE from 'three';
import {
  sidewalkTextures, facadeTextures, grilleTexture, portalSwirl, skyEquirect, dustSprite,
  canvasTexture, radialSprite, rng, lerp, clamp, DEG, noise1, smoothstep,
} from './util.js';

export const PALETTE = {
  bg: 0x0b1020,
  key: 0xffb703,
  rim: 0x00e5ff,
  shadow: 0x1a1f36,
  accent: 0xff3b5c,
};

export const LAYOUT = {
  portal: new THREE.Vector3(-2.0, 1.62, -4.3),
  stick1: new THREE.Vector3(0.45, 0, -2.5),
  stick2: new THREE.Vector3(1.6, 0, -3.45),
  acStart: new THREE.Vector3(0.55, 6.6, -4.72),
  acLand: new THREE.Vector3(0.72, 0.25, -2.75),
  facadeZ: -5.0,
};

/** Luzes e atmosfera */
export function buildLighting(scene) {
  scene.fog = new THREE.FogExp2(0x0b1020, 0.052);

  const hemi = new THREE.HemisphereLight(0x1a1f36, 0x0b1020, 0.22);
  scene.add(hemi);

  // key 5600 K, lateral direita, sombra definida
  const key = new THREE.SpotLight(0xfff2dd, 38, 26, DEG(34), 0.72, 1.25);
  key.position.set(3.75, 2.55, 1.05);
  key.target.position.set(0.15, 0.72, -2.85);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.bias = -0.0009;
  key.shadow.normalBias = 0.02;
  key.shadow.camera.near = 1.0;
  key.shadow.camera.far = 22;
  // gobo: sombras de veneziana/estrutura quebrando o círculo do spot
  key.map = goboTexture();
  scene.add(key, key.target);

  // rim 6500 K vindo de trás
  const rim = new THREE.DirectionalLight(0xd8e9ff, 2.0);
  rim.position.set(-3.0, 3.4, -7.5);
  rim.target.position.set(0.4, 0.9, -2.6);
  scene.add(rim, rim.target);

  // luz do portal (ciana), pulsante
  const portalLight = new THREE.PointLight(0x00e5ff, 6.0, 9, 2);
  portalLight.position.copy(LAYOUT.portal);
  scene.add(portalLight);

  // spill quente das janelas
  const spill = new THREE.PointLight(0xffb703, 5, 10, 2);
  spill.position.set(0.2, 2.6, -4.3);
  scene.add(spill);

  // luz da janela de onde o AC cai (contraluz quente no aparelho)
  const windowLight = new THREE.PointLight(0xffb703, 11, 9, 2);
  windowLight.position.set(0.55, 6.5, -4.45);
  scene.add(windowLight);

  // preenchimento frio frontal (evita silhueta chapada)
  const fill = new THREE.DirectionalLight(0x5a6ea8, 0.35);
  fill.position.set(2.0, 1.4, 3.0);
  scene.add(fill);

  return { key, rim, portalLight, spill, fill, hemi, windowLight };
}

/** Piso: calçada com placas, juntas e poças */
function buildGround(scene) {
  const { color, rough } = sidewalkTextures(1024, 7);
  const colorTex = canvasTexture(color, { repeat: [8, 8] });
  const roughTex = canvasTexture(rough, { srgb: false, repeat: [8, 8] });

  const mat = new THREE.MeshStandardMaterial({
    map: colorTex,
    roughnessMap: roughTex,
    roughness: 1.0,
    metalness: 0.04,
    envMapIntensity: 0.22,
    color: 0x767e94,
  });
  const g = new THREE.Mesh(new THREE.PlaneGeometry(64, 64), mat);
  g.rotation.x = -Math.PI / 2;
  g.receiveShadow = true;
  scene.add(g);

  // guia + asfalto ao fundo (camada de profundidade)
  const curbMat = new THREE.MeshStandardMaterial({ color: 0x2b3149, roughness: 0.6, metalness: 0.2 });
  const curb = new THREE.Mesh(new THREE.BoxGeometry(64, 0.14, 0.32), curbMat);
  curb.position.set(0, 0.05, 3.2);
  curb.receiveShadow = true;
  curb.castShadow = true;
  scene.add(curb);

  const asphalt = new THREE.Mesh(
    new THREE.PlaneGeometry(64, 30),
    new THREE.MeshStandardMaterial({ color: 0x0c1120, roughness: 0.3, metalness: 0.4, envMapIntensity: 0.5 })
  );
  asphalt.rotation.x = -Math.PI / 2;
  asphalt.position.set(0, -0.06, 18.5);
  scene.add(asphalt);

  return { ground: g, curb, asphalt };
}

/** Poças de luz "reflexo úmido" — manchas aditivas alongadas no piso */
function buildWetPools(scene) {
  const group = new THREE.Group();
  const make = (w, h, colorHex, opacity) => {
    const tex = canvasTexture(radialStreak(192, 512), { srgb: true });
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({
        map: tex, color: colorHex, transparent: true, opacity,
        blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
      })
    );
    m.rotation.x = -Math.PI / 2;
    group.add(m);
    return m;
  };
  // poça ciana sob o portal
  const portalPool = make(2.5, 5.6, 0x00e5ff, 0.15);
  portalPool.position.set(LAYOUT.portal.x, 0.012, LAYOUT.portal.z + 2.2);
  // poças quentes sob os postes
  const lampPoolA = make(1.9, 4.4, 0xff9d1a, 0.08);
  lampPoolA.position.set(4.6, 0.011, -0.4);
  const lampPoolB = make(1.7, 3.6, 0xff9d1a, 0.06);
  lampPoolB.position.set(-4.8, 0.011, -2.4);
  // vazamento das janelas sobre a calçada
  const winPool = make(6.5, 3.0, 0xffa53a, 0.05);
  winPool.position.set(0.4, 0.01, -3.6);

  scene.add(group);
  return { group, portalPool, lampPoolA, lampPoolB, winPool };
}

function radialStreak(w = 192, h = 512) {
  // poça de luz "úmida": elipse alongada, com listras verticais de ondulação
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const x = c.getContext('2d');
  x.clearRect(0, 0, w, h);
  const g = x.createRadialGradient(w / 2, h * 0.32, 0, w / 2, h * 0.32, w * 0.52);
  g.addColorStop(0, 'rgba(255,255,255,0.22)');
  g.addColorStop(0.35, 'rgba(255,255,255,0.09)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.save();
  x.translate(w / 2, h / 2);
  x.scale(1, h / w / 1.9);
  x.translate(-w / 2, -h / 2);
  x.fillStyle = g;
  x.fillRect(-w, -h, w * 3, h * 3);
  x.restore();

  // ondulações horizontais (a poça "espelha" em faixas)
  x.globalCompositeOperation = 'destination-in';
  const band = x.createLinearGradient(0, 0, 0, h);
  for (let i = 0; i <= 24; i++) {
    const t = i / 24;
    band.addColorStop(t, `rgba(255,255,255,${0.45 + 0.55 * Math.abs(Math.sin(t * 9.3))})`);
  }
  x.fillStyle = band;
  x.fillRect(0, 0, w, h);
  return c;
}

/** Fachadas: parede principal + quarteirão de fundo + lateral direita */
function buildFacades(scene) {
  const group = new THREE.Group();

  function wall(w, h, seed, opts) {
    const { color, emis } = facadeTextures(1024, 1024, seed, opts);
    const mat = new THREE.MeshStandardMaterial({
      map: canvasTexture(color, { repeat: [opts.repX ?? 1, opts.repY ?? 1] }),
      emissiveMap: canvasTexture(emis, { repeat: [opts.repX ?? 1, opts.repY ?? 1] }),
      emissive: 0xffffff,
      emissiveIntensity: opts.emisIntensity ?? 0.85,
      color: 0xffffff,
      roughness: 0.62,
      metalness: 0.12,
    });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    m.receiveShadow = true;
    return m;
  }

  // parede principal (z = -5)
  const main = wall(34, 17, 3, { repX: 6, repY: 3, cols: 8, rows: 7, litChance: 0.42 });
  main.position.set(0, 8.5, LAYOUT.facadeZ);
  group.add(main);

  // quarteirão do fundo, deslocado
  const back = wall(26, 15, 17, { repX: 3, repY: 2, cols: 6, rows: 6, litChance: 0.32, base: '#0d1120' });
  back.position.set(-9, 7.5, -19);
  back.rotation.y = DEG(9);
  group.add(back);

  const back2 = wall(22, 18, 29, { repX: 3, repY: 2, cols: 6, rows: 7, litChance: 0.36, base: '#0e1322' });
  back2.position.set(11, 9, -16);
  back2.rotation.y = DEG(-14);
  group.add(back2);

  // lateral direita: fecha o quadro e dá profundidade em camadas
  const side = wall(18, 16, 41, { repX: 3, repY: 2, cols: 6, rows: 6, litChance: 0.28, base: '#0c1020' });
  side.position.set(9.2, 8, -13.5);
  side.rotation.y = -Math.PI / 2;
  group.add(side);

  // --- detalhes 3D: a janela de onde o AC cai, tubulação, caixas e sacadas ---
  const frameMat = new THREE.MeshStandardMaterial({ color: 0x232a40, roughness: 0.55, metalness: 0.3 });
  const pipeMat = new THREE.MeshStandardMaterial({ color: 0x2b3149, roughness: 0.4, metalness: 0.6 });

  // nicho da janela do 2º andar (o AC sai daqui)
  const niche = new THREE.Group();
  const nx = LAYOUT.acStart.x, ny = LAYOUT.acStart.y + 0.15, nz = LAYOUT.facadeZ + 0.06;
  const innerGlow = new THREE.Mesh(
    new THREE.PlaneGeometry(1.05, 1.15),
    new THREE.MeshStandardMaterial({ color: 0x1a1206, emissive: 0xffa53a, emissiveIntensity: 0.55, roughness: 0.9 })
  );
  innerGlow.position.set(nx, ny, nz);
  niche.add(innerGlow);
  for (const [w, h, ox, oy] of [[1.35, 0.12, 0, 0.64], [1.35, 0.16, 0, -0.6], [0.14, 1.35, -0.62, 0], [0.14, 1.35, 0.62, 0]]) {
    const f = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.22), frameMat);
    f.position.set(nx + ox, ny + oy, nz + 0.04);
    f.castShadow = true;
    niche.add(f);
  }
  // mão-francesa / suporte que arrebentou
  const bracket = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.34, 0.5), pipeMat);
  bracket.position.set(nx - 0.5, ny - 0.75, nz + 0.2);
  bracket.rotation.x = 0.25;
  niche.add(bracket);
  // tubulação descendo pela fachada
  for (const px of [-1.35, 2.1, -3.4]) {
    const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 11.5, 8), pipeMat);
    pipe.position.set(px, 5.75, LAYOUT.facadeZ + 0.12);
    pipe.castShadow = true;
    niche.add(pipe);
    for (const by of [1.6, 5.4, 8.6]) {
      const clamp = new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.018, 6, 10), pipeMat);
      clamp.position.set(px, by, LAYOUT.facadeZ + 0.12);
      niche.add(clamp);
    }
  }
  // duas sacadas reais (profundidade em camadas)
  for (const [bx, by] of [[1.9, 4.15], [-2.6, 7.2]]) {
    const slab = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.16, 0.9), frameMat);
    slab.position.set(bx, by, LAYOUT.facadeZ + 0.45);
    slab.castShadow = true;
    slab.receiveShadow = true;
    niche.add(slab);
    const rail = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.06, 0.06), pipeMat);
    rail.position.set(bx, by + 0.62, LAYOUT.facadeZ + 0.88);
    niche.add(rail);
    for (let i = -2; i <= 2; i++) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.6, 0.035), pipeMat);
      post.position.set(bx + i * 0.58, by + 0.32, LAYOUT.facadeZ + 0.88);
      niche.add(post);
    }
  }
  group.add(niche);

  // beirais / marquises para quebrar a linha reta
  const ledgeMat = new THREE.MeshStandardMaterial({ color: 0x161c30, roughness: 0.5, metalness: 0.25 });
  for (const [y, z, w] of [[3.3, -4.85, 34], [6.6, -4.85, 34], [10.1, -4.85, 34]]) {
    const ledge = new THREE.Mesh(new THREE.BoxGeometry(w, 0.16, 0.42), ledgeMat);
    ledge.position.set(0, y, z);
    ledge.castShadow = true;
    ledge.receiveShadow = true;
    group.add(ledge);
  }
  // coluna/entrada com porta iluminada
  const doorMat = new THREE.MeshStandardMaterial({
    color: 0x1b2338, roughness: 0.35, metalness: 0.3,
    emissive: 0xffb703, emissiveIntensity: 0.32,
  });
  const door = new THREE.Mesh(new THREE.BoxGeometry(1.5, 2.6, 0.12), doorMat);
  door.position.set(3.6, 1.3, -4.9);
  group.add(door);

  scene.add(group);
  return { group, main };
}

/** Gobo do key: faixas suaves (veneziana/estrutura) para quebrar o círculo do spot */
function goboTexture(size = 256) {
  const c = document.createElement('canvas');
  c.width = size; c.height = size;
  const x = c.getContext('2d');
  x.fillStyle = '#ffffff';
  x.fillRect(0, 0, size, size);
  for (let i = 0; i < 7; i++) {
    const y = (i + 0.5) * (size / 7);
    const g = x.createLinearGradient(0, y - size / 14, 0, y + size / 14);
    g.addColorStop(0, 'rgba(0,0,0,0)');
    g.addColorStop(0.5, 'rgba(0,0,0,0.28)');
    g.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = g;
    x.fillRect(0, y - size / 14, size, size / 7);
  }
  // vinheta nas bordas do cone
  const rg = x.createRadialGradient(size / 2, size / 2, size * 0.2, size / 2, size / 2, size * 0.52);
  rg.addColorStop(0, 'rgba(0,0,0,0)');
  rg.addColorStop(1, 'rgba(0,0,0,0.85)');
  x.fillStyle = rg;
  x.fillRect(0, 0, size, size);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** Postes com luz quente + fios */
function buildStreetProps(scene) {
  const group = new THREE.Group();
  const metal = new THREE.MeshStandardMaterial({ color: 0x2a3149, roughness: 0.35, metalness: 0.85, envMapIntensity: 1.3 });
  const bulbMat = new THREE.MeshStandardMaterial({
    color: 0xffd591, emissive: 0xffb703, emissiveIntensity: 4.2, roughness: 0.2, metalness: 0.0,
  });
  const glowTex = radialSprite(128, 'rgba(255,200,90,1)', 'rgba(255,140,0,0)', 2.2);
  const glowMat = new THREE.SpriteMaterial({ map: glowTex, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, opacity: 0.65 });

  const lamps = [];
  const spots = [
    { x: 4.6, z: -0.4, h: 4.6 },
    { x: -4.8, z: -2.4, h: 4.3 },
    { x: 6.4, z: -8.5, h: 4.8 },
    { x: -6.5, z: -9.5, h: 4.5 },
  ];
  for (const s of spots) {
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.075, s.h, 12), metal);
    post.position.set(s.x, s.h / 2, s.z);
    post.castShadow = true;
    post.receiveShadow = true;
    group.add(post);

    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.16, 0.28, 12), metal);
    base.position.set(s.x, 0.14, s.z);
    group.add(base);

    const arm = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.07, 0.07), metal);
    arm.position.set(s.x - 0.25, s.h - 0.06, s.z);
    group.add(arm);

    const head = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.2, 0.13, 14), metal);
    head.position.set(s.x - 0.48, s.h - 0.14, s.z);
    group.add(head);

    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 10), bulbMat);
    bulb.position.set(s.x - 0.48, s.h - 0.22, s.z);
    group.add(bulb);

    const glow = new THREE.Sprite(glowMat.clone());
    glow.position.copy(bulb.position);
    glow.scale.setScalar(1.9);
    group.add(glow);
    lamps.push({ bulb, glow, ...s });
  }

  // fios entre postes (catenária)
  const wireMat = new THREE.MeshStandardMaterial({ color: 0x0d1120, roughness: 0.7, metalness: 0.3 });
  function wire(a, b, drop, off) {
    const pts = [];
    for (let i = 0; i <= 16; i++) {
      const t = i / 16;
      const x = lerp(a.x, b.x, t) + off * 0.1;
      const z = lerp(a.z, b.z, t);
      const y = lerp(a.h, b.h, t) - Math.sin(t * Math.PI) * drop - 0.12 + off * 0.22;
      pts.push(new THREE.Vector3(x, y, z));
    }
    const curve = new THREE.CatmullRomCurve3(pts);
    const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 24, 0.012, 5, false), wireMat);
    group.add(tube);
  }
  wire(spots[0], spots[1], 0.42, 0);
  wire(spots[0], spots[2], 0.5, 1);
  wire(spots[1], spots[3], 0.45, 2);
  wire(spots[2], spots[3], 0.6, 0);

  scene.add(group);
  return { group, lamps };
}

/** Portal: anel luminoso, disco com redemoinho, halo, partículas orbitando */
export function buildPortal(scene) {
  const group = new THREE.Group();
  group.position.copy(LAYOUT.portal);

  const R = 1.1;
  const ringMat = new THREE.MeshStandardMaterial({
    color: 0x00e5ff, emissive: 0x00e5ff, emissiveIntensity: 3.2,
    roughness: 0.25, metalness: 0.4, envMapIntensity: 1.4,
  });
  const ring = new THREE.Mesh(new THREE.TorusGeometry(R, 0.048, 14, 110), ringMat);
  group.add(ring);

  // aro externo fino (duplo anel, leitura "tecnológica")
  const ring2 = new THREE.Mesh(
    new THREE.TorusGeometry(R * 1.075, 0.012, 8, 90),
    new THREE.MeshStandardMaterial({ color: 0x7cf3ff, emissive: 0x00e5ff, emissiveIntensity: 1.8, roughness: 0.3, metalness: 0.2 })
  );
  group.add(ring2);

  // disco interno (shader de redemoinho)
  const swirlTex = canvasTexture(portalSwirl(512, 21), { srgb: true });
  const discMat = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 }, uSwirl: { value: swirlTex }, uOpen: { value: 1 },
      uCore: { value: new THREE.Color(0x9df6ff) }, uEdge: { value: new THREE.Color(0x0099cc) },
    },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
    fragmentShader: `
      uniform float uTime, uOpen; uniform sampler2D uSwirl; uniform vec3 uCore, uEdge;
      varying vec2 vUv;
      void main(){
        vec2 p = vUv - 0.5;
        float r = length(p) * 2.0;
        float ang = atan(p.y, p.x);
        float spin = uTime * 0.55;
        vec2 uv1 = vec2(fract(vUv.x + spin * 0.06), vUv.y);
        float s1 = texture2D(uSwirl, uv1).r;
        float s2 = texture2D(uSwirl, vec2(fract(vUv.x - spin * 0.1), vUv.y)).r;
        float swirl = s1 * 0.7 + s2 * 0.5;
        float core = smoothstep(0.98, 0.02, r);
        float rim = smoothstep(0.60, 0.97, r) * smoothstep(1.06, 0.9, r);
        float pulse = 0.78 + 0.22 * sin(uTime * 3.1);
        float veins = pow(clamp(swirl * 1.9 - 0.15, 0.0, 1.0), 1.5);
        vec3 col = mix(uEdge, uCore, core) * (0.05 + veins * 2.6) * core;
        col += uCore * rim * 1.9;
        col += uEdge * core * 0.10;
        float a = (core * 0.38 + rim * 0.95) * uOpen * pulse;
        gl_FragColor = vec4(col * (0.65 + uOpen * 1.0), a);
      }`,
  });
  const disc = new THREE.Mesh(new THREE.CircleGeometry(R * 0.99, 72), discMat);
  group.add(disc);

  // halo
  const haloMat = new THREE.SpriteMaterial({
    map: radialSprite(256, 'rgba(120,240,255,1)', 'rgba(0,140,200,0)', 2.0),
    blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, opacity: 0.38,
  });
  const halo = new THREE.Sprite(haloMat);
  halo.scale.setScalar(3.5);
  group.add(halo);

  // partículas orbitando o anel
  const N = 260;
  const pos = new Float32Array(N * 3);
  const seeds = new Float32Array(N * 3);
  const R0 = rng(77);
  for (let i = 0; i < N; i++) {
    seeds[i * 3] = R0() * Math.PI * 2;
    seeds[i * 3 + 1] = 1.0 + R0() * 0.45;
    seeds[i * 3 + 2] = R0() * Math.PI * 2;
  }
  const pg = new THREE.BufferGeometry();
  pg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const pm = new THREE.PointsMaterial({
    color: 0x66ecff, size: 0.045, map: radialSprite(64, 'rgba(180,250,255,1)', 'rgba(0,180,220,0)', 2.4),
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true, opacity: 0.9,
  });
  const orbit = new THREE.Points(pg, pm);
  group.add(orbit);

  scene.add(group);
  return { group, ring, ring2, disc, discMat, halo, haloMat, orbit, pg, seeds, N, R, ringMat };
}

/** Ar-condicionado: caixa metálica com grade, caindo da janela */
export function buildAC(scene) {
  const group = new THREE.Group();

  const shell = new THREE.MeshStandardMaterial({
    color: 0x8f97a6, roughness: 0.42, metalness: 0.38, envMapIntensity: 0.45,
  });
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.74, 0.46, 0.3), shell);
  body.castShadow = true;
  body.receiveShadow = true;
  group.add(body);

  // frente com grade
  const grilleTex = canvasTexture(grilleTexture(512, 320, 11), { srgb: true });
  const front = new THREE.Mesh(
    new THREE.PlaneGeometry(0.7, 0.42),
    new THREE.MeshStandardMaterial({ map: grilleTex, roughness: 0.48, metalness: 0.32, envMapIntensity: 0.5 })
  );
  front.position.z = 0.152;
  group.add(front);

  // saia / moldura
  const edgeMat = new THREE.MeshStandardMaterial({ color: 0x646c7b, roughness: 0.44, metalness: 0.45, envMapIntensity: 0.5 });
  for (const [w, h, d, x, y, z] of [
    [0.76, 0.05, 0.32, 0, 0.235, 0],
    [0.76, 0.05, 0.32, 0, -0.235, 0],
    [0.05, 0.47, 0.32, 0.375, 0, 0],
    [0.05, 0.47, 0.32, -0.375, 0, 0],
  ]) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), edgeMat);
    m.position.set(x, y, z);
    m.castShadow = true;
    group.add(m);
  }

  // suportes (ferragens) — o que arrebentou
  const bracket = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.1, 0.5), edgeMat);
  bracket.position.set(-0.28, 0.27, -0.05);
  group.add(bracket);

  // cabo pendurado
  const cableMat = new THREE.MeshStandardMaterial({ color: 0x11162a, roughness: 0.7, metalness: 0.2 });
  const cable = new THREE.Mesh(new THREE.TorusGeometry(0.16, 0.012, 6, 20, Math.PI * 1.3), cableMat);
  cable.position.set(0.2, 0.26, -0.1);
  cable.rotation.x = 0.4;
  group.add(cable);

  group.position.copy(LAYOUT.acStart);
  scene.add(group);
  return { group, body };
}

/** Faíscas + poeira do impacto (analítico, determinístico) */
export function buildImpactFX(scene) {
  const N = 90;
  const R0 = rng(1234);
  const positions = new Float32Array(N * 3);
  const vel = [];
  for (let i = 0; i < N; i++) {
    const a = R0() * Math.PI * 2;
    const sp = 1.6 + R0() * 5.2;
    vel.push({
      x: Math.cos(a) * sp * (0.5 + R0() * 0.8),
      y: 1.2 + R0() * 4.6,
      z: Math.sin(a) * sp * 0.7 + 0.8,
      grav: 9.2 + R0() * 4,
    });
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const mat = new THREE.PointsMaterial({
    color: 0xffb703, size: 0.05, map: radialSprite(64, 'rgba(255,240,190,1)', 'rgba(255,150,0,0)', 2.0),
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true, opacity: 0,
  });
  const sparks = new THREE.Points(geo, mat);
  scene.add(sparks);

  // poeira: sprites que expandem
  const dustTex = dustSprite(128, 31);
  const puffs = [];
  const P = 16;
  for (let i = 0; i < P; i++) {
    const m = new THREE.Sprite(new THREE.SpriteMaterial({
      map: dustTex, color: 0x9fb0d0, transparent: true, opacity: 0, depthWrite: false, blending: THREE.NormalBlending,
    }));
    const a = R0() * Math.PI * 2;
    const r = 0.1 + R0() * 0.35;
    m.userData = { ox: Math.cos(a) * r, oz: Math.sin(a) * r * 0.7, delay: R0() * 0.12, sp: 0.5 + R0() * 1.2, size: 0.5 + R0() * 0.9 };
    m.position.set(LAYOUT.acLand.x, 0.15, LAYOUT.acLand.z);
    scene.add(m);
    puffs.push(m);
  }

  // clarão do impacto
  const flash = new THREE.PointLight(0xffb703, 0, 9, 2);
  flash.position.set(LAYOUT.acLand.x, 0.45, LAYOUT.acLand.z);
  scene.add(flash);

  const origin = new THREE.Vector3(LAYOUT.acLand.x, 0.2, LAYOUT.acLand.z);

  return {
    sparks, mat, geo, puffs, flash, origin, N, vel,
    /** tSince: segundos desde o impacto; active 0..1 */
    update(tSince, active) {
      const a = active ? 1 : 0;
      mat.opacity = a * clamp(1 - tSince / 1.25) * 0.95;
      const pos = geo.attributes.position.array;
      for (let i = 0; i < N; i++) {
        const v = vel[i];
        const t = Math.min(tSince, 1.6);
        pos[i * 3] = origin.x + v.x * t;
        pos[i * 3 + 1] = Math.max(0.02, origin.y + v.y * t - 0.5 * v.grav * t * t);
        pos[i * 3 + 2] = origin.z + v.z * t;
      }
      geo.attributes.position.needsUpdate = true;
      for (let i = 0; i < puffs.length; i++) {
        const p = puffs[i];
        const tt = Math.max(0, tSince - p.userData.delay);
        const k = clamp(tt / 1.1);
        p.material.opacity = a * Math.sin(Math.min(1, k) * Math.PI) * 0.5;
        p.scale.setScalar(p.userData.size * (0.6 + k * 2.6));
        p.position.set(
          origin.x + p.userData.ox * (0.4 + k * 1.4),
          0.12 + k * 0.45,
          origin.z + p.userData.oz * (0.4 + k * 1.4)
        );
      }
      flash.intensity = a * Math.max(0, 26 * Math.exp(-tSince * 7));
    },
  };
}

/** Partículas finas no ar: 3 camadas de profundidade (frente / meio / fundo) */
export function buildAirParticles(scene) {
  const layers = [];
  const tex = radialSprite(64, 'rgba(220,235,255,1)', 'rgba(120,160,220,0)', 2.2);
  const cfg = [
    { n: 80, size: 0.030, near: 1.5, spread: 3.4, op: 0.45, speed: 0.10 },
    { n: 170, size: 0.042, near: 3.2, spread: 7.0, op: 0.34, speed: 0.07 },
    { n: 240, size: 0.07, near: 7.0, spread: 14.0, op: 0.2, speed: 0.04 },
  ];
  cfg.forEach((c, li) => {
    const R0 = rng(300 + li * 47);
    const pos = new Float32Array(c.n * 3);
    const base = [];
    for (let i = 0; i < c.n; i++) {
      const x = (R0() - 0.5) * c.spread * 1.6;
      const y = R0() * 5.2 + 0.15;
      const z = -c.near - R0() * c.spread + 2.2;
      pos[i * 3] = x; pos[i * 3 + 1] = y; pos[i * 3 + 2] = z;
      base.push({ x, y, z, ph: R0() * Math.PI * 2, sp: 0.5 + R0() });
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const m = new THREE.PointsMaterial({
      map: tex, color: 0xb9c9e8, size: c.size, transparent: true, opacity: c.op,
      depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true,
    });
    const pts = new THREE.Points(g, m);
    scene.add(pts);
    layers.push({ pts, g, base, cfg: c });
  });

  return {
    layers,
    update(t) {
      for (const L of layers) {
        const arr = L.g.attributes.position.array;
        for (let i = 0; i < L.base.length; i++) {
          const b = L.base[i];
          arr[i * 3] = b.x + Math.sin(t * L.cfg.speed * 1.7 + b.ph) * 0.35;
          arr[i * 3 + 1] = b.y + Math.sin(t * L.cfg.speed + b.ph * 1.7) * 0.22 + t * L.cfg.speed * 0.35;
          arr[i * 3 + 2] = b.z + Math.cos(t * L.cfg.speed * 1.3 + b.ph) * 0.25;
        }
        L.g.attributes.position.needsUpdate = true;
      }
    },
  };
}

/** Sombra de contato: mancha escura suave no piso (barata, garante "pé no chão") */
export function createContactShadow(scene, size = 0.7, opacity = 0.5) {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const x = c.getContext('2d');
  const g = x.createRadialGradient(64, 64, 2, 64, 64, 62);
  g.addColorStop(0, 'rgba(0,0,0,0.95)');
  g.addColorStop(0.45, 'rgba(0,0,0,0.55)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(size, size),
    new THREE.MeshBasicMaterial({
      map: tex, transparent: true, opacity, depthWrite: false, color: 0x000000,
      blending: THREE.NormalBlending,
    })
  );
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.y = 0.008;
  mesh.renderOrder = 2;
  scene.add(mesh);
  return mesh;
}

/* ------------------------------------------------------------------ */
/* Montagem geral                                                      */
/* ------------------------------------------------------------------ */
export function buildWorld(scene, renderer) {
  // envMap procedural (reflexo úmido / metal)
  // env barato: cubemap 128 px (o PMREM custa ~1,2 s/frame no SwiftShader)
  const sky = canvasTexture(skyEquirect(1024, 512, 5), { srgb: true });
  sky.mapping = THREE.EquirectangularReflectionMapping;
  const cubeRT = new THREE.WebGLCubeRenderTarget(128, {
    generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, type: THREE.HalfFloatType,
  });
  cubeRT.fromEquirectangularTexture(renderer, sky);
  const env = cubeRT.texture;
  scene.environment = env;

  const lighting = buildLighting(scene);
  const ground = buildGround(scene);
  const pools = buildWetPools(scene);
  const facades = buildFacades(scene);
  const props = buildStreetProps(scene);
  const portal = buildPortal(scene);
  const ac = buildAC(scene);
  const impact = buildImpactFX(scene);
  const air = buildAirParticles(scene);

  return { lighting, ground, pools, facades, props, portal, ac, impact, air, env, cubeRT };
}
