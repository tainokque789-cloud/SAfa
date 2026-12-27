# Quaternius Stylized Nature MegaKit (Standard) — Retro GLB (CC0)

A low-res, NES-friendly version of the Standard (free) [Stylized Nature MegaKit](https://quaternius.com/packs/stylizednaturemegakit.html) by [Quaternius](https://quaternius.com/). Same 68 models and geometry as the full-res pack, with every embedded texture resized to a **maximum of 256×256** (aspect ratio kept; PNG format unchanged) and samplers set to **NEAREST** filtering so they stay crunchy when you upscale in Three.js (`NearestFilter`, no mipmaps).

- **License:** [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/). Credit is optional; if you want to credit: *Models by Quaternius (CC0)*.
- **Source:** official Standard zip from [itch.io](https://quaternius.itch.io/stylized-nature-megakit) (68 of 116 models). This is not the paid Pro or Source tier, and it is not QAL.
- Pack scale is unchanged (pebbles ~0.1 tall, common trees ~7–9, twisted trees ~16–19; roughly 1 unit = 1 meter). Models stand in **+Y**.

The 68 files and names match the full-res pack (`CommonTree_1.glb`, `Grass_Common_Tall.glb`, `Rock_Medium_1.glb`, and so on). See the full-res README for the complete category list.

## Hosting / jsDelivr

Upload this `stylized-nature-retro/` folder to your public repo and cut a `v1` release, then load a pinned file like:

```
https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/stylized-nature-retro/CommonTree_1.glb
```

## Three.js snippet

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const loader = new GLTFLoader();
loader.load(
  'https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/stylized-nature-retro/CommonTree_1.glb',
  (gltf) => {
    scene.add(gltf.scene);
  }
);
```

Textures already use NEAREST sampling in the GLB, so they should stay pixelated without extra filter setup. If a material looks soft, you can also set `texture.magFilter = texture.minFilter = THREE.NearestFilter; texture.generateMipmaps = false` after load. These models are static (no animation clips).
