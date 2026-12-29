import time, numpy as np, sys
sys.path.insert(0,'.')
from film.char import Character
from film.rig import build_pose
from film.core import Camera
from film.render import render_character, light_setup
from film.env import Env
from film.core import upscale
from PIL import Image

t0=time.time(); ch=Character(); print("mesh tris", len(ch.tris), "verts", len(ch.v), "%.2fs"%(time.time()-t0))
p = dict(pelvis=(0,0.945,0), yaw=0.0, lean=0.05,
         ankle_l=(-0.11,0.09,0.02), ankle_r=(0.11,0.09,-0.03),
         wrist_l=(-0.415,0.92,0.03), wrist_r=(0.415,0.92,0.03),
         hand_dir_l=(0,-1,0.15), hand_dir_r=(0,-1,0.15),
         palm_l=(1,0,0), palm_r=(-1,0,0))
P=build_pose(p)
W,H=540,960
cam=Camera((0.2,1.35,-2.2),(0,1.15,0.4),fov_deg=42,W=W,H=H)
LS=light_setup()
t0=time.time(); rgb,alpha,depth=render_character(ch,P,cam,W,H,LS); print("char render %.2fs"%(time.time()-t0))
env=Env(); t0=time.time()
o=np.broadcast_to(cam.eye,(W*H,3)).copy()
xs=(np.arange(W)+0.5); ys=(np.arange(H)+0.5)
d=cam.ray(xs[None,:].repeat(H,0), ys[:,None].repeat(W,1)).reshape(-1,3)
bg,dist=env.shade(o.reshape(-1,3), d)
print("env render %.2fs"%(time.time()-t0))
bg=bg.reshape(H,W,3).astype(np.float32)
img=bg*(1-alpha[...,None])+rgb
img=np.clip(img,0,1)**(1/2.2)
Image.fromarray((img*255).astype(np.uint8)).save('check/t_pose.png')
print("saved")
