#!/usr/bin/env python3
"""Aplica correcoes no engine.cpp de forma atomica (evita corrida de edits)."""
import sys
P = "/home/user/SAfa/studio_3d/src_cpp/engine.cpp"
s = open(P).read()
orig_len = len(s)

def rep(old, new, nome):
    global s
    n = s.count(old)
    if n != 1:
        print(f"FALHOU [{nome}]: ocorrencias={n}"); sys.exit(1)
    s = s.replace(old, new)
    print(f"OK [{nome}]")

# 0) linha espuria duplicada apos o pedestal
rep("  addPrim(soup,CYL,trs({0,0.68f,0},{0,0,0},{1.7f,0.18f,1.7f}),M_WOOD);\n  /0},{0,0,0},{1.7f,0.18f,1.7f}),M_WOOD);\n",
    "  addPrim(soup,CYL,trs({0,0.68f,0},{0,0,0},{1.7f,0.18f,1.7f}),M_WOOD);\n",
    "linha espuria")

# 1) makeCylinder limpo (tampas corretas, raio 1.0)
old_cyl_start = s.index("static Mesh makeCylinder")
old_cyl_end = s.index("static Mesh makeCone")
new_cyl = '''static Mesh makeCylinder(int seg=16,bool caps=true){
  Mesh m;
  // lateral: pares (base_i, topo_i), costura duplicada -> seg+1 pares
  for(int i=0;i<=seg;i++){
    float a=2*PI*i/seg, ca=cosf(a), sa=sinf(a);
    meshPush(m,{ca,-0.5f,sa},{ca,0,sa});   // base i  -> idx 2i
    meshPush(m,{ca, 0.5f,sa},{ca,0,sa});   // topo i  -> idx 2i+1
  }
  for(int i=0;i<seg;i++){ int a=i*2; m.idx.insert(m.idx.end(),{a,a+2,a+1, a+1,a+2,a+3}); }
  if(caps){
    // tampa superior (+Y): centro + anel superior proprio (raio 1.0)
    int ct=(int)m.p.size(); meshPush(m,{0,0.5f,0},{0,1,0});
    int rt=ct+1;
    for(int i=0;i<=seg;i++){ float a=2*PI*i/seg; meshPush(m,{cosf(a),0.5f,sinf(a)},{0,1,0}); }
    for(int i=0;i<seg;i++) m.idx.insert(m.idx.end(),{ct, rt+i, rt+i+1});
    // tampa inferior (-Y): centro + anel inferior proprio
    int cb=(int)m.p.size(); meshPush(m,{0,-0.5f,0},{0,-1,0});
    int rb=cb+1;
    for(int i=0;i<=seg;i++){ float a=2*PI*i/seg; meshPush(m,{cosf(a),-0.5f,sinf(a)},{0,-1,0}); }
    for(int i=0;i<seg;i++) m.idx.insert(m.idx.end(),{cb, rb+i+1, rb+i});
  }
  return m;
}
'''
s = s[:old_cyl_start] + new_cyl + s[old_cyl_end:]
print("OK [makeCylinder]")

# 2) makeCone nao-indexado com normais por face
cone_start = s.index("static Mesh makeCone")
cone_end = s.index("static Mesh makePrism")
new_cone = '''static Mesh makeCone(int seg=14){
  // nao-indexado, normais por face (facetas limpidas estilo low-poly)
  Mesh m; m.smooth=false;
  Vec3 apex{0,0.5f,0};
  auto tri=[&](Vec3 a,Vec3 b,Vec3 c){
    Vec3 fn=norm(cross(b-a,c-a)); int s=(int)m.p.size();
    meshPush(m,a,fn); meshPush(m,b,fn); meshPush(m,c,fn);
    m.idx.insert(m.idx.end(),{s,s+1,s+2});
  };
  for(int i=0;i<seg;i++){
    float a0=2*PI*i/seg, a1=2*PI*(i+1)/seg;
    Vec3 p0{cosf(a0)*0.5f,-0.5f,sinf(a0)*0.5f}, p1{cosf(a1)*0.5f,-0.5f,sinf(a1)*0.5f};
    tri(apex,p1,p0);                    // lateral
    tri({0,-0.5f,0},p0,p1);             // base
  }
  return m;
}
'''
s = s[:cone_start] + new_cone + s[cone_end:]
print("OK [makeCone]")

# 3) clipping sem alocacao: clipPoly -> clipTriTo
clip_start = s.index("static void clipPoly(")
clip_end = s.index("static float edgeFn(")
new_clip = '''// clipping Sutherland-Hodgman em arrays fixos (sem alocacao por triangulo)
static int clipTriTo(const Mat4&VP,const Tri&t,ClipVtx*out){
  ClipVtx bufA[18], bufB[18];
  int nA=3;
  for(int k=0;k<3;k++){
    Vec3 p=t.v[k].p;
    bufA[k].c[0]=VP.m[0][0]*p.x+VP.m[0][1]*p.y+VP.m[0][2]*p.z+VP.m[0][3];
    bufA[k].c[1]=VP.m[1][0]*p.x+VP.m[1][1]*p.y+VP.m[1][2]*p.z+VP.m[1][3];
    bufA[k].c[2]=VP.m[2][0]*p.x+VP.m[2][1]*p.y+VP.m[2][2]*p.z+VP.m[2][3];
    bufA[k].c[3]=VP.m[3][0]*p.x+VP.m[3][1]*p.y+VP.m[3][2]*p.z+VP.m[3][3];
    bufA[k].wp=t.v[k].p; bufA[k].wn=t.v[k].n; bufA[k].wc=t.v[k].c;
  }
  ClipVtx*src=bufA; ClipVtx*dst=bufB;
  for(int pl=0;pl<6;pl++){
    int nB=0;
    for(int i=0;i<nA;i++){
      const ClipVtx&A=src[i]; const ClipVtx&B=src[(i+1)%nA];
      float dA,dB; clipPlaneDist(A.c,pl,dA); clipPlaneDist(B.c,pl,dB);
      bool inA=dA>=0, inB=dB>=0;
      if(inA) dst[nB++]=A;
      if(inA!=inB){
        float tt=dA/(dA-dB);
        ClipVtx I;
        for(int q=0;q<4;q++) I.c[q]=lerpf(A.c[q],B.c[q],tt);
        I.wp=A.wp+(B.wp-A.wp)*tt; I.wn=A.wn+(B.wn-A.wn)*tt; I.wc=A.wc+(B.wc-A.wc)*tt;
        dst[nB++]=I;
      }
    }
    nA=nB;
    ClipVtx*tmp=src; src=dst; dst=tmp;
    if(nA==0) break;
  }
  for(int i=0;i<nA;i++) out[i]=src[i];
  return nA;
}
'''
s = s[:clip_start] + new_clip + s[clip_end:]
print("OK [clipTriTo]")

rep('''static void renderColorBand(const std::vector<Tri>&soup,int y0,int y1){
  std::vector<ClipVtx> poly; poly.reserve(10);
  for(const Tri&t:soup){
    clipPoly(poly,G->vp,t);
    int n=(int)poly.size(); if(n<3) continue;''',
'''static void renderColorBand(const std::vector<Tri>&soup,int y0,int y1){
  ClipVtx poly[18];
  for(const Tri&t:soup){
    int n=clipTriTo(G->vp,t,poly);
    if(n<3) continue;''', "renderColorBand")

rep('''  std::fill(cb.shadowMap.begin(),cb.shadowMap.end(),2.0f);
  std::vector<ClipVtx> poly; poly.reserve(10);''',
'''  std::fill(cb.shadowMap.begin(),cb.shadowMap.end(),2.0f);
  ClipVtx poly[18];''', "renderShadow decl")

rep("    clipPoly(poly,lightVP,t);\n    int n=(int)poly.size(); if(n<3) continue;",
    "    int n=clipTriTo(lightVP,t,poly);\n    if(n<3) continue;", "renderShadow clip")

# 4) fog limpo (unlit nao sofre fog; fator menor)
rep('''      // fog de profundidade
      float depth=-(z*0.5f+0.5f); // placeholder substituido abaixo
      depth = len(wp-cb.camPos);
      float fogF=1.f-expf(-pr.fogD*depth*30.f*0.033f* (depth>0? (depth*0.11f):0) - pr.fogD*depth);
      fogF=1.f-expf(-pr.fogD*depth*3.2f);
      col=mixv(col,pr.hor,clampf(fogF,0.f,0.92f));''',
'''      // fog de profundidade (materiais unlit — estrelas/emissivos — nao sofrem fog)
      if(!mt.unlit){
        float depth=len(wp-cb.camPos);
        float fogF=1.f-expf(-pr.fogD*depth*0.9f);
        col=mixv(col,pr.hor,clampf(fogF,0.f,0.85f));
      }''', "fog")

# 5) yaw das casas voltado ao centro
rep("    float yaw=-ang+PI/2; // fachada voltada ao centro",
    "    float yaw=-ang-PI/2; // fachada (+Z local) voltada ao centro da praca", "house yaw")

# 6) sinais dos bracos (idle / acenar / comemorar)
rep("      po.bobY=0.025f*w1; po.armLz=0.14f+0.05f*w1; po.armRz=-0.14f-0.05f*w1;",
    "      po.bobY=0.025f*w1; po.armLz=-0.14f-0.05f*w1; po.armRz=0.14f+0.05f*w1;", "pose idle")
rep("      po.armRz=-2.55f+0.28f*sinf(t*7.0f); po.armRx=0.15f;\n      po.armLz=0.20f; po.headRoll=-0.14f; po.headYaw=0.10f; po.mouthW=0.26f;",
    "      po.armRz=2.55f+0.28f*sinf(t*7.0f); po.armRx=0.15f;\n      po.armLz=-0.20f; po.headRoll=-0.14f; po.headYaw=-0.10f; po.mouthW=0.26f;", "pose wave")
rep("        po.armLz=2.45f+0.15f*sinf(ph*2); po.armRz=-2.45f-0.15f*sinf(ph*2);",
    "        po.armLz=-2.45f-0.15f*sinf(ph*2); po.armRz=2.45f+0.15f*sinf(ph*2);", "pose cheer")

# 7) mini: sinal do braco + robo de frente ao pedestal
rep("  po.armRz=lerpf(-0.18f,-2.5f,waveS)+waveS*0.30f*sinf(6*ph);\n  po.armLz=0.18f;",
    "  po.armRz=lerpf(0.18f,2.5f,waveS)+waveS*0.30f*sinf(6*ph);\n  po.armLz=-0.18f;", "mini arm")
rep("  float ryaw=2.4f+0.35f*sinf(ph);",
    "  float ryaw=-1.94f+0.30f*sinf(ph); // de frente ao orbe/pedestal", "mini ryaw")

# 8) limpeza mPersp + literal M_WOOD
rep("  Mat4 r; float t=f/ (1.0f/tanf(rad(fovYdeg)*0.5f)); float ff=1.0f/tanf(rad(fovYdeg)*0.5f);\n  (void)t;",
    "  Mat4 r; float ff=1.0f/tanf(rad(fovYdeg)*0.5f);", "mPersp")
if "set(M_WOOD,{0.42,0.28,011e-1}" in s:
    rep("  set(M_WOOD,{0.42,0.28,011e-1},.05,10); MATS[M_WOOD].albedo={0.42f,0.28f,0.15f};",
        "  set(M_WOOD,{0.42,0.28,0.15},.05,10);", "M_WOOD")
else:
    print("OK [M_WOOD ja limpo]")

open(P,"w").write(s)
print(f"patch completo: {orig_len} -> {len(s)} bytes")
