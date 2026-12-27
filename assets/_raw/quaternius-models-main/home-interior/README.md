# Quaternius Ultimate House Interior Pack — GLB (CC0)

Self-contained `.glb` conversions of the [Ultimate House Interior Pack](https://quaternius.com/packs/ultimatehomeinterior.html) by [Quaternius](https://quaternius.com/), for use in Three.js.

- **License:** [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) (public domain). Credit is optional; if you want to credit: *Models by Quaternius (CC0)*.
- **Source:** the official free pack. The pack page’s Google Drive folder was over quota, so the files were taken from the [same June 2020 zip that Quaternius uploaded to OpenGameArt](https://opengameart.org/content/lowpoly-house-interior-pack) (`ultimate_house_interior_pack_-_june_2020.zip`, 12,780,107 bytes). That posting is also marked CC0 and is the complete 123-model pack (FBX, OBJ, and Blend). There is no paid-only tier of this pack.
- The pack page, the OpenGameArt posting, and this `License.txt` all mark the pack as CC0. It is **not** one of the two packs that use the later Quaternius Asset License (QAL).

The official zip ships FBX / OBJ / Blend only (no glTF). Each FBX was converted to a self-contained `.glb` in Blender. These models use **flat vertex / material colors only** (no image textures), so there is no separate retro pack.

**Scale:** the official FBX was consistently about 2× real-world size (doors ~4.2 units tall, forks ~0.40 units long). A uniform **0.5** scale was baked into the meshes so that **1 unit ≈ 1 meter**. After that, a door is ~0.87 × 2.09 × 0.21, a king bed is ~1.53 × 0.61 × 1.98, a dining chair is ~0.88 tall, a fridge is ~1.65 tall, and a fork is ~0.20 long. Models stand in **+Y**.

## Contents

123 static models, original names kept (already URL-safe), all in this folder (the source `FBX/` folder was flat; there were no model subfolders).

| Category | Files | Typical size after scale (X × Y × Z) |
|---|---|---|
| Light (ceiling, floor, stand, desk, chandelier, shapes) | 20 | ceiling/floor lamps ~0.1–1.6 tall; stands ~1.47–1.50 |
| Bathroom (tub, mirrors, shower, sink, toilets, towel, washer) | 11 | shower ~1.77 tall; tub ~0.80 × 0.63 × 1.95; toilet ~0.95 tall |
| Door (1–9 and Double) | 10 | single ~0.87 × 2.09 × 0.21; double ~1.74 wide |
| Kitchen (cabinets, drawers, fridge, ovens, sink) | 10 | base cabinets ~0.78–0.81 tall; fridge ~1.65 tall |
| Couch (small / medium / large / L) | 8 | large ~2.74 × 1.05 × 1.00 |
| Houseplant (1–8) | 8 | ~0.19–0.78 tall |
| Window (large, round, small) | 8 | large ~0.92 × 0.85; small ~0.46 × 0.62 |
| Shelf (including small wall shelves) | 6 | tall shelves ~1.58–2.22; small ~0.19–0.29 |
| Column (round / square) | 5 | ~0.89–2.71 tall |
| Drawer (chests 1–5) | 5 | ~0.65–1.04 tall |
| Trashcan | 5 | ~0.28–1.11 tall |
| Chair (1–4) | 4 | ~0.84–0.88 tall |
| Bed (Bunk, King, Single) | 3 | king ~1.53 × 0.61 × 1.98; bunk ~1.52 tall; single ~0.99 × 0.68 × 1.97 |
| Carpet (1, 2, Round) | 3 | thin rugs, ~1.07–1.59 across |
| NightStand (1–3) | 3 | ~0.41–0.47 tall |
| Plate (1–3) | 3 | ~0.18–0.20 across |
| Table (Round Large / Small / Small2) | 3 | large ~1.86 × 0.56 × 0.97 |
| Curtains (Single, Double) | 2 | ~2.17 tall |
| Bookshelf | 1 | ~1.16 × 2.22 × 0.38 |
| Fireplace | 1 | ~1.62 × 1.28 × 0.58 |
| Stool | 1 | ~0.69 tall |
| Fork, Knife, Spoon | 3 | ~0.20 long |

## Hosting / jsDelivr

Upload this `home-interior/` folder to your public repo and cut a `v1` release, then load a pinned file like:

```
https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/home-interior/Bed_King.glb
```

## Three.js snippet

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const loader = new GLTFLoader();
loader.load(
  'https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/home-interior/Bed_King.glb',
  (gltf) => {
    scene.add(gltf.scene);
  }
);
```

These models are static (no animation clips) and untextured (solid material colors). Swap the filename for any other `.glb` in this folder.
