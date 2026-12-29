import sys, time; sys.path.insert(0,'.')
import numpy as np
from PIL import Image
from film.frame import FrameRenderer
W,H=int(sys.argv[1]) if len(sys.argv)>1 else 540, int(sys.argv[2]) if len(sys.argv)>2 else 960
fr=FrameRenderer(W=W,H=H,env_scale=3 if W<700 else 4)
frames=[int(x) for x in sys.argv[3:]] or [40,190,270,375,540]
tiles=[]
for f in frames:
    t=time.time(); img,st,_h=fr.render(f); dt=time.time()-t
    print("frame",f+1,"%.2fs"%(dt))
    Image.fromarray(img).save(f"check/kf_{f+1:03d}.png")
    tiles.append(img)
if len(tiles)>1:
    out=np.concatenate(tiles,axis=1)
    Image.fromarray(out).save("check/kf_sheet.png")
