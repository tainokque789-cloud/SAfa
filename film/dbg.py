"""Debug: renderiza o personagem (ou cenário) isolado para inspeção de lookdev."""
import sys
import numpy as np
from PIL import Image
from .engine import raster, shade, post
from .engine.mat3 import Cam, F32
from .scene import character, world, anim


def render(meshes, eye, target, W=405, H=720, exposure=1.0, ambient=0.35, key=1.2,
                   rim=1.4, fill=0.25, shadow_center=None, extent=1.4, env_extra=None):
    cam = Cam(eye, target, up=(0, 1, 0), fpx=1782.0 * (W / 1080))
    center = np.array([0.55, 1.2, -0.4]) if shadow_center is None else np.asarray(shadow_center, F32)
    sm = shade.shadow_map(meshes, np.array([-0.86, 0.34, 0.16], F32), center, extent=extent,
                          res=420, dist=5.0)
    env = dict(dirs=[dict(dir=np.array([-0.86, 0.34, 0.16], F32),
                          color=shade.kelvin_rgb(4800), power=key, shadow=True, bias=0.03),
                     dict(dir=np.array([0.62, 0.42, 0.52], F32),
                          color=shade.kelvin_rgb(6500), power=fill),
                     dict(dir=np.array([0.10, 0.46, -0.88], F32),
                          color=shade.kelvin_rgb(7200), power=rim)],
               points=[],
               ambient=dict(sky=post.BG, sky_power=ambient, ground=post.SHADOW,
                            ground_power=ambient * 0.7),
               bg=np.array([0.05, 0.06, 0.09], F32))
    if env_extra:
        env.update(env_extra)
    g = raster.rasterize(meshes, cam, W, H)
    hdr, V, valid, pos = shade.shade(g, cam, W, H, env,
                                     dict(depth=sm[0], cam=sm[1], extent=extent))
    glow = post.bloom(hdr, thr=0.7, strength=0.5)
    img = post.grade_to_u8(hdr, glow, exposure=exposure, grain_seed=3)
    return post.fxaa(img)


if __name__ == "__main__":
    t = float(sys.argv[1]) if len(sys.argv) > 1 else 3.5
    mode = sys.argv[2] if len(sys.argv) > 2 else "face"
    W = int(sys.argv[3]) if len(sys.argv) > 3 else 405
    H = int(W * 16 / 9)
    pose = anim.character_pose(t)
    ms, anc = character.build(pose)
    if mode == "body":
        img = render(ms, np.array([1.9, 1.25, 1.15], F32), np.array([0.55, 1.02, -0.55], F32), W, H)
    elif mode == "face":
        h = anc["head"]
        d = np.array([0.46, 0.12, 0.88], F32)
        d = d / np.linalg.norm(d)
        img = render(ms, h + d * 1.05, h + np.array([0, -0.015, 0], F32), W, H,
                     shadow_center=h, extent=0.55)
    elif mode == "head":
        h = anc["head"]
        R = anc["head_R"]
        fwd = R @ np.array([0, 0, -1.0], F32)
        img = render(ms, h + fwd * -0.95 + np.array([0.16, 0.03, 0], F32), h, W, H,
                     shadow_center=h, extent=0.45)
    elif mode == "hand":
        h = anc["handR"]
        img = render(ms, h + np.array([0.30, 0.02, 0.30], F32), h, W, H, shadow_center=h)
    else:
        img = render(ms, np.array([1.9, 1.25, 1.15], F32), np.array([0.55, 1.02, -0.55], F32), W, H)
    p = f"out/preview/dbg_{mode}_{t:04.1f}.jpg"
    Image.fromarray(img).save(p, quality=93)
    print(p)
