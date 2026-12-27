# Quaternius Animated Women — GLB (CC0)

Self-contained `.glb` conversions of the [Animated Women Characters](https://quaternius.com/packs/animatedwomen.html) pack by [Quaternius](https://quaternius.com/), for use in Three.js.

- **License:** [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) (public domain). Credit is optional; if you want to credit: *Models by Quaternius (CC0)*.
- **Source:** https://quaternius.com/packs/animatedwomen.html (February 2019). The pack ships as FBX / OBJ / Blend; these files are the FBX models converted with Blender 4.2 to glTF Binary, with animations and materials embedded.
- The pack page marks this pack as CC0. It is **not** one of the two packs that use the later Quaternius Asset License (QAL).

## Contents

Four outfits, each in a low-poly and a smooth variant:

| File | Outfit |
|---|---|
| `Female_Casual.glb` / `Smooth_Female_Casual.glb` | Casual top and pants |
| `Female_TankTop.glb` / `Smooth_Female_TankTop.glb` | Tank top |
| `Female_Dress.glb` / `Smooth_Female_Dress.glb` | Dress |
| `Female_Alternative.glb` / `Smooth_Female_Alternative.glb` | Jacket / alternative |

Every model is a single skinned mesh, about **1.8 units tall**, standing up in **+Y**, and includes these 11 animations:

`Female_Idle`, `Female_Walk`, `Female_Run`, `Female_Jump`, `Female_RunningJump`, `Female_Punch`, `Female_SwordSlash`, `Female_Clapping`, `Female_Sitting`, `Female_Standing`, `Female_Death`

Materials are solid colors (no image textures in the original pack). A `Root` node carries a uniform scale of about `0.387` so the original ~4.6-unit models land at 1.8 units; `GLTFLoader` applies that automatically.

## Hosting / jsDelivr

Upload this `animated-women/` folder to your public repo and cut a `v1` release, then load a pinned file like:

```
https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/animated-women/Female_Casual.glb
```

## Three.js snippet

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const loader = new GLTFLoader();
loader.load(
  'https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/animated-women/Female_Casual.glb',
  (gltf) => {
    const model = gltf.scene;
    scene.add(model);

    const mixer = new THREE.AnimationMixer(model);
    const idle = THREE.AnimationClip.findByName(gltf.animations, 'Female_Idle');
    if (idle) mixer.clipAction(idle).play();

    // in your render loop:
    // mixer.update(deltaSeconds);
  }
);
```

Swap `Female_Idle` for any of the clip names above (`Female_Walk`, `Female_Run`, …).
