import sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_scene import Renderer
from PIL import Image
import numpy as np
W,H = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv)>2 else (720,1280)
R = Renderer(W,H)
idx=[0,72,101,140,168,196,224]
t0=time.time()
tiles=[]
for i in idx:
    a=time.time(); arr=R.render(i/24.0, i); fr=R.to_frame_u8(arr, W, H, i/24.0); dt=time.time()-a
    print(f"q{i:03d} {dt*1000:.0f}ms")
    Image.fromarray(fr).save(f"out/test_{i:03d}.png")
    tiles.append(Image.fromarray(fr).resize((W//2,H//2)))
sh=Image.new("RGB",(W//2*4, H//2*2))
for k,tm in enumerate(tiles): sh.paste(tm,((k%4)*W//2,(k//4)*H//2))
sh.save("out/test_sheet.png")
print("total",time.time()-t0)
