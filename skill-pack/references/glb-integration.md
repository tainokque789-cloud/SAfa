# Integração com o `.glb` do Sculta

O `sculta eval --scene --out cena.glb` exporta **glTF 2.0 (Y-up, metros)** com
um nó por parte nomeada. Este documento cobre as duas formas de usar isso — e
diz claramente por que o caminho padrão da skill é o primeiro.

---

## Caminho A (padrão da skill): still calibrado

```
.sculta  --sculta eval --strict --scene-->  cena.glb   (entrega / engine / Blender)
         --render front --size 2048-->      PNG cru    (out/sculta/)
         --key-still (calibração)-->        PNG alfa   (public/stills/)
```

No Remotion a cena entra como **imagem calibrada**, não como geometria:

```tsx
const img = stageImageRect(calibration, STAGE.ppm);
<img src={staticFile(stage.still)} style={{position:'absolute', left:img.left, top:img.top, width:img.width, height:img.height}} />
```

**Por que este é o padrão**

| Critério | Still calibrado | WebGL em tempo real |
|---|---|---|
| Determinismo frame a frame | total (bitmap fixo) | depende de GPU/driver/rasterizador |
| Custo de render | ~1 imagem por cena | geometria + luz por frame |
| Precisa de GPU no CI | não | sim (ou swiftshader lento) |
| Oclusão 2D/3D | patch de pixels (exato) | depth buffer (exato) |
| Câmera arbitrária por beat | limitada (pan/zoom 2D) | livre (orbit/parallax real) |

A skill escolhe o still porque **verificação > espetáculo**: um vídeo que pode
ser provado com `check-layout` e `ffprobe` vale mais que um que "às vezes fica
diferente".

O `.glb` continua sendo entregável: serve para abrir no Blender, no engine do
cliente, ou para re-renderizar stills com outra câmera.

---

## Caminho B (quando o roteiro exige câmera real em 3D)

Use quando o plano pede **parallax verdadeiro**, órbita em torno de um objeto ou
dolly que atravessa o cenário. Requisitos: `@remotion/three`, `three`,
`@react-three/fiber` e Chrome com WebGL no ambiente de render.

```bash
npm i three @react-three/fiber @remotion/three @types/three
```

```tsx
// src/components/GlbStage.tsx  (exemplo de referência — não faz parte do build padrão)
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {useEffect} from 'react';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {staticFile, useCurrentFrame} from 'remotion';

const Stage = () => {
  const {scene} = useThree();
  useEffect(() => {
    new GLTFLoader().load(staticFile('models/door-open.glb'), (gltf) => {
      gltf.scene.name = 'sculta-stage';
      scene.add(gltf.scene);
    });
  }, [scene]);
  return null;
};

export const GlbStage = () => {
  const frame = useCurrentFrame();
  // Câmera: mesma matemática do worldToFrame, em coordenadas 3D (Y-up do glTF!)
  const z = 8 - frame * 0.004;         // dolly determinístico
  return (
    <ThreeCanvas width={1080} height={1920} camera={{position: [0, 1.6, z], fov: 35}}>
      <ambientLight intensity={0.35} />
      <directionalLight position={[3, 6, 4]} intensity={1.2} />
      <Stage />
    </ThreeCanvas>
  );
};
```

Regras ao usar este caminho:

1. **Y-up**: o `.glb` vem em Y-up (metros). Nosso mundo de autoria é Z-up →
   `(x, y, z)_sculta → (x, z, -y)_glTF`. Nunca misture as duas convenções no
   mesmo componente.
2. **Nada de `useEffect` com `Date`/`requestAnimationFrame`**: o `useEffect`
   acima só carrega o asset (permitido). Movimento é função do `frame`.
   O `audit-code.mjs` (A1) reprova `useEffect` em `src/` — se você adotar este
   caminho, registre a exceção no audit **e** em `failure-memory.md`.
3. **Luz fixa**: sem `Environment` remoto, sem HDR baixado da rede (A2).
   Use `ambientLight` + 2 `directionalLight` com valores constantes.
4. **Stickman na frente**: renderize o 2D num `<AbsoluteFill>` por cima do
   `ThreeCanvas`; a oclusão passa a ser resolvida por **depth buffer** e o
   `Scene3D`/`Occluder` deixa de ser necessário nessa cena.
5. **Pé no chão**: a altura do personagem continua `heightM * ppm`; o chão do
   glTF está em y=0 local. Confira com um still e com L1 do `check:layout`.
6. **Render**: `--gl=angle --concurrency=1` e valide dois renders com
   `ffmpeg`/`framemd5` — WebGL varia entre drivers; se divergir, volte ao
   Caminho A.

---

## Checklist de exportação (vale para os dois caminhos)

- [ ] `--scene` no comando (sem ele só a última parte é exportada)
- [ ] `--strict` verde, `--critique` sem `Intersecting` indesejado
- [ ] `.glb` em `public/models/<cena>.glb` (nome = nome da cena em `stage.ts`)
- [ ] still `front` 2048px em `out/sculta/<cena>-front.png`
- [ ] keying → `public/stills/<cena>-front.png` (RGBA)
- [ ] `calibrate --verify` sem drift entre cenas
- [ ] blueprint SVG salvo em `out/sculta/` (leitura humana da geometria)
