# Quaternius Downtown City MegaKit (Standard) — retro GLB (CC0)

Retro, low-resolution texture variant of the Standard (free) [Downtown City MegaKit](https://quaternius.com/packs/downtowncitymegakit.html) by [Quaternius](https://quaternius.com/), for NES-style / pixelated Three.js scenes.

- **License:** [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) (public domain). Credit is optional; if you want to credit: *Models by Quaternius (CC0)*.
- **Source:** the official Standard zip from [itch.io](https://quaternius.itch.io/downtown-city-megakit) (no account or payment required). Same 153-model free subset as the full-res pack; **not** the paid Source tier.
- The pack page and the included `License.txt` both mark this pack as CC0. It is **not** one of the two packs that use the later Quaternius Asset License (QAL).

Geometry, names, materials, and scale are the same as the full-res pack. Textures were resized to a **maximum of 256×256** (aspect ratio preserved, never upscaled) and transcoded to **WebP** (quality 90). A 256 px PNG zip of this set was ~52 MB, over the 24 MB attachment limit; WebP at 256 px kept the preferred texture size and brought the zip under the cap, so textures were **not** dropped to 128 px. Every sampler uses **NEAREST** filtering (`magFilter` / `minFilter` = 9728) for a crisp pixelated look.

## Contents

153 static models, original names kept, all in this folder (the source pack had no model subfolders). Categories and sizes match the full-res pack:

| Category | Files | Typical size (X × Y × Z) |
|---|---|---|
| Brick (walls, windows, columns, trim, insets) | 38 | modular pieces ~2 wide; wall heights 1 / 3 / 4 |
| Decal (arrows, crosswalks, lane stripes, words) | 17 | flat on XZ (Y thickness 0), slightly below y = 0 |
| Cornice (Brick / Metal / Trim) | 15 | ~2 × 1 × 0.4 |
| Metal (columns, first-floor walls, windows) | 14 | heights ~1–3 |
| Street (2/4-lane, curves, intersections, asphalt) | 14 | e.g. 2-lane 6 × 0.15 × 12; 4-lane 6 × 0.15 × 18; 4-way ~24.7 × 0.15 × 24.7 |
| Roof (2×2 / 4×4 and slate + cornice) | 13 | slate pieces up to ~3.2 tall |
| Trim (columns, first-floor, windows, guards) | 11 | heights ~0.02–3.0 |
| Sidewalk (3 m straight / corners / planter / stripes) | 8 | 3 m tiles, curb height 0.15; planter ~0.5 tall |
| Prop (AC unit, bollard, drain, manhole, planter) | 5 | bollard ~0.89 tall; others ~0.03–0.60 |
| Stairs (entrance + metal rails) | 4 | ~1.0–2.0 tall |
| Building (Small_1, Medium_2_001, Large_2) | 3 | heights ~17.0 / 25.0 / 28.0 |
| DoorFrame (Metal, Trim, Wooden) | 3 | 2 × 3 × ~0.23 |
| Door (1–3) | 3 | 1 × 2.2 × 0.26 |
| Floor (2×2, 4×4, Inset) | 3 | 2 or 4 square, thickness 0.10 |
| Entrance (Concrete 2×1 and 2×2) | 2 | ~1.0 tall |

**Scale:** the pack’s own units were kept (**1 unit ≈ 1 meter**, **+Y** up). See the full-res README for the longer scale note.

## Hosting / jsDelivr

Upload this `downtown-city-retro/` folder to your public repo and cut a `v1` release, then load a pinned file like:

```
https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/downtown-city-retro/Building_Small_1.glb
```

## Three.js snippet

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const loader = new GLTFLoader();
loader.load(
  'https://cdn.jsdelivr.net/gh/bstrauss23/<repo>@v1/downtown-city-retro/Building_Small_1.glb',
  (gltf) => {
    scene.add(gltf.scene);
  }
);
```

These models are static (no animation clips). Swap the filename for any other `.glb` in this folder. Textures are WebP; `GLTFLoader` handles that in current browsers with no extra plugin.
