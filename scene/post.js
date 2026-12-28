// post.js — bloom em 3 níveis, grade final (ACES + vignette + grão) e composição da legenda.
// Passes próprios em vez de UnrealBloomPass: SwiftShader paga cada pixel, e aqui controlamos
// exatamente quanto custa (níveis 1/4 e 1/8, 2 passes de blur cada).
import * as THREE from 'three';

const VERT = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

export function createPost(renderer, W, H) {
  const rtMain = new THREE.WebGLRenderTarget(W, H, {
    type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter,
    depthBuffer: true, samples: 0,
  });
  const mk = (w, h) => new THREE.WebGLRenderTarget(w, h, {
    type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false,
  });
  const q4 = [mk(W / 4, H / 4), mk(W / 4, H / 4)];
  const q8 = [mk(W / 8, H / 8), mk(W / 8, H / 8)];

  const scene = new THREE.Scene();
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), null);
  scene.add(quad);

  const brightMat = new THREE.ShaderMaterial({
    uniforms: { tD: { value: null }, uThresh: { value: 1.45 }, uKnee: { value: 0.55 } },
    vertexShader: VERT,
    fragmentShader: `
      uniform sampler2D tD; uniform float uThresh, uKnee; varying vec2 vUv;
      void main(){
        vec3 c = texture2D(tD, vUv).rgb;
        float l = max(c.r, max(c.g, c.b));
        float soft = clamp(l - uThresh + uKnee, 0.0, 2.0 * uKnee);
        soft = soft * soft / (4.0 * uKnee + 0.0001);
        float w = max(soft, l - uThresh) / max(l, 0.0001);
        gl_FragColor = vec4(c * w, 1.0);
      }`,
    depthTest: false, depthWrite: false,
  });

  const blurMat = new THREE.ShaderMaterial({
    uniforms: { tD: { value: null }, uDir: { value: new THREE.Vector2(1, 0) } },
    vertexShader: VERT,
    fragmentShader: `
      uniform sampler2D tD; uniform vec2 uDir; varying vec2 vUv;
      void main(){
        vec3 s = texture2D(tD, vUv).rgb * 0.2270270270;
        s += texture2D(tD, vUv + uDir * 1.3846153846).rgb * 0.3162162162;
        s += texture2D(tD, vUv - uDir * 1.3846153846).rgb * 0.3162162162;
        s += texture2D(tD, vUv + uDir * 3.2307692308).rgb * 0.0702702703;
        s += texture2D(tD, vUv - uDir * 3.2307692308).rgb * 0.0702702703;
        gl_FragColor = vec4(s, 1.0);
      }`,
    depthTest: false, depthWrite: false,
  });

  const finalMat = new THREE.ShaderMaterial({
    uniforms: {
      tD: { value: rtMain.texture },
      tB1: { value: q4[0].texture },
      tB2: { value: q8[0].texture },
      uBloom: { value: 0.52 },
      uBloom2: { value: 0.26 },
      uExposure: { value: 0.98 },
      uTime: { value: 0 },
      uVignette: { value: 0.42 },
      uGrain: { value: 0.011 },
      uSat: { value: 1.06 },
      uFade: { value: 1.0 },
    },
    vertexShader: VERT,
    fragmentShader: `
      uniform sampler2D tD, tB1, tB2;
      uniform float uBloom, uBloom2, uExposure, uTime, uVignette, uGrain, uSat, uFade;
      varying vec2 vUv;

      vec3 aces(vec3 x){
        const float a = 2.51, b = 0.03, c = 2.43, d = 0.59, e = 0.14;
        return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
      }
      float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

      void main(){
        vec2 uv = vUv;
        // aberração cromática bem discreta nas bordas
        vec2 d = uv - 0.5;
        float ab = dot(d, d) * 0.0016;
        vec3 col;
        col.r = texture2D(tD, uv + d * ab).r;
        col.g = texture2D(tD, uv).g;
        col.b = texture2D(tD, uv - d * ab).b;

        vec3 b1 = texture2D(tB1, uv).rgb;
        vec3 b2 = texture2D(tB2, uv).rgb;
        col += b1 * uBloom + b2 * uBloom2;

        col *= uExposure;
        col = aces(col);

        // saturação leve
        float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));
        col = mix(vec3(lum), col, uSat);

        // vinheta
        float v = smoothstep(0.92, 0.28, length((uv - 0.5) * vec2(1.0, 1.25)));
        col *= mix(1.0, v, uVignette);

        // grão de filme (determinístico por frame)
        float g = hash(uv * 1024.0 + uTime * 71.3) - 0.5;
        col += g * uGrain * (0.35 + lum);

        // linear → sRGB
        col = pow(max(col, 0.0), vec3(1.0 / 2.2));
        // leve crush nos pretos para o "escuro" ficar sólido
        col = max(col - 0.006, 0.0) * 1.008;
        gl_FragColor = vec4(col * uFade, 1.0);
      }`,
    depthTest: false, depthWrite: false,
  });

  function pass(mat, target) {
    quad.material = mat;
    renderer.setRenderTarget(target);
    renderer.clear();
    renderer.render(scene, cam);
  }

  return {
    rtMain, finalMat,
    render(sceneRef, camera, t) {
      renderer.setRenderTarget(rtMain);
      renderer.clear();
      renderer.render(sceneRef, camera);

      // bloom nível 1/4
      brightMat.uniforms.tD.value = rtMain.texture;
      pass(brightMat, q4[0]);
      blurMat.uniforms.tD.value = q4[0].texture;
      blurMat.uniforms.uDir.value.set(1.35 / (W / 4), 0);
      pass(blurMat, q4[1]);
      blurMat.uniforms.tD.value = q4[1].texture;
      blurMat.uniforms.uDir.value.set(0, 1.35 / (H / 4));
      pass(blurMat, q4[0]);

      // bloom nível 1/8 (halo largo)
      brightMat.uniforms.uThresh.value = 1.0;
      brightMat.uniforms.tD.value = q4[0].texture;
      pass(brightMat, q8[0]);
      brightMat.uniforms.uThresh.value = 1.45;
      blurMat.uniforms.tD.value = q8[0].texture;
      blurMat.uniforms.uDir.value.set(1.9 / (W / 8), 0);
      pass(blurMat, q8[1]);
      blurMat.uniforms.tD.value = q8[1].texture;
      blurMat.uniforms.uDir.value.set(0, 1.9 / (H / 8));
      pass(blurMat, q8[0]);

      finalMat.uniforms.tD.value = rtMain.texture;
      finalMat.uniforms.tB1.value = q4[0].texture;
      finalMat.uniforms.tB2.value = q8[0].texture;
      finalMat.uniforms.uTime.value = t;
      pass(finalMat, null);
    },
  };
}

/** Legenda: canvas 2D, sans-serif 44 px, caixa #0B1020 a 60 %, 120 px da borda inferior */
export function makeCaption(text, W, H) {
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const x = c.getContext('2d');
  const fontSize = 44;
  const pad = 26;
  x.font = `600 ${fontSize}px "Open Sans", "DejaVu Sans", sans-serif`;
  x.textAlign = 'center';
  x.textBaseline = 'middle';

  // quebra em no máximo 2 linhas
  const maxW = W * 0.86;
  const words = text.split(' ');
  const lines = [];
  let cur = '';
  for (const w of words) {
    const test = cur ? cur + ' ' + w : w;
    if (x.measureText(test).width > maxW && cur) {
      lines.push(cur);
      cur = w;
    } else cur = test;
  }
  if (cur) lines.push(cur);

  const lineH = fontSize * 1.28;
  const boxH = lines.length * lineH + pad * 2;
  const boxW = Math.min(maxW, Math.max(...lines.map((l) => x.measureText(l).width)) + pad * 2.6);
  const cx = W / 2;
  const bottom = H - 120;
  const bx = cx - boxW / 2;
  const by = bottom - boxH;

  const r = 14;
  x.beginPath();
  x.moveTo(bx + r, by);
  x.arcTo(bx + boxW, by, bx + boxW, by + boxH, r);
  x.arcTo(bx + boxW, by + boxH, bx, by + boxH, r);
  x.arcTo(bx, by + boxH, bx, by, r);
  x.arcTo(bx, by, bx + boxW, by, r);
  x.closePath();
  x.fillStyle = 'rgba(11,16,32,0.60)';
  x.fill();
  x.strokeStyle = 'rgba(255,255,255,0.07)';
  x.lineWidth = 1.5;
  x.stroke();

  x.fillStyle = '#FFFFFF';
  x.shadowColor = 'rgba(0,0,0,0.55)';
  x.shadowBlur = 8;
  lines.forEach((l, i) => {
    x.fillText(l, cx, by + pad + lineH * (i + 0.5));
  });
  return c;
}
