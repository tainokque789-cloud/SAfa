"""Render completo Method D: 720 frames (4 cenas x 180) -> work/frames/frame_XXXX.png"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stickman3d as S
import scene_01, scene_02, scene_03, scene_04

MODS = [scene_01, scene_02, scene_03, scene_04]
OUT = "work/frames"; os.makedirs(OUT, exist_ok=True)
t_start = time.time()
for i in range(720):
    tg = i / S.FPS
    si = int(tg // 6); t = tg - si * 6
    st = MODS[si].get_state(t, tg)
    img = S.render_state(st, t, tg)
    img.save(f"{OUT}/frame_{i:04d}.png")
    if i % 60 == 0 or i == 719:
        print(f"frame {i}/720 tg={tg:.1f}s scene{si+1} elapsed={time.time()-t_start:.0f}s", flush=True)
print(f"DONE 720 frames in {time.time()-t_start:.0f}s")
