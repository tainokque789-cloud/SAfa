#!/usr/bin/env python3
"""Patch 5 (pos-inspecao de frames principais):
- engine: nao desenhar campo de estrelas quando starI~0 (pontos pretos no dia);
  ascensao da estrela com smoothstep e altura final 13 (legivel no enquadramento).
- script_main: cameras de S1/S4/S7/S8/S9 recalculadas p/ estrela no quadro,
  robo em perfil frontal em S4 e inclinacao suave em S7."""
import sys
E = "/home/user/SAfa/studio_3d/src_cpp/engine.cpp"
S = "/home/user/SAfa/studio_3d/src_py/script_main.py"
e = open(E).read(); s = open(S).read()

def rep(txt, old, new, nome):
    n = txt.count(old)
    if n != 1:
        print(f"FALHOU [{nome}]: ocorrencias={n}"); sys.exit(1)
    print(f"OK [{nome}]")
    return txt.replace(old, new)

e = rep(e, """static void renderColorBand(const std::vector<Tri>&soup,int y0,int y1){
  ClipVtx poly[18];
  for(const Tri&t:soup){
    int n=clipTriTo(G->vp,t,poly);""",
"""static void renderColorBand(const std::vector<Tri>&soup,int y0,int y1){
  ClipVtx poly[18];
  for(const Tri&t:soup){
    if(t.mat==M_STARFIELD && G->pr.starI<0.03f) continue; // ceu diurno: estrelas invisiveis
    int n=clipTriTo(G->vp,t,poly);""", "starfield skip")

e = rep(e, """        case 3: { float ph=lerpf(sc->starPh0,sc->starPh1,tn);
          float e=1.f-powf(1.f-ph,3.f);
          float ang=t*2.2f, rr=0.9f+2.2f*ph;
          sp={charPos.x+fwd.x*0.9f+cosf(ang)*rr, lerpf(0.7f,19.f,e), charPos.z+fwd.z*0.9f+sinf(ang)*rr};""",
"""        case 3: { float ph=lerpf(sc->starPh0,sc->starPh1,tn);
          float e=smooth01(ph);
          float ang=t*2.2f, rr=0.9f+2.2f*ph;
          sp={charPos.x+fwd.x*0.9f+cosf(ang)*rr, lerpf(0.7f,13.f,e), charPos.z+fwd.z*0.9f+sinf(ang)*rr};""", "ascent smooth")

s = rep(s, "camP0=(4.6, 2.3, 6.2), camT0=(-0.5, 2.6, -1.0),\n        camP1=(3.6, 2.0, 5.2), camT1=(-0.8, 3.2, -1.0),",
           "camP0=(3.0, 2.6, 8.2), camT0=(-0.8, 3.0, -2.0),\n        camP1=(2.4, 2.3, 7.0), camT1=(-1.0, 3.8, -2.0),", "S1 cam")
s = rep(s, "camP0=(0.5, 2.4, 6.5), camT0=(4.0, 1.2, 2.5),\n        camP1=(4.5, 2.8, 7.8), camT1=(6.0, 1.2, 3.8),",
           "camP0=(7.6, 2.4, -1.4), camT0=(4.7, 1.2, 2.9),\n        camP1=(9.2, 2.8, -0.1), camT1=(6.2, 1.2, 3.9),", "S4 cam")
s = rep(s, "camP0=(4.2, 2.0, 7.2), camT0=(6.0, 1.6, 3.8),\n        camP1=(4.6, 2.4, 7.6), camT1=(6.5, 7.5, 1.5),",
           "camP0=(4.2, 2.0, 7.2), camT0=(6.0, 1.8, 3.8),\n        camP1=(3.4, 2.6, 8.6), camT1=(6.8, 6.5, 2.2),", "S7 cam")
s = rep(s, "camP0=(9.5, 3.4, 8.5), camT0=(5.5, 2.0, 2.5),\n        camP1=(8.0, 3.0, 9.5), camT1=(5.8, 2.2, 2.8),",
           "camP0=(9.5, 2.8, 8.5), camT0=(5.5, 3.2, 2.5),\n        camP1=(8.0, 2.6, 9.5), camT1=(5.8, 3.6, 2.8),", "S8 cam")
s = rep(s, "camP0=(8.0, 3.0, 9.5), camT0=(5.8, 1.8, 3.2),\n        camP1=(6.0, 4.2, 11.5), camT1=(5.5, 2.2, 2.8),",
           "camP0=(7.5, 2.6, 10.5), camT0=(5.8, 3.0, 3.2),\n        camP1=(6.5, 3.2, 12.5), camT1=(5.5, 3.4, 2.8),", "S9 cam")

open(E, "w").write(e)
open(S, "w").write(s)
print("patch5 completo")
