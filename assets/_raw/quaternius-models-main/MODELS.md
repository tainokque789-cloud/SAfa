# Quaternius models catalog (v2)

Catalog of the CC0 low-poly models in [`bstrauss23/quaternius-models`](https://github.com/bstrauss23/quaternius-models) at tag **`v2`**, for an AI coding assistant building Three.js scenes. **Only use paths listed here. Never invent file names.** Tag `v2` contains everything from `v1` plus `background-humans/`.

## Folder layout (388 models)

| Folder | Models | What it is |
|---|---|---|
| `background-humans/` | 28 | Static posed figures and attachable hairstyles (top-level, not under `characters/`). Subfolders: `Female/poses/`, `Female/hairstyles/`, `Male/poses/`, `Male/hairstyles/`. |
| `characters/animated-men/` | 8 | Skinned, animated men |
| `characters/animated-women/` | 8 | Skinned, animated women |
| `city/` | 153 | Downtown City MegaKit **retro** (256 px / NEAREST / WebP). Includes the three complete buildings (`Building_Small_1`, `Building_Medium_2_001`, `Building_Large_2`) — they were not split into a separate folder. |
| `nature/` | 68 | Stylized Nature MegaKit **retro** (256 px / NEAREST / WebP) |
| `home-interior/` | 123 | Ultimate House Interior, flat colors |

There is no `buildings/` folder and no `characters/background-posed-humans/` folder in this tag.

## Base URL, license, and rules

**Base URL:**

```
https://cdn.jsdelivr.net/gh/bstrauss23/quaternius-models@v2/
```

Full file URL = base URL + path from the tables (for example `https://cdn.jsdelivr.net/gh/bstrauss23/quaternius-models@v2/home-interior/Bed_King.glb`).

**License:** [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) models by [Quaternius](https://quaternius.com/). Credit is optional: *Models by Quaternius (CC0)*.

**Rules:**

- Load with `GLTFLoader` from `three/addons/loaders/GLTFLoader.js`. Do not use the legacy `three/examples/jsm/` path unless the project already does.
- **1 unit = 1 meter, +Y up.** Place feet / bases on y = 0 unless a note says otherwise.
- Use **only** the paths in this file. Do not guess names (`Door_10`, `Male_Hoodie`, `Pine_6`, etc. do not exist). `Door_1.glb` exists in both `city/` and `home-interior/` — they are different models; use the path from the folder you mean.
- The repo is over jsDelivr’s 50 MB package cap. Individual files usually return 200 with `access-control-allow-origin: *` and a valid `glTF` file. If a request returns **403** (“Package size exceeded the configured limit of 50 MB”), retry once, or fall back to `https://raw.githubusercontent.com/bstrauss23/quaternius-models/v2/<path>` (also CORS `*`). GitHub Pages is not enabled for this repo.
- **Animated men and women are skinned.** When placing more than one of those, clone with `SkeletonUtils.clone(gltf.scene)` from `three/addons/utils/SkeletonUtils.js` — not `scene.clone()`. Play clips with `AnimationMixer` on that clone; clip names are listed once per pack below (there is no roll clip). Call `mixer.update(deltaSeconds)` every frame. **Background posed humans are static unskinned meshes** (no clips): `scene.clone()` is fine, and `SkeletonUtils` is not needed.
- **City** and **nature** in this tag are the **retro** packs: textures max 256 px, **NEAREST** samplers, WebP. Do not override samplers to LINEAR if you want the pixelated look. Geometry is unchanged from the full-res packs (full-res city/nature were not uploaded).
- **City decals** (and some sidewalk stripes) are flat (Y thickness 0) and sit around **y = −0.13**. They are road markings, not walls.
- **Home-interior** models are flat-colored (no image textures). Character packs (animated men/women and background posed humans) are also solid material colors.
- **NES-style look:** render at a low internal resolution (for example 320×180 or 256×224) and upscale to the canvas with a nearest-neighbor / pixelated filter (`magFilter` / `minFilter` = `THREE.NearestFilter` on the render target). Prefer `MeshLambertMaterial` or `mesh.material.flatShading = true`. Keep camera movement on a pixel grid if you want crunchy motion. City and nature retro textures already use NEAREST.

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { SkeletonUtils } from 'three/addons/utils/SkeletonUtils.js';

const BASE = 'https://cdn.jsdelivr.net/gh/bstrauss23/quaternius-models@v2';
const loader = new GLTFLoader();

loader.load(`${BASE}/characters/animated-men/Male_Casual.glb`, (gltf) => {
  const root = SkeletonUtils.clone(gltf.scene); // required for a second copy
  scene.add(root);
  const mixer = new THREE.AnimationMixer(root);
  const clip = THREE.AnimationClip.findByName(gltf.animations, 'Man_Idle');
  mixer.clipAction(clip).play();
  // in your animate loop: mixer.update(deltaSeconds);
});
```

## `characters/animated-men/` — Animated Men (8 models)

Solid-color skinned characters, scaled to **1.80 m** tall. `Smooth_*` is the same outfit and rig with a smoother mesh. All 8 files share these **11 clips** (no `Man_Roll`):

`Man_Idle`, `Man_Walk`, `Man_Run`, `Man_Jump`, `Man_RunningJump`, `Man_Punch`, `Man_SwordSlash`, `Man_Clapping`, `Man_Sitting`, `Man_Standing`, `Man_Death`.

Dimensions are the rest-pose bounding box (idle-ready skeleton), W × H × D in meters.

| Path | W × H × D (m) | Notes |
|---|---|---|
| `characters/animated-men/Male_Casual.glb` | 0.601 × 1.8 × 0.31 | skinned; solid colors |
| `characters/animated-men/Male_LongSleeve.glb` | 0.601 × 1.8 × 0.341 | skinned; solid colors |
| `characters/animated-men/Male_Shirt.glb` | 0.6 × 1.8 × 0.309 | skinned; solid colors |
| `characters/animated-men/Male_Suit.glb` | 0.601 × 1.8 × 0.35 | skinned; solid colors |
| `characters/animated-men/Smooth_Male_Casual.glb` | 0.591 × 1.8 × 0.305 | smoother mesh; same rig and clips |
| `characters/animated-men/Smooth_Male_LongSleeve.glb` | 0.591 × 1.8 × 0.336 | smoother mesh; same rig and clips |
| `characters/animated-men/Smooth_Male_Shirt.glb` | 0.591 × 1.8 × 0.305 | smoother mesh; same rig and clips |
| `characters/animated-men/Smooth_Male_Suit.glb` | 0.591 × 1.8 × 0.345 | smoother mesh; same rig and clips |

## `characters/animated-women/` — Animated Women (8 models)

Solid-color skinned characters, scaled to **1.80 m** tall. `Smooth_*` is the same outfit and rig with a smoother mesh. All 8 files share these **11 clips** (no `Female_Roll`):

`Female_Idle`, `Female_Walk`, `Female_Run`, `Female_Jump`, `Female_RunningJump`, `Female_Punch`, `Female_SwordSlash`, `Female_Clapping`, `Female_Sitting`, `Female_Standing`, `Female_Death`.

| Path | W × H × D (m) | Notes |
|---|---|---|
| `characters/animated-women/Female_Alternative.glb` | 0.631 × 1.8 × 0.326 | skinned; solid colors |
| `characters/animated-women/Female_Casual.glb` | 0.627 × 1.8 × 0.327 | skinned; solid colors |
| `characters/animated-women/Female_Dress.glb` | 0.627 × 1.8 × 0.461 | skinned; solid colors |
| `characters/animated-women/Female_TankTop.glb` | 0.626 × 1.8 × 0.324 | skinned; solid colors |
| `characters/animated-women/Smooth_Female_Alternative.glb` | 0.62 × 1.8 × 0.319 | smoother mesh; same rig and clips |
| `characters/animated-women/Smooth_Female_Casual.glb` | 0.62 × 1.8 × 0.318 | smoother mesh; same rig and clips |
| `characters/animated-women/Smooth_Female_Dress.glb` | 0.617 × 1.8 × 0.446 | smoother mesh; same rig and clips |
| `characters/animated-women/Smooth_Female_TankTop.glb` | 0.616 × 1.8 × 0.316 | smoother mesh; same rig and clips |

## `background-humans/` — Background Posed Humans (28 models)

Solid-color **static posed figures** (August 2018 pack). **Not skinned and not animated** — no armature, no clips. `scene.clone()` is fine; do **not** use `SkeletonUtils` here.

A uniform per-gender scale was baked so the standing pose of each gender is **1.80 m** tall (+Y). Waving poses are taller because of a raised arm; sitting and picking-up poses are shorter. The 8 hairstyles are separate hair meshes at the origin (same scale factor as that gender, not independently scaled to 1.80 m) — place them on a head yourself.

Official names kept, including `Woman_Standing_Waving.glb`. Subfolders: `Female/poses/`, `Female/hairstyles/`, `Male/poses/`, `Male/hairstyles/`. Flat colors, no image textures.

Dimensions are the world-space bounding box, W × H × D in meters.

| Path | W × H × D (m) | Notes |
|---|---|---|
| `background-humans/Female/poses/Female_LookingUp.glb` | 0.664 × 1.746 × 0.518 | static posed mesh; solid colors; looking up |
| `background-humans/Female/poses/Female_PickingUp.glb` | 0.525 × 1.099 × 1.015 | static posed mesh; solid colors; crouched / reaching down |
| `background-humans/Female/poses/Female_Running.glb` | 0.407 × 1.799 × 1.003 | static posed mesh; solid colors; mid-run |
| `background-humans/Female/poses/Female_Sitting.glb` | 0.495 × 1.444 × 0.685 | static posed mesh; solid colors; seated |
| `background-humans/Female/poses/Female_Sitting_Cheering.glb` | 0.523 × 1.587 × 0.714 | static posed mesh; solid colors; seated, arms up |
| `background-humans/Female/poses/Female_Standing.glb` | 0.493 × 1.8 × 0.34 | static posed mesh; solid colors; standing (~1.80 m) |
| `background-humans/Female/poses/Female_Standing_CoveringEyes.glb` | 0.496 × 1.832 × 0.458 | static posed mesh; solid colors; standing, hands at eyes |
| `background-humans/Female/poses/Female_Standing_Hips.glb` | 0.701 × 1.811 × 0.339 | static posed mesh; solid colors; standing, hands on hips |
| `background-humans/Female/poses/Female_Walking.glb` | 0.515 × 1.803 × 0.658 | static posed mesh; solid colors; mid-stride |
| `background-humans/Female/poses/Woman_Standing_Waving.glb` | 0.516 × 2.046 × 0.342 | static posed mesh; solid colors; standing, one arm raised (taller than 1.80 m because of the wave); official name kept |
| `background-humans/Female/hairstyles/Female_Hairstyle_1.glb` | 0.254 × 0.309 × 0.272 | attachable hair mesh only (not a full figure); same scale as female bodies; origin-centered, not pre-placed on a head; solid colors |
| `background-humans/Female/hairstyles/Female_Hairstyle_2.glb` | 0.3 × 0.403 × 0.272 | attachable hair mesh only (not a full figure); same scale as female bodies; origin-centered, not pre-placed on a head; solid colors |
| `background-humans/Female/hairstyles/Female_Hairstyle_3.glb` | 0.254 × 0.255 × 0.272 | attachable hair mesh only (not a full figure); same scale as female bodies; origin-centered, not pre-placed on a head; solid colors |
| `background-humans/Female/hairstyles/Female_Hairstyle_4.glb` | 0.254 × 0.371 × 0.383 | attachable hair mesh only (not a full figure); same scale as female bodies; origin-centered, not pre-placed on a head; solid colors |
| `background-humans/Male/poses/Male_LookingUp.glb` | 0.933 × 1.731 × 0.556 | static posed mesh; solid colors; looking up |
| `background-humans/Male/poses/Male_PickingUp.glb` | 0.747 × 1.092 × 1.013 | static posed mesh; solid colors; crouched / reaching down |
| `background-humans/Male/poses/Male_Running.glb` | 0.571 × 1.806 × 1.04 | static posed mesh; solid colors; mid-run |
| `background-humans/Male/poses/Male_Sitting.glb` | 0.588 × 1.456 × 0.668 | static posed mesh; solid colors; seated |
| `background-humans/Male/poses/Male_Sitting_Cheering.glb` | 0.68 × 1.696 × 0.745 | static posed mesh; solid colors; seated, arms up |
| `background-humans/Male/poses/Male_Standing.glb` | 0.582 × 1.8 × 0.325 | static posed mesh; solid colors; standing (~1.80 m) |
| `background-humans/Male/poses/Male_Standing_CoveringEyes.glb` | 0.676 × 1.81 × 0.436 | static posed mesh; solid colors; standing, hands at eyes |
| `background-humans/Male/poses/Male_Standing_Hips.glb` | 0.932 × 1.794 × 0.339 | static posed mesh; solid colors; standing, hands on hips |
| `background-humans/Male/poses/Male_Standing_Waving.glb` | 0.735 × 2.099 × 0.367 | static posed mesh; solid colors; standing, one arm raised (taller than 1.80 m because of the wave) |
| `background-humans/Male/poses/Male_Walking.glb` | 0.572 × 1.805 × 0.685 | static posed mesh; solid colors; mid-stride |
| `background-humans/Male/hairstyles/Male_Hairstyle_1.glb` | 0.236 × 0.291 × 0.24 | attachable hair mesh only (not a full figure); same scale as male bodies; origin-centered, not pre-placed on a head; solid colors |
| `background-humans/Male/hairstyles/Male_Hairstyle_2.glb` | 0.236 × 0.246 × 0.269 | attachable hair mesh only (not a full figure); same scale as male bodies; origin-centered, not pre-placed on a head; solid colors |
| `background-humans/Male/hairstyles/Male_Hairstyle_3.glb` | 0.244 × 0.296 × 0.281 | attachable hair mesh only (not a full figure); same scale as male bodies; origin-centered, not pre-placed on a head; solid colors |
| `background-humans/Male/hairstyles/Male_Hairstyle_4.glb` | 0.237 × 0.191 × 0.274 | attachable hair mesh only (not a full figure); same scale as male bodies; origin-centered, not pre-placed on a head; solid colors |

## `city/` — Downtown City MegaKit, **retro** (153 models)

The **256 px / NEAREST / WebP** Standard (free) city pack, not the full-res PNG/WebP 2K set. Geometry and names match the official pack. Units are meters. Modular brick wall pieces are **2 m wide × 0.2 m thick**, with heights of **1 / 3 / 4 m**. Sidewalk tiles are **3 m**. Complete buildings (`Building_*`) are pre-assembled. Decals are flat; see notes.

| Path | W × H × D (m) | Notes |
|---|---|---|
| `city/Brick_90Angle_L.glb` | 0.706 × 3 × 0.7 |  |
| `city/Brick_90Angle_R.glb` | 0.706 × 3 × 0.7 |  |
| `city/Brick_BottomTrim.glb` | 2 × 3 × 0.229 |  |
| `city/Brick_Column_RedBricks.glb` | 0.526 × 3.002 × 0.72 |  |
| `city/Brick_Column_Small.glb` | 0.25 × 3 × 0.35 |  |
| `city/Brick_Column_TrimBricks.glb` | 0.651 × 3.001 × 0.636 |  |
| `city/Brick_CornerColumn_Bottom.glb` | 1.26 × 3 × 1.26 |  |
| `city/Brick_CornerColumn_Cap.glb` | 1.26 × 1.012 × 1.26 |  |
| `city/Brick_CornerColumn_CapShort.glb` | 1.26 × 0.241 × 1.26 |  |
| `city/Brick_CornerColumn_Center.glb` | 1.14 × 3 × 1.14 |  |
| `city/Brick_CornerColumn_Center_Half.glb` | 0 × 3.139 × 1.14 |  |
| `city/Brick_CornerColumn_Top.glb` | 1.26 × 3 × 1.26 |  |
| `city/Brick_Corner_Plain.glb` | 2 × 3 × 2 |  |
| `city/Brick_HalfColumn_Bottom.glb` | 1.109 × 3 × 0.276 |  |
| `city/Brick_HalfColumn_Center.glb` | 0.932 × 3 × 0.213 |  |
| `city/Brick_HalfColumn_Top.glb` | 1.109 × 3 × 0.276 |  |
| `city/Brick_HalfTrim.glb` | 2 × 3 × 0.225 |  |
| `city/Brick_Inset.glb` | 4 × 3 × 0.2 |  |
| `city/Brick_Inset_Window.glb` | 4 × 3 × 0.374 |  |
| `city/Brick_Inset_Window_Curved.glb` | 4 × 3 × 0.374 |  |
| `city/Brick_Inset_Window_Curved_Small.glb` | 4 × 3 × 0.343 |  |
| `city/Brick_InteriorWall_1.glb` | 2 × 1 × 0 |  |
| `city/Brick_InteriorWall_3.glb` | 2 × 3 × 0 |  |
| `city/Brick_InteriorWall_4.glb` | 2 × 4 × 0 |  |
| `city/Brick_Ornament_Horizontal.glb` | 2 × 0.314 × 0.051 |  |
| `city/Brick_Plain_1.glb` | 2 × 1 × 0.2 | modular wall 2 m wide × 1 m tall × 0.2 m thick |
| `city/Brick_Plain_3.glb` | 2 × 3 × 0.2 | modular wall 2 × 3 × 0.2 |
| `city/Brick_Plain_3_noWear.glb` | 2 × 3 × 0.2 | modular wall 2 × 3 × 0.2 |
| `city/Brick_Plain_4.glb` | 2 × 4 × 0.2 | modular wall 2 × 4 × 0.2 |
| `city/Brick_RedWhite_DoubleWindow.glb` | 4 × 3 × 0.277 |  |
| `city/Brick_TopTrim.glb` | 2 × 3 × 0.2 |  |
| `city/Brick_TopTrim_90Angle_L.glb` | 0.706 × 3 × 0.7 |  |
| `city/Brick_TopTrim_90Angle_R.glb` | 0.706 × 3 × 0.7 |  |
| `city/Brick_TopTrim_Corner.glb` | 2 × 3 × 2 |  |
| `city/Brick_Window_CurvedDouble.glb` | 4 × 3 × 0.261 |  |
| `city/Brick_Window_Square_Single.glb` | 2 × 3 × 0.271 |  |
| `city/Brick_Window_Trim.glb` | 2 × 3 × 0.304 |  |
| `city/Brick_Window_Trim_Single.glb` | 2 × 3 × 0.277 |  |
| `city/Building_Large_2.glb` | 20.644 × 28 × 16.645 | complete building |
| `city/Building_Medium_2_001.glb` | 15.056 × 25.009 × 13.056 | complete building |
| `city/Building_Small_1.glb` | 12.46 × 17.026 × 14.536 | complete building |
| `city/Cornice_Brick_90Angle_L.glb` | 2 × 1 × 0.9 |  |
| `city/Cornice_Brick_90Angle_R.glb` | 2 × 1 × 0.9 |  |
| `city/Cornice_Brick_Center.glb` | 2 × 1 × 0.4 |  |
| `city/Cornice_Brick_L.glb` | 2 × 1 × 0.4 |  |
| `city/Cornice_Brick_R.glb` | 2 × 1 × 0.4 |  |
| `city/Cornice_Metal_90Angle_L.glb` | 2 × 1 × 0.7 |  |
| `city/Cornice_Metal_90Angle_R.glb` | 2 × 1 × 0.7 |  |
| `city/Cornice_Metal_Center.glb` | 2 × 1 × 0.2 |  |
| `city/Cornice_Metal_L.glb` | 2.1 × 1 × 0.2 |  |
| `city/Cornice_Metal_R.glb` | 2.1 × 1 × 0.2 |  |
| `city/Cornice_Trim_90Angle_L.glb` | 2 × 0.998 × 1.128 |  |
| `city/Cornice_Trim_90Angle_R.glb` | 2 × 0.998 × 1.128 |  |
| `city/Cornice_Trim_Center.glb` | 2 × 0.998 × 0.628 |  |
| `city/Cornice_Trim_L.glb` | 2.528 × 0.998 × 0.628 |  |
| `city/Cornice_Trim_R.glb` | 2.528 × 0.998 × 0.628 |  |
| `city/Decal_ArrowForwardLeft.glb` | 1.776 × 0 × 2.675 | flat decal, sits around y = −0.13 |
| `city/Decal_ArrowForwardRight.glb` | 1.776 × 0 × 2.675 | flat decal, sits around y = −0.13 |
| `city/Decal_ArrowStraight.glb` | 0.943 × 0 × 2.37 | flat decal, sits around y = −0.13 |
| `city/Decal_ArrowTurnLeft.glb` | 1.988 × 0 × 2.502 | flat decal, sits around y = −0.13 |
| `city/Decal_ArrowTurnRight.glb` | 1.988 × 0 × 2.502 | flat decal, sits around y = −0.13 |
| `city/Decal_Bikelane.glb` | 2.965 × 0 × 2.816 | flat decal, sits around y = −0.13 |
| `city/Decal_BrokenLine_Straight.glb` | 6 × 0 × 0.2 | flat decal, sits around y = −0.13 |
| `city/Decal_Crosswalk.glb` | 4.538 × 0 × 5.426 | flat decal, sits around y = −0.13 |
| `city/Decal_Crosswalk_Wide.glb` | 4.666 × 0 × 11.416 | flat decal, sits around y = −0.13 |
| `city/Decal_Curve_2Lane_Stripe.glb` | 8.8 × 0 × 8.8 | flat decal, sits around y = −0.13 |
| `city/Decal_Curve_4LaneShort.glb` | 9.1 × 0 × 9.1 | flat decal, sits around y = −0.13 |
| `city/Decal_Curve_4LaneShort_DoubleYellow.glb` | 9.197 × 0 × 9.197 | flat decal, sits around y = −0.13 |
| `city/Decal_Curve_4LaneShort_Stripe.glb` | 14.8 × 0 × 14.8 | flat decal, sits around y = −0.13 |
| `city/Decal_DoubleYellow_Straight.glb` | 6 × 0 × 0.394 | flat decal, sits around y = −0.13 |
| `city/Decal_Only.glb` | 2.9 × 0 × 1.382 | flat decal, sits around y = −0.13 |
| `city/Decal_Slow.glb` | 2.939 × 0 × 1.405 | flat decal, sits around y = −0.13 |
| `city/Decal_Stop.glb` | 2.959 × 0 × 1.522 | flat decal, sits around y = −0.13 |
| `city/DoorFrame_Metal_Single.glb` | 2 × 3 × 0.2 |  |
| `city/DoorFrame_Trim.glb` | 2 × 3 × 0.226 |  |
| `city/DoorFrame_Wooden.glb` | 2.304 × 3 × 0.478 |  |
| `city/Door_1.glb` | 1 × 2.2 × 0.26 |  |
| `city/Door_2.glb` | 1 × 2.2 × 0.21 |  |
| `city/Door_3.glb` | 1 × 2.2 × 0.188 |  |
| `city/Entrance_Concrete_2x1.glb` | 2 × 1.007 × 1.003 |  |
| `city/Entrance_Concrete_2x2.glb` | 2 × 1.007 × 2.003 |  |
| `city/Floor_2x2.glb` | 2 × 0.1 × 2 |  |
| `city/Floor_4x4.glb` | 4 × 0.1 × 4 |  |
| `city/Floor_Inset.glb` | 2 × 0.1 × 1.333 |  |
| `city/Metal_Column_Bottom.glb` | 0.569 × 3 × 0.569 |  |
| `city/Metal_Column_Center.glb` | 0.498 × 3 × 0.498 |  |
| `city/Metal_Column_Small_Bottom.glb` | 0.284 × 3 × 0.285 |  |
| `city/Metal_Column_Small_Center.glb` | 0.249 × 3 × 0.249 |  |
| `city/Metal_Column_Small_Top.glb` | 0.322 × 2.996 × 0.322 |  |
| `city/Metal_Column_Top.glb` | 0.644 × 2.996 × 0.645 |  |
| `city/Metal_FirstFloor_Wall.glb` | 2 × 3 × 0.242 |  |
| `city/Metal_FirstFloor_Wall_1.glb` | 2 × 1 × 0.242 |  |
| `city/Metal_FirstFloor_Window.glb` | 2 × 3 × 0.259 |  |
| `city/Metal_FullWindow.glb` | 2 × 3 × 0.231 |  |
| `city/Metal_Plain_1.glb` | 2 × 1 × 0.2 |  |
| `city/Metal_Plain_3.glb` | 2 × 3 × 0.2 |  |
| `city/Metal_Window.glb` | 4 × 3.001 × 0.224 |  |
| `city/Metal_Window_Half.glb` | 2 × 3 × 0.229 |  |
| `city/Prop_ACUnit.glb` | 0.893 × 0.6 × 0.347 | street prop |
| `city/Prop_Bollard.glb` | 0.216 × 0.892 × 0.227 | street prop |
| `city/Prop_Drain.glb` | 0.585 × 0.04 × 0.585 | street prop |
| `city/Prop_ManholeCover.glb` | 0.925 × 0.033 × 0.925 | street prop |
| `city/Prop_Planter_Single.glb` | 2 × 0.6 × 2 | street prop |
| `city/Roof_2x2.glb` | 2 × 0 × 2 |  |
| `city/Roof_2x2_90Angle_Center.glb` | 2 × 0 × 1.6 |  |
| `city/Roof_2x2_90Angle_L.glb` | 2 × 0 × 2 |  |
| `city/Roof_2x2_90Angle_R.glb` | 2 × 0 × 2 |  |
| `city/Roof_4x4.glb` | 4 × 0 × 4 |  |
| `city/Roof_SlateCornice_Center.glb` | 2 × 3.2 × 2 |  |
| `city/Roof_SlateCornice_Corner.glb` | 2.023 × 3.214 × 2.035 |  |
| `city/Roof_SlateCornice_InnerCorner.glb` | 2 × 3.2 × 2 |  |
| `city/Roof_SlateCornice_Window_1.glb` | 2 × 3.2 × 2.119 |  |
| `city/Roof_Slate_Center.glb` | 2 × 3 × 2 |  |
| `city/Roof_Slate_Corner.glb` | 2.023 × 3.028 × 2.035 |  |
| `city/Roof_Slate_InnerCorner.glb` | 2 × 3 × 2 |  |
| `city/Roof_Slate_Window_1.glb` | 2 × 3 × 2.119 |  |
| `city/Sidewalk_Corner_Flat_3m.glb` | 3.01 × 0.15 × 3.01 | 3 m sidewalk tile; curb 0.15 m |
| `city/Sidewalk_Corner_Flat_3m_Stripe.glb` | 3.4 × 0 × 3.4 | flat decal, sits around y = −0.13; 3 m sidewalk tile; curb 0.15 m |
| `city/Sidewalk_Corner_Round_3m.glb` | 3.01 × 0.15 × 3.01 | 3 m sidewalk tile; curb 0.15 m |
| `city/Sidewalk_Corner_Round_3m_Stripe.glb` | 3.4 × 0 × 3.4 | flat decal, sits around y = −0.13; 3 m sidewalk tile; curb 0.15 m |
| `city/Sidewalk_NoCurb_3m.glb` | 3 × 0.15 × 3 | 3 m sidewalk tile; curb 0.15 m |
| `city/Sidewalk_Planter.glb` | 1.973 × 0.506 × 1.765 |  |
| `city/Sidewalk_Straight_3m.glb` | 3 × 0.15 × 3.01 | 3 m sidewalk tile; curb 0.15 m |
| `city/Sidewalk_Straight_3m_Stripe.glb` | 3 × 0 × 0.2 | flat decal, sits around y = −0.13; 3 m sidewalk tile; curb 0.15 m |
| `city/Stairs_Entrance_Concrete.glb` | 2 × 1.007 × 1.991 |  |
| `city/Stairs_Rails_Metal.glb` | 1.964 × 1.981 × 2.306 |  |
| `city/Stairs_Rails_Metal_Straight_1.glb` | 1.939 × 0.998 × 1 |  |
| `city/Stairs_Rails_Metal_Straight_2.glb` | 1.939 × 0.998 × 2 |  |
| `city/Street_2Lane.glb` | 6 × 0.15 × 12 | road piece |
| `city/Street_2Lane_noSidewalk.glb` | 6 × 0.002 × 6 | road piece |
| `city/Street_4Lane.glb` | 6 × 0.15 × 18 | road piece |
| `city/Street_4Lane_noSidewalk.glb` | 6 × 0.002 × 12 | road piece |
| `city/Street_4WayIntersection.glb` | 24.666 × 0.15 × 24.666 | road piece |
| `city/Street_Asphalt_6x6.glb` | 6 × 0 × 6 | road piece |
| `city/Street_Asphalt_9x9.glb` | 9 × 0 × 9 | road piece |
| `city/Street_Asphalt_Curve_2Lane.glb` | 10 × 0 × 10 | road piece |
| `city/Street_Asphalt_Curve_4Lane_Short.glb` | 16 × 0 × 16 | road piece |
| `city/Street_Curve_2Lane.glb` | 12 × 0.15 × 12 | road piece |
| `city/Street_Curve_2Lane_Curb.glb` | 12 × 0.15 × 12 | road piece |
| `city/Street_Curve_4LaneShort.glb` | 18 × 0.15 × 18 | road piece |
| `city/Street_Curve_4Lane_Short_Curb.glb` | 18 × 0.15 × 18 | road piece |
| `city/Street_TIntersection.glb` | 24.666 × 0.15 × 21.333 | road piece |
| `city/Trim_90Angle_TopCover.glb` | 2 × 0.02 × 0.7 |  |
| `city/Trim_Column_Bottom.glb` | 0.724 × 3 × 0.724 |  |
| `city/Trim_Column_Center.glb` | 0.672 × 3 × 0.672 |  |
| `city/Trim_Column_Top.glb` | 0.724 × 3 × 0.724 |  |
| `city/Trim_Corner.glb` | 2.048 × 3 × 2.048 |  |
| `city/Trim_FirstFloor_Wall.glb` | 2 × 3 × 0.248 |  |
| `city/Trim_FirstFloor_Window_001.glb` | 2 × 3.01 × 0.215 |  |
| `city/Trim_FirstFloor_Window_Columns.glb` | 2.147 × 2.337 × 0.092 |  |
| `city/Trim_Plain_3.glb` | 2 × 3 × 0.2 |  |
| `city/Trim_Wall_Guard.glb` | 2 × 0.644 × 0.118 |  |
| `city/Trim_Window.glb` | 2 × 3 × 0.24 |  |

## `home-interior/` — Ultimate House Interior Pack (123 models)

Full free pack, **flat colors** (no image textures). Official FBX was ~2× real-world size; a **0.5** scale is baked in so **1 unit = 1 m**. Interior doors are ~2.09 m tall. No animations.

| Path | W × H × D (m) | Notes |
|---|---|---|
| `home-interior/Bathroom_Bathtub.glb` | 0.804 × 0.63 × 1.95 |  |
| `home-interior/Bathroom_Mirror1.glb` | 0.324 × 0.465 × 0.051 |  |
| `home-interior/Bathroom_Mirror2.glb` | 0.269 × 0.387 × 0.019 |  |
| `home-interior/Bathroom_Shower1.glb` | 0.948 × 1.774 × 0.946 |  |
| `home-interior/Bathroom_Sink.glb` | 0.695 × 0.723 × 0.408 |  |
| `home-interior/Bathroom_Toilet.glb` | 0.598 × 0.95 × 0.846 |  |
| `home-interior/Bathroom_Toilet2.glb` | 0.556 × 0.504 × 0.77 |  |
| `home-interior/Bathroom_ToiletPaper.glb` | 0.15 × 0.172 × 0.087 |  |
| `home-interior/Bathroom_ToiletPaperPile.glb` | 0.167 × 0.187 × 0.175 |  |
| `home-interior/Bathroom_Towel.glb` | 0.592 × 0.327 × 0.081 |  |
| `home-interior/Bathroom_WashingMachine.glb` | 0.646 × 0.735 × 0.662 |  |
| `home-interior/Bed_Bunk.glb` | 1.084 × 1.515 × 1.999 | bed |
| `home-interior/Bed_King.glb` | 1.532 × 0.607 × 1.976 | bed |
| `home-interior/Bed_Single.glb` | 0.99 × 0.677 × 1.97 | bed |
| `home-interior/Bookshelf.glb` | 1.159 × 2.219 × 0.378 |  |
| `home-interior/Carpet_1.glb` | 1.066 × 0.018 × 1.547 |  |
| `home-interior/Carpet_2.glb` | 1.547 × 0.018 × 1.591 |  |
| `home-interior/Carpet_Round.glb` | 1.246 × 0.008 × 1.266 |  |
| `home-interior/Chair_1.glb` | 0.381 × 0.884 × 0.413 |  |
| `home-interior/Chair_2.glb` | 0.381 × 0.845 × 0.413 |  |
| `home-interior/Chair_3.glb` | 0.381 × 0.847 × 0.419 |  |
| `home-interior/Chair_4.glb` | 0.381 × 0.884 × 0.413 |  |
| `home-interior/Column_Round1.glb` | 0.7 × 0.886 × 0.736 |  |
| `home-interior/Column_Round2.glb` | 0.7 × 2 × 0.736 |  |
| `home-interior/Column_Round3.glb` | 0.7 × 2.715 × 0.736 |  |
| `home-interior/Column_SquareBig.glb` | 0.454 × 2.079 × 0.454 |  |
| `home-interior/Column_SquareSmall.glb` | 0.454 × 1.224 × 0.454 |  |
| `home-interior/Couch_L.glb` | 2.807 × 1.131 × 2.163 |  |
| `home-interior/Couch_Large1.glb` | 2.738 × 1.053 × 0.996 |  |
| `home-interior/Couch_Large2.glb` | 2.595 × 1.054 × 0.996 |  |
| `home-interior/Couch_Large3.glb` | 3.543 × 0.544 × 1.511 |  |
| `home-interior/Couch_Medium1.glb` | 2.344 × 0.955 × 1.102 |  |
| `home-interior/Couch_Medium2.glb` | 2.259 × 0.98 × 1 |  |
| `home-interior/Couch_Small1.glb` | 1.443 × 0.955 × 1.102 |  |
| `home-interior/Couch_Small2.glb` | 1.057 × 0.635 × 0.996 |  |
| `home-interior/Curtains_Double.glb` | 1.734 × 2.172 × 0.238 |  |
| `home-interior/Curtains_Single.glb` | 0.816 × 2.172 × 0.238 |  |
| `home-interior/Door_1.glb` | 0.868 × 2.094 × 0.21 | interior door ~2.09 m tall |
| `home-interior/Door_2.glb` | 0.87 × 2.099 × 0.211 | interior door ~2.09 m tall |
| `home-interior/Door_3.glb` | 0.868 × 2.094 × 0.208 | interior door ~2.09 m tall |
| `home-interior/Door_4.glb` | 0.87 × 2.099 × 0.211 | interior door ~2.09 m tall |
| `home-interior/Door_5.glb` | 0.87 × 2.099 × 0.211 | interior door ~2.09 m tall |
| `home-interior/Door_6.glb` | 0.87 × 2.099 × 0.211 | interior door ~2.09 m tall |
| `home-interior/Door_7.glb` | 0.87 × 2.099 × 0.211 | interior door ~2.09 m tall |
| `home-interior/Door_8.glb` | 0.87 × 2.099 × 0.221 | interior door ~2.09 m tall |
| `home-interior/Door_9.glb` | 0.87 × 2.099 × 0.211 | interior door ~2.09 m tall |
| `home-interior/Door_Double.glb` | 3.483 × 2.094 × 0.215 | interior door ~2.09 m tall |
| `home-interior/Drawer_1.glb` | 1.397 × 0.676 × 0.559 |  |
| `home-interior/Drawer_2.glb` | 2.018 × 0.652 × 0.559 |  |
| `home-interior/Drawer_3.glb` | 2.076 × 0.789 × 0.668 |  |
| `home-interior/Drawer_4.glb` | 1.397 × 1.035 × 0.559 |  |
| `home-interior/Drawer_5.glb` | 1.397 × 0.666 × 0.576 |  |
| `home-interior/Fireplace.glb` | 1.625 × 1.281 × 0.579 |  |
| `home-interior/Fork.glb` | 0.022 × 0.005 × 0.202 |  |
| `home-interior/Houseplant_1.glb` | 0.385 × 0.359 × 0.347 |  |
| `home-interior/Houseplant_2.glb` | 0.125 × 0.192 × 0.125 |  |
| `home-interior/Houseplant_3.glb` | 0.171 × 0.422 × 0.169 |  |
| `home-interior/Houseplant_4.glb` | 0.169 × 0.464 × 0.169 |  |
| `home-interior/Houseplant_5.glb` | 0.256 × 0.212 × 0.264 |  |
| `home-interior/Houseplant_6.glb` | 0.52 × 0.479 × 0.525 |  |
| `home-interior/Houseplant_7.glb` | 0.583 × 0.441 × 0.61 |  |
| `home-interior/Houseplant_8.glb` | 0.259 × 0.778 × 0.259 |  |
| `home-interior/Kitchen_1Drawers.glb` | 0.505 × 0.807 × 0.56 | kitchen module |
| `home-interior/Kitchen_2Drawers.glb` | 0.505 × 0.812 × 0.56 | kitchen module |
| `home-interior/Kitchen_3Drawers.glb` | 0.505 × 0.812 × 0.56 | kitchen module |
| `home-interior/Kitchen_Cabinet1.glb` | 0.505 × 0.784 × 0.536 | kitchen module |
| `home-interior/Kitchen_Cabinet2.glb` | 0.505 × 0.784 × 0.536 | kitchen module |
| `home-interior/Kitchen_CabinetSmall.glb` | 0.431 × 0.474 × 0.536 | kitchen module |
| `home-interior/Kitchen_Fridge.glb` | 0.649 × 1.654 × 0.651 | kitchen module |
| `home-interior/Kitchen_Oven.glb` | 0.505 × 0.809 × 0.56 | kitchen module |
| `home-interior/Kitchen_Oven_Large.glb` | 0.586 × 0.796 × 0.535 | kitchen module |
| `home-interior/Kitchen_Sink.glb` | 0.505 × 0.962 × 0.56 | kitchen module |
| `home-interior/Knife.glb` | 0.017 × 0.004 × 0.21 |  |
| `home-interior/Light_Ceiling1.glb` | 0.22 × 0.411 × 0.218 |  |
| `home-interior/Light_Ceiling2.glb` | 0.18 × 0.506 × 0.179 |  |
| `home-interior/Light_Ceiling3.glb` | 0.269 × 0.339 × 0.269 |  |
| `home-interior/Light_Ceiling4.glb` | 0.388 × 0.648 × 0.388 |  |
| `home-interior/Light_Ceiling5.glb` | 0.266 × 0.068 × 0.279 |  |
| `home-interior/Light_Ceiling6.glb` | 0.266 × 0.064 × 0.279 |  |
| `home-interior/Light_CeilingSingle.glb` | 0.132 × 0.239 × 0.139 |  |
| `home-interior/Light_Chandelier.glb` | 0.407 × 0.259 × 0.407 |  |
| `home-interior/Light_Cube.glb` | 0.282 × 0.518 × 0.282 |  |
| `home-interior/Light_Cube2.glb` | 0.277 × 0.461 × 0.32 |  |
| `home-interior/Light_Desk.glb` | 0.126 × 0.287 × 0.227 |  |
| `home-interior/Light_Floor1.glb` | 0.14 × 0.802 × 0.148 |  |
| `home-interior/Light_Floor2.glb` | 0.157 × 0.378 × 0.165 |  |
| `home-interior/Light_Floor3.glb` | 0.2 × 0.447 × 0.21 |  |
| `home-interior/Light_Floor4.glb` | 0.175 × 0.382 × 0.175 |  |
| `home-interior/Light_Icosahedron.glb` | 0.251 × 0.44 × 0.24 |  |
| `home-interior/Light_Icosahedron2.glb` | 0.813 × 0.44 × 0.251 |  |
| `home-interior/Light_Small.glb` | 0.078 × 0.053 × 0.082 |  |
| `home-interior/Light_Stand1.glb` | 0.387 × 1.497 × 0.407 |  |
| `home-interior/Light_Stand2.glb` | 0.339 × 1.472 × 0.339 |  |
| `home-interior/NightStand_1.glb` | 0.476 × 0.412 × 0.476 |  |
| `home-interior/NightStand_2.glb` | 0.476 × 0.473 × 0.476 |  |
| `home-interior/NightStand_3.glb` | 0.476 × 0.413 × 0.476 |  |
| `home-interior/Plate_1.glb` | 0.187 × 0.016 × 0.196 |  |
| `home-interior/Plate_2.glb` | 0.176 × 0.013 × 0.176 |  |
| `home-interior/Plate_3.glb` | 0.187 × 0.017 × 0.196 |  |
| `home-interior/Shelf_1.glb` | 0.354 × 1.583 × 0.326 |  |
| `home-interior/Shelf_2.glb` | 0.56 × 2.219 × 0.378 |  |
| `home-interior/Shelf_Large.glb` | 1.69 × 2.219 × 0.378 |  |
| `home-interior/Shelf_Small1.glb` | 0.972 × 0.289 × 0.275 |  |
| `home-interior/Shelf_Small2.glb` | 0.52 × 0.195 × 0.275 |  |
| `home-interior/Shelf_Small3.glb` | 0.52 × 0.195 × 0.275 |  |
| `home-interior/Spoon.glb` | 0.042 × 0.009 × 0.203 |  |
| `home-interior/Stool.glb` | 0.338 × 0.686 × 0.355 |  |
| `home-interior/Table_RoundLarge.glb` | 1.857 × 0.561 × 0.971 |  |
| `home-interior/Table_RoundSmall.glb` | 0.971 × 0.574 × 0.971 |  |
| `home-interior/Table_RoundSmall2.glb` | 0.971 × 0.604 × 0.971 |  |
| `home-interior/Trashcan_Cylindric.glb` | 0.377 × 0.537 × 0.377 |  |
| `home-interior/Trashcan_Green.glb` | 0.609 × 1.106 × 0.796 |  |
| `home-interior/Trashcan_Large.glb` | 0.612 × 0.923 × 0.612 |  |
| `home-interior/Trashcan_Small1.glb` | 0.252 × 0.356 × 0.153 |  |
| `home-interior/Trashcan_Small2.glb` | 0.232 × 0.28 × 0.214 |  |
| `home-interior/Window_Large1.glb` | 0.916 × 0.849 × 0.071 |  |
| `home-interior/Window_Large2.glb` | 0.916 × 0.849 × 0.071 |  |
| `home-interior/Window_Round1.glb` | 0.453 × 0.775 × 0.056 |  |
| `home-interior/Window_Round2.glb` | 0.453 × 0.775 × 0.056 |  |
| `home-interior/Window_Round3.glb` | 0.453 × 0.775 × 0.056 |  |
| `home-interior/Window_Small1.glb` | 0.464 × 0.619 × 0.071 |  |
| `home-interior/Window_Small2.glb` | 0.464 × 0.619 × 0.071 |  |
| `home-interior/Window_Small3.glb` | 0.464 × 0.619 × 0.071 |  |

## `nature/` — Stylized Nature MegaKit, **retro** (68 models)

The **256 px / NEAREST / WebP** Standard (free) nature pack (68 of 116 models), not the full-res set. Geometry is unchanged. Pack scale kept: pebbles ~0.1 m, grass ~1–2 m, common / pine trees ~7–10 m, twisted trees ~16–19 m. No animations.

| Path | W × H × D (m) | Notes |
|---|---|---|
| `nature/Bush_Common.glb` | 1.915 × 1.582 × 1.965 | scatter / instancing |
| `nature/Bush_Common_Flowers.glb` | 1.915 × 1.582 × 1.965 | scatter / instancing |
| `nature/Clover_1.glb` | 0.796 × 1.145 × 0.764 | scatter / instancing |
| `nature/Clover_2.glb` | 0.851 × 1.264 × 0.837 | scatter / instancing |
| `nature/CommonTree_1.glb` | 4.311 × 7.265 × 4.578 | tree |
| `nature/CommonTree_2.glb` | 4.464 × 7.643 × 4.276 | tree |
| `nature/CommonTree_3.glb` | 4.063 × 9.425 × 4.241 | tree |
| `nature/CommonTree_4.glb` | 3.825 × 9.438 × 3.755 | tree |
| `nature/CommonTree_5.glb` | 3.671 × 7.006 × 4.22 | tree |
| `nature/DeadTree_1.glb` | 6.149 × 9.495 × 5.749 | tree |
| `nature/DeadTree_2.glb` | 6.73 × 11.488 × 6.378 | tree |
| `nature/DeadTree_3.glb` | 6.388 × 13.28 × 6.43 | tree |
| `nature/DeadTree_4.glb` | 7.961 × 12.771 × 7.732 | tree |
| `nature/DeadTree_5.glb` | 8.356 × 16.437 × 8.413 | tree |
| `nature/Fern_1.glb` | 2.827 × 0.84 × 2.652 | scatter / instancing |
| `nature/Flower_3_Group.glb` | 1.488 × 2.055 × 1.591 | scatter / instancing |
| `nature/Flower_3_Single.glb` | 0.907 × 2.068 × 0.877 | scatter / instancing |
| `nature/Flower_4_Group.glb` | 1.78 × 2.487 × 1.367 | scatter / instancing |
| `nature/Flower_4_Single.glb` | 1.072 × 2.419 × 0.773 | scatter / instancing |
| `nature/Grass_Common_Short.glb` | 0.639 × 1.334 × 0.737 | scatter / instancing |
| `nature/Grass_Common_Tall.glb` | 0.895 × 1.873 × 0.993 | scatter / instancing |
| `nature/Grass_Wispy_Short.glb` | 1.322 × 1.072 × 1.21 | scatter / instancing |
| `nature/Grass_Wispy_Tall.glb` | 1.54 × 1.672 × 1.594 | scatter / instancing |
| `nature/Mushroom_Common.glb` | 0.564 × 0.464 × 0.779 | scatter / instancing |
| `nature/Mushroom_Laetiporus.glb` | 1.366 × 0.767 × 1.103 | scatter / instancing |
| `nature/Pebble_Round_1.glb` | 0.5 × 0.096 × 0.367 | ground scatter |
| `nature/Pebble_Round_2.glb` | 0.45 × 0.094 × 0.411 | ground scatter |
| `nature/Pebble_Round_3.glb` | 0.45 × 0.099 × 0.485 | ground scatter |
| `nature/Pebble_Round_4.glb` | 0.406 × 0.099 × 0.452 | ground scatter |
| `nature/Pebble_Round_5.glb` | 0.419 × 0.101 × 0.346 | ground scatter |
| `nature/Pebble_Square_1.glb` | 0.435 × 0.13 × 0.44 | ground scatter |
| `nature/Pebble_Square_2.glb` | 0.391 × 0.14 × 0.28 | ground scatter |
| `nature/Pebble_Square_3.glb` | 0.373 × 0.159 × 0.319 | ground scatter |
| `nature/Pebble_Square_4.glb` | 0.34 × 0.168 × 0.291 | ground scatter |
| `nature/Pebble_Square_5.glb` | 0.352 × 0.152 × 0.45 | ground scatter |
| `nature/Pebble_Square_6.glb` | 0.462 × 0.138 × 0.263 | ground scatter |
| `nature/Petal_1.glb` | 0.46 × 0.244 × 0.455 | scatter / instancing |
| `nature/Petal_2.glb` | 0.673 × 0.236 × 0.631 | scatter / instancing |
| `nature/Petal_3.glb` | 0.62 × 0.19 × 0.606 | scatter / instancing |
| `nature/Petal_4.glb` | 0.329 × 0.252 × 0.244 | scatter / instancing |
| `nature/Petal_5.glb` | 0.834 × 0.289 × 0.795 | scatter / instancing |
| `nature/Pine_1.glb` | 4.945 × 7.317 × 4.538 | tree |
| `nature/Pine_2.glb` | 5.728 × 7.376 × 5.221 | tree |
| `nature/Pine_3.glb` | 3.611 × 7.392 × 3.996 | tree |
| `nature/Pine_4.glb` | 5.802 × 10.236 × 5.371 | tree |
| `nature/Pine_5.glb` | 6.42 × 8.724 × 6.222 | tree |
| `nature/Plant_1.glb` | 1.273 × 1.014 × 1.386 | scatter / instancing |
| `nature/Plant_1_Big.glb` | 1.806 × 2.348 × 1.954 | scatter / instancing |
| `nature/Plant_7.glb` | 1.048 × 0.249 × 0.962 | scatter / instancing |
| `nature/Plant_7_Big.glb` | 1.311 × 0.253 × 1.362 | scatter / instancing |
| `nature/RockPath_Round_Small_1.glb` | 1.056 × 0.113 × 1.476 | ground scatter |
| `nature/RockPath_Round_Small_2.glb` | 1.139 × 0.105 × 1.354 | ground scatter |
| `nature/RockPath_Round_Small_3.glb` | 1.179 × 0.109 × 1.29 | ground scatter |
| `nature/RockPath_Round_Thin.glb` | 1.457 × 0.11 × 2.089 | ground scatter |
| `nature/RockPath_Round_Wide.glb` | 2.111 × 0.113 × 2.129 | ground scatter |
| `nature/RockPath_Square_Small_1.glb` | 1.019 × 0.15 × 0.974 | ground scatter |
| `nature/RockPath_Square_Small_2.glb` | 0.993 × 0.149 × 0.966 | ground scatter |
| `nature/RockPath_Square_Small_3.glb` | 0.836 × 0.174 × 1.076 | ground scatter |
| `nature/RockPath_Square_Thin.glb` | 1.56 × 0.176 × 1.987 | ground scatter |
| `nature/RockPath_Square_Wide.glb` | 2.052 × 0.176 × 1.987 | ground scatter |
| `nature/Rock_Medium_1.glb` | 3.225 × 2.26 × 2.989 | ground scatter |
| `nature/Rock_Medium_2.glb` | 3.049 × 1.899 × 2.479 | ground scatter |
| `nature/Rock_Medium_3.glb` | 3.42 × 2.316 × 3.476 | ground scatter |
| `nature/TwistedTree_1.glb` | 13.516 × 16.726 × 11.549 | tree |
| `nature/TwistedTree_2.glb` | 10.563 × 18.949 × 9.203 | tree |
| `nature/TwistedTree_3.glb` | 11.357 × 16.073 × 11.506 | tree |
| `nature/TwistedTree_4.glb` | 10.381 × 18.738 × 11.293 | tree |
| `nature/TwistedTree_5.glb` | 9.495 × 15.662 × 9.387 | tree |

## Scene recipes

### Modular city

- **Walls:** snap `city/Brick_Plain_1.glb` (2 × 1 × 0.2), `Brick_Plain_3.glb` / `Brick_Plain_3_noWear.glb` (2 × 3 × 0.2), and `Brick_Plain_4.glb` (2 × 4 × 0.2) on a **2 m** grid along X. Pieces are 0.2 m thick and generally sit with the back face toward z = 0 (z from −0.2 to 0, X centered −1 to +1). Use matching `Brick_90Angle_*`, `Brick_*Trim*`, `Brick_Window_*`, and `Cornice_*` / `Trim_*` / `Metal_*` / `Roof_*` for corners, openings, and rooflines.
- **Sidewalks:** `city/Sidewalk_Straight_3m.glb` and the corner / no-curb variants are **3 m** tiles, curb height 0.15 m (top at y = 0, curb bottom at y = −0.15). Stripes are flat decals at y ≈ −0.13.
- **Streets:** e.g. `Street_2Lane.glb` is 6 × 0.15 × 12, `Street_4Lane.glb` is 6 × 0.15 × 18, `Street_4WayIntersection.glb` is ~24.7 × 0.15 × 24.7. Lay **decals** (`Decal_Stop`, `Decal_Crosswalk`, lane arrows, etc.) on the asphalt at **y ≈ −0.13**; do not stand them up.
- **Props:** `Prop_Bollard` is ~0.89 m tall; planters, drains, manholes, and AC units sit on the sidewalk / roof. Or drop in a complete `Building_Small_1` (~17 m), `Building_Medium_2_001` (~25 m), or `Building_Large_2` (~28 m).

### Scattering nature

- Put tree bases near y = 0 (roots may dip slightly below). Typical heights: `CommonTree_*` / `Pine_*` ~7–10 m, `DeadTree_*` ~9–16 m, `TwistedTree_*` ~16–19 m.
- Scatter `Grass_*`, `Flower_*`, `Bush_*`, `Clover_*`, `Fern_*`, `Plant_*`, `Mushroom_*`, and `Petal_*` with random yaw and a small scale jitter (e.g. 0.85–1.15). For many copies, use `InstancedMesh` (static, unskinned, shared geometry) or clone the scene and share materials. Do not use `SkeletonUtils` here.
- Fill ground with `Pebble_*`, `Rock_Medium_*`, and `RockPath_*` (pebbles ~0.09–0.17 m tall). These are individual models, not a tiled material.

### Furnishing a room

- Openings: `home-interior/Door_1.glb` … `Door_9.glb` are ~0.87 × 2.09 × 0.21; `Door_Double.glb` is ~1.74 m wide. `Window_*` are wall-thin (~0.06–0.07 m). Curtains are ~2.17 m tall.
- Sleeping: `Bed_King.glb` ~1.53 × 0.61 × 1.98, `Bed_Single.glb` ~0.99 × 0.68 × 1.97, `Bed_Bunk.glb` ~1.52 m tall. Pair with `NightStand_1`–`3` (~0.41–0.47 m tall).
- Living: `Chair_1`–`4` ~0.84–0.88 m tall, `Couch_*` (~1 m tall, large ~2.74 m wide), `Table_RoundLarge.glb` ~1.86 × 0.56 × 0.97, `Bookshelf.glb` ~2.22 m tall, `Fireplace.glb`, `Houseplant_1`–`8`, `Light_*`.
- Kitchen / bath: `Kitchen_*` base cabinets ~0.78–0.81 m, `Kitchen_Fridge.glb` ~1.65 m; bathroom tub, shower (~1.77 m), sink, toilets, washer. Sit furniture on y = 0; keep a ~0.8–0.9 m walkway. Standing characters in this catalog are 1.80 m and will fit these doorways (posed waving figures are taller because of a raised arm).

A machine-readable copy of every model (path, folder, `size_m` as `[w, h, d]`, `animations`) is in `models.json` next to this file.
