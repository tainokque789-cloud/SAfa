"""Render v2 (renderer3d): frames START..END-1 -> work/frames_v2/frame_XXXX.png (uso: render_all_v2.py 0 180)"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import renderer3d as R
import scene_01, scene_02, scene_03, scene_04
MODS = [scene_01, scene_02, scene_03, scene_04]
OUT = "work/frames_v2"; os.makedirs(OUT, exist_ok=True)
a, b = int(sys.argv[1]), int(sys.argv[2])
t0 = time.time()
for i in range(a, b):
    tg = i / 30.0; si = int(tg // 6); t = tg - si * 6
    img = R.render_state(MODS[si].get_state(t, tg), t, tg)
    img.save(f"{OUT}/frame_{i:04d}.png", compress_level=1)
    if i % 30 == 0 or i == b - 1:
        print(f"frame {i} tg={tg:.1f}s cena{si+1} elapsed={time.time()-t0:.0f}s", flush=True)
print(f"DONE {a}..{b} in {time.time()-t0:.0f}s")
