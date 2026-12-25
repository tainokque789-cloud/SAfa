"""Frame renderer: scene(t) -> PNG frames.

Usage:
  python render.py --scale 0.25 --frames 0,45,270,449 --out-dir /tmp/preview
  python render.py --start 0 --end 150 [--workers 2]
Frames default to /tmp/frames (kept out of the repo snapshot).
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import constants as C
import renderer as R
import scene as S

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def make_caption_layer(w, h, t):
    """Returns PIL RGBA layer with TikTok-style caption (yellow, black outline)."""
    for (t0, t1, text) in S.CAPTIONS:
        if t0 <= t <= t1:
            break
    else:
        return None
    pop_in = 0.22
    pop_out = 0.16
    if t < t0 + pop_in:
        s = S.ease_out_back((t - t0) / pop_in, 2.2)
    elif t > t1 - pop_out:
        s = max(0.01, 1 - (t - (t1 - pop_out)) / pop_out)
        s = s * s
    else:
        s = 1.0 + 0.015 * np.sin((t - t0) * 9)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    max_w = int(w * 0.80)
    size = int(h * 0.052)
    font = ImageFont.truetype(FONT_PATH, size)
    while size > 10:
        tw = draw.textlength(text, font=font)
        if tw <= max_w:
            break
        size -= 2
        font = ImageFont.truetype(FONT_PATH, size)
    tw = draw.textlength(text, font=font)
    asc, desc = font.getmetrics()
    th = asc + desc
    cx, cy = w * 0.42, h * 0.755
    # rotation -2.5 deg: draw on temp then rotate/paste
    tmp = Image.new("RGBA", (int(tw + size), int(th + size * 0.7)), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(tmp)
    d2.text((size // 2, size // 4), text, font=font, fill=(255, 214, 40, 255),
            stroke_width=max(2, size // 9), stroke_fill=(15, 10, 5, 255))
    tmp = tmp.resize((max(1, int(tmp.width * s)), max(1, int(tmp.height * s))), Image.LANCZOS)
    tmp = tmp.rotate(-2.5, expand=True, resample=Image.BICUBIC)
    layer.alpha_composite(tmp, (int(cx - tmp.width / 2), int(cy - tmp.height / 2)))
    return layer


class FrameEngine:
    def __init__(self, width, height):
        self.M = S.build_materials()
        S.init_confetti(self.M)
        self.static, self.anchors = S.build_static(self.M)
        self.char = S.build_character(self.M)
        self.renderer = R.Renderer(
            width, height, fov_deg=C.FOV_DEG, near=C.NEAR, far=C.FAR,
            fog_color=C.PALETTE['fog'], fog_density=0.021,
            sky_top=C.PALETTE['sky_top'], sky_mid=C.PALETTE['sky_mid'], sky_bot=C.PALETTE['sky_bot'],
            sun_dir=(-0.52, 0.60, 0.42), sun_color=C.PALETTE['sun'],
            exposure=1.02, gamma=1.0 / 2.2, shadow_size=1024, shadow_half=8.0, vignette=0.15)
        # 3-point lighting (three.js-style intensities, key warm)
        self.renderer.lights = [
            R.Light((-0.52, 0.72, 0.46), (255, 214, 170), 2.9, shadow=True),          # key
            R.Light((0.62, 0.30, 0.72), (165, 190, 255), 0.85, wrap=0.35),             # fill ~29%
            R.Light((0.35, 0.55, -0.76), (255, 150, 80), 2.4, is_rim=True),            # rim
        ]

    def render_frame(self, idx):
        t = idx / C.FPS
        eye, target = S.camera_pose(t)
        self.renderer.set_camera(eye, target)
        S.pose_character(self.char, self.M, t)
        self.M['crystal_hero'].emissive_pulse = 0.55 * S.crystal_pulse(t)
        char_objs = []
        self.char['all'].evaluate(R.mat_identity(), char_objs)
        dyn_opaque, trans = S.build_dynamic(self.M, self.anchors, self.renderer.right, self.renderer.upv, t)
        opaque = self.static + char_objs + dyn_opaque
        casters = [(m, mm) for (m, mm) in opaque if getattr(m, 'cast_shadow', True)]
        img = self.renderer.render(opaque, trans, casters)
        pil = Image.fromarray(img)
        cap = make_caption_layer(pil.width, pil.height, t)
        if cap is not None:
            pil.paste(Image.alpha_composite(pil.convert("RGBA"), cap).convert("RGB"), (0, 0)) \
                if False else None
            base = pil.convert("RGBA")
            base.alpha_composite(cap)
            pil = base.convert("RGB")
        return pil


_ENGINE = None


def _init_worker(w, h):
    global _ENGINE
    _ENGINE = FrameEngine(w, h)


def _render_one(args):
    idx, out_dir = args
    pil = _ENGINE.render_frame(idx)
    path = os.path.join(out_dir, f"f{idx:04d}.png")
    pil.save(path)
    return idx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scale', type=float, default=1.0)
    ap.add_argument('--start', type=int, default=0)
    ap.add_argument('--end', type=int, default=C.FRAMES)
    ap.add_argument('--frames', type=str, default=None, help='comma list overrides range')
    ap.add_argument('--out-dir', type=str, default='/tmp/frames')
    ap.add_argument('--workers', type=int, default=1)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    w = int(C.WIDTH * args.scale)
    h = int(C.HEIGHT * args.scale)
    if args.frames:
        idxs = [int(x) for x in args.frames.split(',') if x.strip() != '']
    else:
        idxs = list(range(args.start, args.end))
    t0 = time.time()
    if args.workers > 1 and len(idxs) > 4:
        from multiprocessing import Pool
        with Pool(args.workers, initializer=_init_worker, initargs=(w, h)) as pool:
            done = 0
            for _ in pool.imap_unordered(_render_one, [(i, args.out_dir) for i in idxs], chunksize=2):
                done += 1
                if done % 30 == 0 or done == len(idxs):
                    el = time.time() - t0
                    print(f"[{done}/{len(idxs)}] {el:.1f}s eta {el / done * (len(idxs) - done):.0f}s", flush=True)
    else:
        _init_worker(w, h)
        for k, i in enumerate(idxs):
            _render_one((i, args.out_dir))
            if (k + 1) % 10 == 0 or k == 0:
                el = time.time() - t0
                print(f"[{k+1}/{len(idxs)}] frame {i} {el:.1f}s ({el/(k+1):.2f}s/frame)", flush=True)
    print(f"DONE {len(idxs)} frames in {time.time()-t0:.1f}s -> {args.out_dir}")


if __name__ == '__main__':
    main()
