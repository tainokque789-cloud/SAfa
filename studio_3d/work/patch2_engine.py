#!/usr/bin/env python3
"""Patch 2 no engine.cpp (pos-inspecao visual t1/t7/t12/t17): camera do mini fora
das casas, globos dos postes menores, emissivos sem estourar, neve menor, estrelas
maiores, pedra mais escura, presets/fog ajustados."""
import sys
P = "/home/user/SAfa/studio_3d/src_cpp/engine.cpp"
s = open(P).read()

def rep(old, new, nome):
    global s
    n = s.count(old)
    if n != 1:
        print(f"FALHOU [{nome}]: ocorrencias={n}"); sys.exit(1)
    s = s.replace(old, new); print(f"OK [{nome}]")

# camera do mini: raio 17.7..21.3 (fora das casas) e altura 5.0..7.8 (acima dos telhados)
rep("""  float R=14.5f+1.6f*sinf(2*ph);
  float H=3.4f+1.15f*sinf(ph+0.7f);""",
"""  float R=19.5f+1.8f*sinf(2*ph);
  float H=6.4f+1.4f*sinf(ph+0.7f);""", "mini camera")

# robo guardiao mais perto do pedestal (menos corte na borda)
rep("  Vec3 rpos{3.1f, (float)terrainH(3.1,1.2), 1.2f};",
    "  Vec3 rpos{2.45f, (float)terrainH(2.45,0.95), 0.95f};", "mini robo pos")

# globo do poste menor
rep("mT(0,2.62f,0),mS(0.30f,0.34f,0.30f))),M_LAMP);",
    "mT(0,2.58f,0),mS(0.21f,0.24f,0.21f))),M_LAMP);", "lamp globo")

# emissivos de janela/poste sem estourar
rep("""  MATS[M_WIN].emissive=Vec3{1.0f,0.72f,0.35f}*(0.12f+pr.winI*1.5f);
  MATS[M_LAMP].emissive=Vec3{1.0f,0.78f,0.45f}*(0.12f+pr.winI*1.9f);""",
"""  MATS[M_WIN].emissive=Vec3{1.0f,0.72f,0.35f}*(0.10f+pr.winI*1.1f);
  MATS[M_LAMP].emissive=Vec3{1.0f,0.75f,0.42f}*(0.10f+pr.winI*1.15f);""", "glow fator")

# orbe: halo menor e pulso mais suave; vaga-lumes mais verdes e menos estourados
rep("  MATS[M_ORB].emissive=Vec3{1.0f,0.72f,0.30f}*pulse*(0.75f+0.45f*pr.winI);",
    "  MATS[M_ORB].emissive=Vec3{1.0f,0.72f,0.30f}*pulse*(0.62f+0.35f*pr.winI);", "orb emissive")
rep("  addPrim(soup,SPH_LO,mmul(mT(0,orbY,0),mS(0.52f,0.52f,0.52f)),M_ORB);",
    "  addPrim(soup,SPH_LO,mmul(mT(0,orbY,0),mS(0.46f,0.46f,0.46f)),M_ORB);", "orb halo")
rep("  MATS[M_FIREFLY].emissive=Vec3{0.75f,1.0f,0.35f}*(0.5f+2.2f*pr.starI+0.4f*sinf(4*ph));",
    "  MATS[M_FIREFLY].emissive=Vec3{0.55f,1.0f,0.25f}*(0.45f+1.5f*pr.starI+0.3f*sinf(4*ph));", "firefly")

# neve menor (nao parecer chapeu)
rep("mT(0,mh*0.82f,0),mS(mw*0.42f,mh*0.38f,mw*0.42f))),M_SNOW);",
    "mT(0,mh*0.86f,0),mS(mw*0.30f,mh*0.30f,mw*0.30f))),M_SNOW);", "neve")

# estrelas maiores e mais numerosas
rep("  for(int i=0;i<90;i++){", "  for(int i=0;i<130;i++){", "stars count")
rep("    float s=U(0.16f,0.38f);", "    float s=U(0.30f,0.62f);", "stars size")

# pedra mais escura; presets: menos ambiente/fog
rep("  set(M_STONE,{0.56,0.55,.57},.08,16);", "  set(M_STONE,{0.50,0.49,0.52},.08,16);", "stone")
rep("0.0055f,1.30f,0.55f,35.f,52.f", "0.0050f,1.35f,0.48f,35.f,52.f", "preset day")
rep("0.0070f,1.35f,0.48f,-60.f,9.f", "0.0050f,1.35f,0.46f,-60.f,9.f", "preset dusk")
rep("0.0090f,0.55f,0.50f,140.f,38.f", "0.0070f,0.55f,0.48f,140.f,38.f", "preset night")
rep("float fogF=1.f-expf(-pr.fogD*depth*0.9f);", "float fogF=1.f-expf(-pr.fogD*depth*0.75f);", "fog fator")

open(P,"w").write(s)
print("patch2 completo")
