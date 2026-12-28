"""Pipeline de render: monta cena por quadro, ilumina, atmosfera, pós, legendas."""
import os
import sys
import time
import numpy as np
from PIL import Image

from .engine import raster, shade, post
from .engine.mat3 import Cam, F32, norm
from .scene import world, character, anim

RW, RH = 810, 1440
OW, OH = 1080, 1920
_CACHE = {}


def env_at(t, st, anchors=None):
    ld = norm(np.array([-0.86, 0.34, 0.16], F32))       # key quente lateral (48 K)
    fd = norm(np.array([0.62, 0.42, 0.52], F32))         # fill frio
    rd = norm(np.array([0.10, 0.46, -0.88], F32))        # rim azul atrás
    grille, flap, led, lp, jit = st["grille"]
    dirs = [
        dict(dir=ld, color=shade.kelvin_rgb(4800) * np.array([1.0, 0.985, 0.95], F32),
             power=2.70, shadow=True, bias=0.012, taps=2),
        dict(dir=fd, color=shade.kelvin_rgb(6500), power=0.12),
        dict(dir=rd, color=shade.kelvin_rgb(7200) * np.array([0.92, 0.98, 1.06], F32),
             power=2.55),
    ]
    pts = [
        dict(pos=anim.AC_GRILLE + np.array([0, -0.06, 0.26], F32),
             color=np.array([0.46, 0.76, 1.0], F32), power=0.55 * grille + 0.03, radius=0.85),
        dict(pos=np.array([-2.12, 1.98, -0.30], F32),
             color=np.array([1.0, 0.80, 0.58], F32), power=0.30, radius=1.3),
    ]
    if anchors is not None and st["pose"].get("marks_power", 0) > 0.01:
        pts.append(dict(pos=anchors["wristR"], color=np.array([0.42, 0.80, 1.0], F32),
                        power=0.55 * float(st["pose"]["marks_power"]), radius=0.22))
    return dict(dirs=dirs, points=pts,
                ambient=dict(sky=post.BG * np.array([0.70, 0.90, 1.30], F32), sky_power=0.20, ground=post.SHADOW, ground_power=0.05),
                bg=post.BG * 0.55)


_STATIC = None


def scene_meshes(st, anchors):
    global _STATIC
    if _STATIC is None:
        _STATIC = world.build_room(0.0)
    grille, flap, led, lp, jit = st["grille"]
    dyn = world.build_unit(grille, flap, led, lp, jit) + world.build_duct()
    return list(_STATIC) + dyn + st["char_meshes"]


def render_frame(t, W=RW, H=RH, want_pil=False, out_scale=True):
    st = anim_state(t)
    pose = st["pose"]
    cam = Cam(st["eye"], st["target"], up=(0, 1, 0), fpx=st["fpx"] * (W / OW))
    meshes = scene_meshes(st, st["anchors"])
    env = env_at(t, st, st["anchors"])
    smap_d = shade.shadow_map(meshes, env["dirs"][0]["dir"], np.array([-0.1, 1.25, -0.65], F32),
                              extent=2.9, res=560, dist=5.5)
    shadow = dict(depth=smap_d[0], cam=smap_d[1], extent=2.9)
    g = raster.rasterize(meshes, cam, W, H)
    if g is None:
        img = np.zeros((H, W, 3), np.uint8)
        return img
    hdr, V, valid, pos = shade.shade(g, cam, W, H, env, shadow)
    hdr = shade.atmosphere(hdr, V, valid, pos, cam, W, H, st["mist"], t)
    glow = post.bloom(hdr, thr=0.85, strength=0.42, radius=2)
    img = post.grade_to_u8(hdr, glow, exposure=0.88, grain_seed=int(round(t * 30)))
    img = post.fxaa(img)
    return img


def anim_state(t):
    grille = anim.grille_state(t)
    eye, tgt, fpx = anim.camera(t)
    pose = anim.character_pose(t)
    ch_meshes, anchors = character.build(pose)
    return dict(pose=pose, eye=eye, target=tgt, fpx=fpx, grille=grille,
                mist=anim.mist_state(t), char_meshes=ch_meshes, anchors=anchors)


def compose(img_small, t, caption_scale=1.0):
    """Upscale + legenda em 1080x1920."""
    pil = Image.fromarray(img_small)
    if img_small.shape[1] != OW:
        pil = pil.resize((OW, OH), Image.LANCZOS)
    lines, a = anim.caption_at(t)
    if lines:
        pil = post.draw_caption(pil, lines, y_top=296, size=64, alpha=a, tracking=3)
    return pil


def write_frame(t, path, W=RW, H=RH):
    t0 = time.time()
    st = anim_state(t)
    pose = st["pose"]
    cam = Cam(st["eye"], st["target"], up=(0, 1, 0), fpx=st["fpx"] * (W / OW))
    meshes = scene_meshes(st, st["anchors"])
    env = env_at(t, st, st["anchors"])
    sm = shade.shadow_map(meshes, env["dirs"][0]["dir"], np.array([-0.1, 1.25, -0.65], F32),
                          extent=2.9, res=520, dist=5.5)
    shadow = dict(depth=sm[0], cam=sm[1], extent=2.9)
    g = raster.rasterize(meshes, cam, W, H)
    if g is None:
        img = np.zeros((H, W, 3), np.uint8)
    else:
        hdr, V, valid, pos = shade.shade(g, cam, W, H, env, shadow)
        hdr = shade.atmosphere(hdr, V, valid, pos, cam, W, H, st["mist"], t)
        glow = post.bloom(hdr, thr=0.85, strength=0.42, radius=2)
        img = post.grade_to_u8(hdr, glow, exposure=0.88, grain_seed=int(round(t * 30)))
        img = post.fxaa(img)
    pil = compose(img, t)
    pil.save(path, quality=92)
    return time.time() - t0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "preview"
    if cmd == "preview":
        t = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
        W = int(sys.argv[3]) if len(sys.argv) > 3 else 480
        H = int(W * 16 / 9)
        os.makedirs("out/preview", exist_ok=True)
        t0 = time.time()
        st = anim_state(t)
        cam = Cam(st["eye"], st["target"], up=(0, 1, 0), fpx=st["fpx"] * (W / OW))
        meshes = scene_meshes(st, st["anchors"])
        env = env_at(t, st, st["anchors"])
        sm = shade.shadow_map(meshes, env["dirs"][0]["dir"], np.array([-0.1, 1.25, -0.65], F32),
                              extent=2.9, res=400, dist=5.5)
        shadow = dict(depth=sm[0], cam=sm[1], extent=2.9)
        ta = time.time()
        g = raster.rasterize(meshes, cam, W, H)
        tb = time.time()
        tris = sum(len(m.tri) for m in meshes)
        hdr, V, valid, pos = shade.shade(g, cam, W, H, env, shadow)
        tc = time.time()
        hdr = shade.atmosphere(hdr, V, valid, pos, cam, W, H, st["mist"], t)
        glow = post.bloom(hdr, thr=0.85, strength=0.42, radius=2)
        img = post.grade_to_u8(hdr, glow, exposure=1.06, grain_seed=int(t * 30))
        img = post.fxaa(img)
        td = time.time()
        pil = compose(img, t)
        p = f"out/preview/f{t:05.2f}_{W}.jpg"
        pil.save(p, quality=92)
        print(f"tris={tris} raster={tb-ta:.2f}s shade={tc-tb:.2f}s post={td-tc:.2f}s "
              f"total={time.time()-t0:.2f}s -> {p}")
