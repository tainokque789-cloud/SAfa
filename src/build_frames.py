"""Frame driver v2: cena -> rasterizador C -> legenda -> PNG.

Uso:
  python src/build_frames.py --out frames --start 0 --end 300 --jobs 2
  python src/build_frames.py --stills 0,66,144,228 --out preview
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

import rig
import shots
import world
import overlay
from mesh import merge
from scenebin import Scene

W, H = 1080, 1920
FPS = 30
SS = 2                      # 2 amostras rotacionadas por pixel (AA real, 1.3 s/frame)
RASTER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "raster")

STATIC = None
CAPTIONS = None


def init_static():
    """Constrói o cenário fixo UMA vez por processo (copas ficam no dinâmico)."""
    global STATIC, CAPTIONS
    if STATIC is not None:
        return
    base, props = world.build_static()
    STATIC = dict(sky=world.sky_dome(), base=base, props=props)
    CAPTIONS = overlay.build_captions(shots.CAPTIONS)


def build_scene(t):
    eye, target, fov = shots.camera(t)
    sc = Scene(W, H, SS)
    sc.eye = np.asarray(eye, dtype=np.float64)
    sc.target = np.asarray(target, dtype=np.float64)
    sc.fov = fov

    # ---- luz de golden hour: key quente lateral, fill frio, rim sutil
    sc.light("dir", dir=(-0.78, 0.44, 0.45), color=(1.000, 0.828, 0.640),
             intensity=1.46, shadow=1.0)
    sc.light("dir", dir=(0.56, 0.62, -0.36), color=(0.596, 0.729, 0.886),
             intensity=0.22)
    sc.light("dir", dir=(0.10, 0.24, 1.00), color=(1.000, 0.930, 0.870),
             intensity=0.15)

    sc.sky = (0.152, 0.185, 0.250)
    sc.exposure = 0.88
    sc.bloom = 0.14
    sc.vignette = 0.20
    sc.grain = 0.0045
    sc.fog_density = 0.0068
    sc.fog_color = (0.815, 0.760, 0.680)
    sc.shadow_center = (0.0, 1.0, 0.7)
    sc.shadow_half = 7.2
    sc.shadow_bias = 0.0018
    sc.shadow_strength = 0.82

    # ---- cenário
    sc.add(STATIC["sky"], mode="additive", order=0)   # céu não entra no shadow map
    for m in STATIC["base"]:
        sc.add(m, mode="nocast", order=1)
    for m in STATIC["props"]:
        sc.add(m, order=1)
    for m in world.build_dynamic(t):
        sc.add(m, order=1)

    # ---- personagens (trilhas independentes) + sombra de contato
    pl = shots.lucas_pose(t)
    pb = shots.bia_pose(t)
    sc.add(rig.build(pl, "lucas"), order=3)
    sc.add(rig.build(pb, "bia"), order=3)
    sc.add(rig.contact_shadow(pl, None), order=2)
    sc.add(rig.contact_shadow(pb, None), order=2)
    return sc


def render_frame(index, out_dir, tmp_dir):
    t = index / float(FPS)
    init_static()
    sc = build_scene(t)
    bin_path = os.path.join(tmp_dir, "s%04d_%d.bin" % (index, os.getpid()))
    raw_path = os.path.join(tmp_dir, "s%04d_%d.raw" % (index, os.getpid()))
    sc.write(bin_path)
    r = subprocess.run([RASTER, bin_path, raw_path], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("raster falhou no frame %d: %s" % (index, r.stderr[-800:]))
    with open(raw_path, "rb") as f:
        data = f.read()
    img = Image.frombytes("RGB", (W, H), data)
    overlay.apply_captions(img, t, CAPTIONS)
    out = os.path.join(out_dir, "f%04d.png" % index)
    img.save(out, compress_level=2)
    for p in (bin_path, raw_path):
        try:
            os.remove(p)
        except OSError:
            pass
    return index


def _worker(args):
    i, out_dir, tmp_dir = args
    return render_frame(i, out_dir, tmp_dir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="frames")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=300)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--stills", default="")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix="s3d2_")
    indices = ([int(x) for x in args.stills.split(",")] if args.stills
               else list(range(args.start, args.end)))
    init_static()
    t0 = time.time()
    if args.jobs <= 1:
        for i in indices:
            render_frame(i, args.out, tmp_dir)
            el = time.time() - t0
            print("frame %d ok  %.1fs  (%.2f s/frame)" % (i, el, el / (indices.index(i) + 1)),
                  flush=True)
    else:
        import multiprocessing as mp
        with mp.Pool(args.jobs) as pool:
            for k, i in enumerate(pool.imap_unordered(
                    _worker, [(i, args.out, tmp_dir) for i in indices])):
                if k % 20 == 0 or k == len(indices) - 1:
                    el = time.time() - t0
                    print("frames %d/%d  %.1fs  (%.2f s/frame)"
                          % (k + 1, len(indices), el, el / (k + 1)), flush=True)
    print("TOTAL_TIME_S=%.2f" % (time.time() - t0))


if __name__ == "__main__":
    main()
