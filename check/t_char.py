import sys, time; sys.path.insert(0,'.')
import numpy as np
from PIL import Image
from film.char import Character, MAT
from film.rig import build_pose
from film.core import Camera
from film.render import render_character

ch=Character()
def pose(**kw):
    p = dict(pelvis=(0,0.945,0), yaw=0.0, lean=0.02,
             ankle_l=(-0.11,0.09,0.0), ankle_r=(0.11,0.09,0.0),
             wrist_l=(-0.40,0.90,0.02), wrist_r=(0.40,0.90,0.02),
             hand_dir_l=(0,-1,0.15), hand_dir_r=(0,-1,0.15),
             palm_l=(1,0,0), palm_r=(-1,0,0))
    p.update(kw); return build_pose(p)

LS=dict(lights=[dict(dir=np.array([-0.4,0.5,0.75]), col=np.array([1.,0.97,0.93])*1.6, rim=False)],
        amb=np.array([0.22,0.24,0.30]), gold=0, gold_pos=None, flash=0)
W,H=400,700
tiles=[]
for ang,name in ((0,'frente'),(np.pi,'costas'),(2.4,'3/4'),(-1.2,'lado')):
    cam=Camera((np.sin(ang)*2.4,1.15,-np.cos(ang)*2.4),(0,0.95,0),fov_deg=40,W=W,H=H)
    rgb,a,_=render_character(ch,pose(yaw=0.0),cam,W,H,LS)
    img=np.clip(rgb,0,4)
    img=img/(1+img)
    img=np.clip(img,0,1)**(1/2.2)
    bg=np.full((H,W,3),0.10,np.float32)
    tiles.append((bg*(1-a[...,None])+img*255/255*1.0).astype(np.float32))
out=np.concatenate([t*np.array([1,1,1]) for t in tiles],axis=1)
Image.fromarray((np.clip(out,0,1)*255).astype(np.uint8)).save('check/t_char.png')
print('ok')
