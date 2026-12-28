import * as THREE from 'three';
const W=1080,H=1920;
const canvas=document.getElementById('c');
const renderer=new THREE.WebGLRenderer({canvas, antialias:false, alpha:false});
renderer.setPixelRatio(1); renderer.setSize(W,H,false);
renderer.shadowMap.enabled=true; renderer.shadowMap.type=THREE.PCFSoftShadowMap;
renderer.toneMapping=THREE.ACESFilmicToneMapping;
const scene=new THREE.Scene(); scene.fog=new THREE.FogExp2(0x0B1020,0.045);
const cam=new THREE.PerspectiveCamera(37.8, W/H, 0.05, 200);
cam.position.set(1.2,1.35,1.4); cam.lookAt(0,1.3,0);
// luzes
const key=new THREE.SpotLight(0xfff4e2,55,20,0.7,0.5,1.4); key.position.set(2.6,3.4,1.8); key.castShadow=true;
key.shadow.mapSize.set(1024,1024); key.shadow.bias=-0.0005; scene.add(key); scene.add(key.target);
const rim=new THREE.DirectionalLight(0xdcebff,2.6); rim.position.set(-2,2.4,-3); scene.add(rim);
scene.add(new THREE.HemisphereLight(0x1A1F36,0x0B1020,0.35));
const ground=new THREE.Mesh(new THREE.PlaneGeometry(30,30), new THREE.MeshStandardMaterial({color:0x2a3148,roughness:0.35,metalness:0.15}));
ground.rotation.x=-Math.PI/2; ground.receiveShadow=true; scene.add(ground);
for(let i=0;i<40;i++){const m=new THREE.Mesh(new THREE.CylinderGeometry(0.022,0.022,0.5,10), new THREE.MeshStandardMaterial({color:0xE8EDF7,roughness:0.35,metalness:0.15}));
 m.position.set((i%8)*0.4-1.4, 0.5+Math.floor(i/8)*0.3, -Math.floor(i/8)*0.4); m.castShadow=true; m.receiveShadow=true; scene.add(m);}
const portal=new THREE.Mesh(new THREE.TorusGeometry(1.1,0.05,12,80), new THREE.MeshStandardMaterial({color:0x00E5FF,emissive:0x00E5FF,emissiveIntensity:3}));
portal.position.set(-0.8,1.6,-4); scene.add(portal);
for(let i=0;i<12;i++){const b=new THREE.Mesh(new THREE.BoxGeometry(6,12,6), new THREE.MeshStandardMaterial({color:0x101528,roughness:0.5,metalness:0.2})); b.position.set(i%2?14:-14,6,-6-i*7); scene.add(b);}
// bloom simples
const rtOpt={type:THREE.HalfFloatType, depthBuffer:false};
const rtA=new THREE.WebGLRenderTarget(W/4,H/4,rtOpt), rtB=new THREE.WebGLRenderTarget(W/4,H/4,rtOpt);
const rtC=new THREE.WebGLRenderTarget(W/8,H/8,rtOpt), rtD=new THREE.WebGLRenderTarget(W/8,H/8,rtOpt);
const bright=new THREE.ShaderMaterial({uniforms:{tD:{value:null}},vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}',
 fragmentShader:'uniform sampler2D tD;varying vec2 vUv;void main(){vec3 c=texture2D(tD,vUv).rgb;float l=dot(c,vec3(.2126,.7152,.0722));gl_FragColor=vec4(c*smoothstep(0.9,2.2,l),1.);}'});
const blur=new THREE.ShaderMaterial({uniforms:{tD:{value:null},dir:{value:new THREE.Vector2(1,0)}},vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}',
 fragmentShader:'uniform sampler2D tD;uniform vec2 dir;varying vec2 vUv;void main(){vec3 s=texture2D(tD,vUv).rgb*0.227; s+=texture2D(tD,vUv+dir*1.38).rgb*0.316;s+=texture2D(tD,vUv-dir*1.38).rgb*0.316;s+=texture2D(tD,vUv+dir*3.23).rgb*0.07;s+=texture2D(tD,vUv-dir*3.23).rgb*0.07;gl_FragColor=vec4(s,1.);}'});
const quad=new THREE.Mesh(new THREE.PlaneGeometry(2,2)); const qs=new THREE.Scene(); qs.add(quad); const oc=new THREE.OrthographicCamera(-1,1,1,-1,0,1);
function pass(mat,target){quad.material=mat; renderer.setRenderTarget(target); renderer.render(qs,oc);}
const main=new THREE.WebGLRenderTarget(W,H,{type:THREE.HalfFloatType});
window.bench=async function(mode){
  const t0=performance.now();
  renderer.setRenderTarget(main); renderer.render(scene,cam);
  renderer.getContext().finish(); const t1=performance.now();
  if(mode==='bloom'){
    bright.uniforms.tD.value=main.texture; pass(bright,rtA);
    for(const [a,b] of [[rtA,rtB],[rtB,rtA]]){blur.uniforms.tD.value=a.texture; blur.uniforms.dir.value=new THREE.Vector2(1.6/(W/4),0); pass(blur,b);}
    for(const [a,b] of [[rtA,rtB],[rtB,rtA]]){blur.uniforms.tD.value=a.texture; blur.uniforms.dir.value=new THREE.Vector2(0,1.6/(W/4)); pass(blur,b);}
  }
  renderer.getContext().finish(); const t2=performance.now();
  renderer.setRenderTarget(null); renderer.setSize(W,H,false); quad.material=new THREE.MeshBasicMaterial({map:main.texture}); pass(quad.material,null);
  renderer.getContext().finish(); return {sceneMs:Math.round(t1-t0), bloomMs:Math.round(t2-t1), total:Math.round(performance.now()-t0)};
};
window.ready=true;
