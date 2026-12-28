#!/usr/bin/env python3
"""Patch 4: fase da ascensao da estrela (starPh0/starPh1 opcionais na config)
para permitir subcenas com corte de camera sem reiniciar a subida."""
import sys
P = "/home/user/SAfa/studio_3d/src_cpp/engine.cpp"
s = open(P).read()

def rep(old, new, nome):
    global s
    n = s.count(old)
    if n != 1:
        print(f"FALHOU [{nome}]: ocorrencias={n}"); sys.exit(1)
    s = s.replace(old, new); print(f"OK [{nome}]")

rep("  int starMode=0;\n};",
    "  int starMode=0;\n  float starPh0=0, starPh1=1; // fase da ascensao (opcionais na config)\n};",
    "SceneCfg starPh")

rep("    ss>>s.starMode;",
    """    ss>>s.starMode;
    { float ph0,ph1; if(ss>>ph0>>ph1){ s.starPh0=ph0; s.starPh1=ph1; } }""",
    "parse starPh")

rep("""        case 3: { float e=1.f-powf(1.f-tn,3.f);
          float ang=t*2.2f, rr=0.9f+2.2f*tn;""",
"""        case 3: { float ph=lerpf(sc->starPh0,sc->starPh1,tn);
          float e=1.f-powf(1.f-ph,3.f);
          float ang=t*2.2f, rr=0.9f+2.2f*ph;""",
    "ascent phase")

open(P,"w").write(s)
print("patch4 completo")
