"""Frame driver: build scene -> rasterize (C) -> caption overlay -> PNG.

Usage: python build_frames.py --out frames --start 0 --end 300 --jobs 2
       python build_frames.py --stills 0,45,90 --out preview
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutil import lerp, clamp01, ease_in_out_cubic
import rig
import shots
import world
import overlay
from mesh import merge
from scenebin import Scene

W, H = 1080, 1920
FPS = 30
DURATION = 10.0
RASTER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "raster")

WORLD = None
CAPTIONS = None


def init_static():
    global WORLD, CAPTIONS
    if WORLD is not None:
        return
    st = world.build_static()
    scene_m = st["scenery"]
    glow_m = st["glow"]
    mirror_scene = scene_m.copy().mirror_y()
    mirror_glow = glow_m.copy().mirror_y()
    mirror_holo = st["holo"].copy().mirror_y()
    WORLD = dict(
        floor=st["floor"],
        refl_base=st["refl_base"],
        scenery=scene_m,
        glow=glow_m,
        holo=st["holo"],
        sky=st["sky"],
        mirror=merge([mirror_scene, mirror_glow, mirror_holo]),
    )
    CAPTIONS = overlay.build_captions(shots.CAPTIONS)


def build_scene(t):
    eye, target, fov = shots.camera(t)
    sc = Scene(W, H, 2)
    sc.eye = np.asarray(eye, dtype=np.float64)
    sc.target = np.asarray(target, dtype=np.float64)
    sc.fov = fov

    # shot-dependent grade keeps every cut visually distinct
    shot = shots.shot_at(t)
    rim = {"S1_hook": (0.28, 0.92, 1.0),
           "S2_exchange": (1.0, 0.62, 0.22),
           "S3_orbit": (0.35, 0.95, 1.0),
           "S4_hero": (1.0, 0.35, 0.85),
           "S5_loop": (0.30, 0.95, 1.0)}[shot]
    rim_power = {"S1_hook": 3.0, "S2_exchange": 2.2, "S3_orbit": 2.6,
                 "S4_hero": 3.4, "S5_loop": 2.8}[shot]
    pulse = 0.75 + 0.25 * np.sin(t * 2.4)
    key_power = {"S1_hook": 2.5, "S2_exchange": 2.7, "S3_orbit": 2.3,
                 "S4_hero": 2.8, "S5_loop": 2.6}[shot]

    sc.light("dir", dir=(-0.55, 0.82, -0.78), color=(1.0, 0.87, 0.70),
             intensity=key_power, shadow=1.0)
    sc.light("dir", dir=(0.86, 0.30, -0.42), color=(0.42, 0.60, 1.0), intensity=0.60)
    sc.light("dir", dir=(0.10, 0.50, 1.00), color=rim, intensity=rim_power * pulse)
    sc.light("point", dir=(0.9, 2.35, 1.5), color=(0.35, 0.95, 1.0),
             intensity=1.9, radius=4.6)
    sc.light("point", dir=(-2.3, 1.5, 2.4), color=(1.0, 0.30, 0.65),
             intensity=1.5, radius=4.0)

    sc.sky = (0.026, 0.040, 0.078)
    sc.fog_density = 0.0145
    sc.fog_color = (0.020, 0.030, 0.062)
    sc.exposure = 1.18
    sc.bloom = 0.40
    sc.vignette = 0.30
    sc.grain = 0.0055

    # ---- dynamic characters / props
    blue = rig.build(shots.blue_pose(t), "blue")
    orange = rig.build(shots.orange_pose(t), "orange")
    dyn = [blue, orange]
    ring = world.impact_ring(t, 0.72, (shots.X_BLUE + 0.08, 0.0, shots.Z_BLUE - 0.44))
    if ring is not None:
        dyn.append(ring)
    orb = shots.orb_state(t)
    if orb is not None:
        pos, energy = orb
        dyn.append(world.energy_orb(t, pos, energy))
        dyn.append(world.sparks(t, pos, count=8, seed=13, spread=0.30))
    dyn.append(world.drones(t))
    dyn_all = merge(dyn)

    # ---- batches: reflection -> floor (alpha) -> opaque scene -> particles
    sc.add(WORLD["mirror"], mode="opaque", order=0)
    dyn_mirror = dyn_all.copy().mirror_y()
    sc.add(dyn_mirror, mode="opaque", order=0)
    sc.add(WORLD["refl_base"], mode="alpha", alpha=0.55, order=1)
    sc.add(WORLD["floor"], mode="alpha", alpha=0.80, order=2)
    sc.add(WORLD["scenery"], order=3)
    sc.add(WORLD["sky"], order=3)
    sc.add(WORLD["glow"], order=3)
    sc.add(dyn_all, order=3)
    sc.add(world.particles(t, sc.eye), mode="additive", order=4)
    return sc


def render_frame(index, out_dir, tmp_dir):
    t = index / float(FPS)
    init_static()
    sc = build_scene(t)
    bin_path = os.path.join(tmp_dir, "s%04d.bin" % index)
    raw_path = os.path.join(tmp_dir, "s%04d.raw" % index)
    sc.write(bin_path)
    r = subprocess.run([RASTER, bin_path, raw_path], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("raster failed frame %d: %s" % (index, r.stderr[-800:]))
    with open(raw_path, "rb") as f:
        data = f.read()
    img = Image.frombytes("RGB", (W, H), data)
    overlay.apply_captions(img, t, CAPTIONS)
    out = os.path.join(out_dir, "f%04d.png" % index)
    img.save(out, compress_level=3)
    for p in (bin_path, raw_path):
        try:
            os.remove(p)
        except OSError:
            pass
    return index


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="frames")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=300)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--stills", default="")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.jobs > 1:
        os.environ.setdefault("OMP_NUM_THREADS", "1")
    tmp_dir = tempfile.mkdtemp(prefix="s3d_")
    indices = ([int(x) for x in args.stills.split(",")] if args.stills
               else list(range(args.start, args.end)))
    init_static()
    t0 = time.time()
    if args.jobs <= 1:
        for i in indices:
            render_frame(i, args.out, tmp_dir)
            print("frame %d done  (%.1fs elapsed)" % (i, time.time() - t0), flush=True)
    else:
        import multiprocessing as mp
        with mp.Pool(args.jobs) as pool:
            for k, i in enumerate(pool.imap_unordered(
                    _worker, [(i, args.out, tmp_dir) for i in indices])):
                if k % 10 == 0 or k == len(indices) - 1:
                    el = time.time() - t0
                    print("frames %d/%d  %.1fs elapsed  (%.2f s/frame)"
                          % (k + 1, len(indices), el, el / (k + 1)), flush=True)
    print("TOTAL_TIME_S=%.2f" % (time.time() - t0))


def _g(*a):
    return a


def _worker(args):
    i, out_dir, tmp_dir = args
    return render_frame(i, out_dir, tmp_dir)


if __name__ == "__main__":
    main()
