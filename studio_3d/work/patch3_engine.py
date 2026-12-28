#!/usr/bin/env python3
"""Patch 3: orbita do mini DENTRO do anel de casas (sem telhado na frente),
arvores fora da faixa orbital, robo acompanha a camera (sempre enquadrado),
neve menor, estrelas maiores."""
import sys
P = "/home/user/SAfa/studio_3d/src_cpp/engine.cpp"
s = open(P).read()

def rep(old, new, nome):
    global s
    n = s.count(old)
    if n != 1:
        print(f"FALHOU [{nome}]: ocorrencias={n}"); sys.exit(1)
    s = s.replace(old, new); print(f"OK [{nome}]")

# camera do mini dentro do anel de casas, acima das copas baixas
rep("""  float R=19.5f+1.8f*sinf(2*ph);
  float H=6.4f+1.4f*sinf(ph+0.7f);""",
"""  float R=10.2f+1.0f*sinf(2*ph);
  float H=4.9f+1.2f*sinf(ph+0.7f);""", "mini camera dentro")
rep("  ms.camTgt={0,1.5f+0.25f*sinf(2*ph),0};",
    "  ms.camTgt={0,1.3f+0.25f*sinf(2*ph),0};", "mini target")

# arvores fora da faixa orbital do mini (7.8..12.8)
rep("""    float ang=U(0,2*PI), R=U(9.5f,44.f);""",
"""    float ang=U(0,2*PI), R=U(9.5f,44.f);
    if(R>7.5f && R<13.f) R=13.f+U(0.f,5.f); // faixa orbital livre p/ camera do mini""", "arvores faixa")

# robo do mini acompanha o azimute da camera (sempre enquadrado ao lado do pedestal)
rep("""  Vec3 rpos{2.45f, (float)terrainH(2.45,0.95), 0.95f};
  float ryaw=-1.94f+0.30f*sinf(ph); // de frente ao orbe/pedestal""",
"""  float ra=ph+2.35f; // azimute do robo = azimute da camera + offset fixo
  Vec3 rpos{cosf(ra)*2.45f, 0.0f, sinf(ra)*2.45f};
  float ryaw=atan2f(-rpos.x,-rpos.z)+0.30f*sinf(ph); // de frente ao orbe/pedestal""", "mini robo tracking")

# neve menor e mais larga; estrelas maiores/mais numerosas
rep("mT(0,mh*0.86f,0),mS(mw*0.30f,mh*0.30f,mw*0.30f))),M_SNOW);",
    "mT(0,mh*0.88f,0),mS(mw*0.36f,mh*0.24f,mw*0.36f))),M_SNOW);", "neve2")
rep("  for(int i=0;i<130;i++){", "  for(int i=0;i<160;i++){", "stars count2")
rep("    float s=U(0.30f,0.62f);", "    float s=U(0.50f,0.95f);", "stars size2")

open(P,"w").write(s)
print("patch3 completo")
