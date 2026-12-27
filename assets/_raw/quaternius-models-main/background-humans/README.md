# Quaternius Background Posed Humans — GLB (CC0)

Self-contained `.glb` conversions of the [Background Posed Humans Pack](https://quaternius.com/packs/backgroundposedhumans.html) by [Quaternius](https://quaternius.com/), for use in Three.js.

- **License:** [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) (public domain). Credit is optional; if you want to credit: *Background characters by Quaternius (CC0)*.
- **Source:** the official free pack (August 2018). The pack page’s Google Drive folder was over quota, so the files were taken from the [same zip that Quaternius uploaded to OpenGameArt](https://opengameart.org/content/lowpoly-posed-humans) (`Posed Background Characters by @Quaternius.zip`, 5,454,940 bytes). That posting is also marked CC0 and contains the complete 28-model set (FBX, OBJ, and Blend). There is no paid-only tier.
- The pack page, the OpenGameArt posting, and the included `License.txt` all mark this pack as CC0. It is **not** one of the two packs that use the later Quaternius Asset License (QAL). (The official `License.txt` still has a copy-paste title of “Knight Pack”; the credit line in the same file is “Background characters by Quaternius”.)

The official zip ships FBX / OBJ / Blend only (no glTF). Each FBX was converted to a self-contained `.glb` in Blender. These models are **static posed meshes**: no armature, no skin, no animation clips, and **flat material colors** (no image textures), so there is no separate retro pack.

**Scale:** a uniform per-gender scale was baked in so the standing pose of each gender is **1.80 m** tall (**+Y** up). Male models use a factor of ~0.470; female models use ~0.486. Hairstyles use the same factor as their gender so they stay proportional (they are separate hair meshes at the origin, not already placed on a head). Waving poses are taller than 1.80 m because of a raised arm; sitting and picking-up poses are shorter.

## Contents

28 models, original names kept (already URL-safe). Source subfolders were kept and made URL-safe (`Female Hairstyles` → `Female/hairstyles/`, and likewise for poses).

| Folder | Files | Notes |
|---|---|---|
| `Female/poses/` | 10 | Female body poses (including `Woman_Standing_Waving.glb`, official name kept) |
| `Female/hairstyles/` | 4 | `Female_Hairstyle_1`–`4`, attachable hair only |
| `Male/poses/` | 10 | Male body poses |
| `Male/hairstyles/` | 4 | `Male_Hairstyle_1`–`4`, attachable hair only |

Shared pose names: `LookingUp`, `PickingUp`, `Running`, `Sitting`, `Sitting_Cheering`, `Standing` (~1.80 m), `Standing_CoveringEyes`, `Standing_Hips`, `Walking`, and waving (`Male_Standing_Waving` / `Woman_Standing_Waving`).

## Hosting / jsDelivr

Upload this `background-posed-humans/` folder (Ben’s repo layout is `characters/background-posed-humans/`) and cut a release, then load a pinned file like:

```
https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v2/characters/background-posed-humans/Male/poses/Male_Standing.glb
```

## Three.js snippet

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const loader = new GLTFLoader();
loader.load(
  'https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v2/characters/background-posed-humans/Male/poses/Male_Standing.glb',
  (gltf) => {
    scene.add(gltf.scene.clone()); // static mesh; scene.clone() is fine
  }
);
```

These models are static (no animation clips) and untextured (solid material colors). Swap the path for any other `.glb` in this folder. Do not use `SkeletonUtils` here.
