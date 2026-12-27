# AGENTS.md — quaternius-models

Instructions for AI coding agents (Claude, Cursor, Codex, etc.) using this repo's 3D models in Three.js projects.

## What's here
- 388 CC0 low-poly GLB models by Quaternius, converted for Three.js.
- Folders: `background-humans/` (28 static posed figures + hairstyles), `characters/animated-men/` (8), `characters/animated-women/` (8), `city/` (153 retro, including the complete `Building_*` models), `nature/` (68 retro), `home-interior/` (123). There is no `buildings/` folder; posed humans are at the repo root as `background-humans/`, not under `characters/`.
- **The parts list is [`MODELS.md`](MODELS.md)**, which has every file path, size in meters, and animation names. `models.json` is the same data, machine-readable.
- Only use paths listed in `MODELS.md`. Never guess or invent file names.

## Conventions
- Load with `GLTFLoader` from `three/addons/loaders/GLTFLoader.js`.
- 1 unit = 1 meter, +Y up.
- `city/` and `nature/` use retro 256px textures with NEAREST filtering (NES look). Keep it that way.
- For multiple copies of a skinned character (animated men/women), use `SkeletonUtils.clone()`, not `.clone()`.
- `background-humans/` are static posed meshes (no skin, no clips). `scene.clone()` is fine; do not use `SkeletonUtils` on them.
- Character animations play through `AnimationMixer`, using the exact clip names in `MODELS.md`.

## Hosting: primary and fallback URLs
Always pin to a tag (`v2`), never `main`.

| Role | Base URL |
|---|---|
| Primary (CDN) | `https://cdn.jsdelivr.net/gh/bstrauss23/quaternius-models@v2/` |
| Fallback | `https://raw.githubusercontent.com/bstrauss23/quaternius-models/v2/` |

Both send `Access-Control-Allow-Origin: *`, so browsers can load them cross-origin.

### Known issue: jsDelivr 403
This repo (~67 MB) is over jsDelivr's 50 MB GitHub package limit. Most requests succeed, but jsDelivr can **intermittently return HTTP 403** with the body
`Package size exceeded the configured limit of 50 MB`. A retry usually works.

**Required behavior:** every model load must fall back to the raw GitHub URL if the jsDelivr request fails. Don't let one failed CDN hit break the scene.

```js
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const BASES = [
  'https://cdn.jsdelivr.net/gh/bstrauss23/quaternius-models@v2/',
  'https://raw.githubusercontent.com/bstrauss23/quaternius-models/v2/',
];
const loader = new GLTFLoader();
const cache = new Map();

export function loadModel(path) {
  if (!cache.has(path)) {
    cache.set(path, (async () => {
      let lastErr;
      for (const base of BASES) {
        try {
          return await loader.loadAsync(base + path);
        } catch (err) {
          lastErr = err;
          console.warn(`[models] ${base} failed for ${path}, trying next`);
        }
      }
      cache.delete(path);
      throw lastErr;
    })());
  }
  return cache.get(path);
}

// usage
const gltf = await loadModel('home-interior/Bed_King.glb');
scene.add(gltf.scene.clone());
```

Notes:
- Load each path once and clone it for repeats (the cache above does this). It's faster and stays under raw GitHub's rate limits.
- `raw.githubusercontent.com` isn't a CDN: it's slower and rate-limited under heavy traffic. That's fine for development and as a fallback, but not as the only source for a high-traffic public piece.
- Permanent fix, if ever needed: split the models into repos under 50 MB each so jsDelivr serves them fully.

## Don'ts
- Don't hotlink `main`. Always use `v2` or a newer tag.
- Don't modify or re-export the GLBs in consuming projects. Load them as-is.
- Don't use models that aren't listed in `MODELS.md`.

## License
CC0 1.0 (public domain). Credit to Quaternius is appreciated but not required.
