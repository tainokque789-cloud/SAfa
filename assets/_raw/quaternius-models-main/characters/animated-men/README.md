# Quaternius Animated Men — GLB (CC0)

Self-contained `.glb` conversions of the [Animated Men Characters](https://quaternius.com/packs/animatedmen.html) pack by [Quaternius](https://quaternius.com/), for use in Three.js.

- **License:** [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) (public domain). Credit is optional; if you want to credit: *Models by Quaternius (CC0)*.
- **Source:** https://quaternius.com/packs/animatedmen.html (February 2019). The pack ships as FBX / OBJ / Blend; these files are the FBX models converted with Blender 4.2 to glTF Binary, with animations and materials embedded.
- The pack page and the original `License.txt` (included here) both mark this pack as CC0. It is **not** one of the two packs that use the later Quaternius Asset License (QAL).

## Contents

`animated-men/` has eight models — four outfits, each in a low-poly and a smooth variant:

| File | Outfit |
|---|---|
| `Male_Casual.glb` / `Smooth_Male_Casual.glb` | T-shirt and shorts |
| `Male_LongSleeve.glb` / `Smooth_Male_LongSleeve.glb` | Long-sleeve shirt |
| `Male_Shirt.glb` / `Smooth_Male_Shirt.glb` | Button shirt |
| `Male_Suit.glb` / `Smooth_Male_Suit.glb` | Suit |

Every model is a single skinned mesh, about **1.8 units tall**, standing up in **+Y**, and includes these 11 animations:

`Man_Idle`, `Man_Walk`, `Man_Run`, `Man_Jump`, `Man_RunningJump`, `Man_Punch`, `Man_SwordSlash`, `Man_Clapping`, `Man_Sitting`, `Man_Standing`, `Man_Death`

Materials are solid colors (no image textures in the original pack). A `Root` node carries a uniform scale of about `0.374` so the original ~4.8-unit models land at 1.8 units; `GLTFLoader` applies that automatically.

## Hosting / jsDelivr

Upload the `animated-men/` folder to your public repo and cut a `v1` release, then load a pinned file like:

```
https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/animated-men/Male_Casual.glb
```

## Three.js snippet

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const loader = new GLTFLoader();
loader.load(
  'https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/animated-men/Male_Casual.glb',
  (gltf) => {
    const model = gltf.scene;
    scene.add(model);

    const mixer = new THREE.AnimationMixer(model);
    const idle = THREE.AnimationClip.findByName(gltf.animations, 'Man_Idle');
    if (idle) mixer.clipAction(idle).play();

    // in your render loop:
    // mixer.update(deltaSeconds);
  }
);
```

Swap `Man_Idle` for any of the clip names above (`Man_Walk`, `Man_Run`, …).
