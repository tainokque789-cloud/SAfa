"""Frame driver v3: cena real (kit CC0) -> rasterizador C -> legenda -> PNG.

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

import body
import face
import overlay
import shots3
import world3
from mesh import merge
from scenebin import Scene

W, H = 1080, 1920
FPS = 30
SS = 2                      # 2 amostras rotacionadas por pixel (AA real, 1.3 s/frame)
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RASTER = os.path.join(ROOT, "tools", "raster")

STATIC = None
CAPTIONS = None


FACE_RAW = os.path.join(ROOT, "assets", "face_atlas.raw")


def init_static():
    """Cenario fixo uma vez por processo + textura do atlas de rosto em disco."""
    global STATIC, CAPTIONS
    if STATIC is not None:
        return
    base, props = world3.build_static()
    STATIC = dict(sky=world3.sky_dome(), base=base, props=props)
    if not os.path.exists(FACE_RAW):
        face.dump_raw(FACE_RAW)
    CAPTIONS = overlay.build_captions(shots3.CAPTIONS)


CHAR_ORDER = ("pants", "top", "skin", "shoes", "hair")


def build_scene(t):
    eye, target, fov = shots3.camera(t)
    sc = Scene(W, H, SS)
    sc.eye = np.asarray(eye, dtype=np.float64)
    sc.target = np.asarray(target, dtype=np.float64)
    sc.fov = fov
    sc.texture_path = FACE_RAW

    # ---- golden hour: key quente lateral + fill frio (receita calibrada no v3)
    sc.light("dir", dir=world3.SUN_DIR, color=(1.000, 0.860, 0.700),
             intensity=1.45, shadow=1.0)
    sc.light("dir", dir=(0.50, 0.30, -0.55), color=(0.550, 0.680, 0.850),
             intensity=0.30)
    sc.sky = (0.200, 0.240, 0.320)
    sc.exposure = 0.92
    sc.bloom = 0.10
    sc.vignette = 0.18
    sc.grain = 0.0040
    sc.fog_density = 0.0040
    sc.fog_color = (0.800, 0.740, 0.660)
    sc.shadow_center = (0.0, 1.0, -1.0)
    sc.shadow_half = 11.0
    sc.shadow_bias = 0.0018
    sc.shadow_strength = 0.82

    # ---- cenario (chao e predios nao entram no shadow map: so props + gente)
    sc.add(STATIC["sky"], mode="additive", order=0)
    sc.add(STATIC["base"], mode="nocast", order=1, cull=False)
    sc.add(STATIC["props"], mode="opaque", order=1, cull=False)

    # ---- personagens: corpo continuo (5 partes) + decal do rosto do atlas
    pl, pb, el, eb = shots3.poses(t)
    for ch, pose, expr in (("lucas", pl, el), ("bia", pb, eb)):
        parts = body.posed(ch, pose)
        for k in CHAR_ORDER:
            sc.add(parts[k], mode="opaque", order=3)
        decal = body.face_patch(pose, expr)
        sc.add(decal, mode="decal", order=4, tex=True, cull=False)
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
