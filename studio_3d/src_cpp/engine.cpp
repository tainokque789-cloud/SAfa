// =====================================================================
// Studio 3D — motor de renderizacao 3D por software (C++17, sem libs externas)
// Rasterizador: malhas + z-buffer + clipping frustum completo
// Materiais: difuso + especular Blinn-Phong + emissivo (unlit opcional)
// Luz: 3 pontos (chave com shadow map PCF, preenchimento hemisferico, rim fresnel)
// Camera: keyframes com interpolacao suave / orbita circular (mini loop)
// Saida: frames RGB24 crus em stdout -> pipe para FFmpeg
// =====================================================================
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <vector>
#include <string>
#include <sstream>
#include <algorithm>
#include <thread>
#include <atomic>
#include <chrono>
#include <random>

static const float PI = 3.14159265358979323846f;
static float rad(float d){ return d*PI/180.0f; }
static float clampf(float x,float a,float b){ return x<a?a:(x>b?b:x); }
static float lerpf(float a,float b,float t){ return a+(b-a)*t; }
static float smooth01(float t){ t=clampf(t,0.f,1.f); return t*t*(3.f-2.f*t); }
static float sstep(float a,float b,float x){ return smooth01((x-a)/(b-a)); }

// ---------------- Vec3 ----------------
struct Vec3{
  float x=0,y=0,z=0;
  Vec3(){}
  Vec3(float x_,float y_,float z_):x(x_),y(y_),z(z_){}
  Vec3 operator+(const Vec3&o) const { return {x+o.x,y+o.y,z+o.z}; }
  Vec3 operator-(const Vec3&o) const { return {x-o.x,y-o.y,z-o.z}; }
  Vec3 operator*(float s) const { return {x*s,y*s,z*s}; }
  Vec3 operator/(float s) const { return {x/s,y/s,z/s}; }
};
static Vec3 operator*(float s,const Vec3&v){ return v*s; }
static Vec3 operator*(const Vec3&a,const Vec3&b){ return {a.x*b.x,a.y*b.y,a.z*b.z}; } // componente a componente
static float dot(const Vec3&a,const Vec3&b){ return a.x*b.x+a.y*b.y+a.z*b.z; }
static Vec3 cross(const Vec3&a,const Vec3&b){ return {a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x}; }
static float len(const Vec3&a){ return sqrtf(dot(a,a)); }
static Vec3 norm(const Vec3&a){ float l=len(a); return l>1e-9f? a/l : Vec3(0,1,0); }
static Vec3 mixv(const Vec3&a,const Vec3&b,float t){ return a+(b-a)*t; }

// ---------------- Mat4 (linha-major, vetor coluna) ----------------
struct Mat4{
  float m[4][4]{};
  static Mat4 ident(){ Mat4 r; for(int i=0;i<4;i++) r.m[i][i]=1.f; return r; }
};
static Mat4 mmul(const Mat4&A,const Mat4&B){
  Mat4 C;
  for(int i=0;i<4;i++) for(int j=0;j<4;j++){ float s=0; for(int k=0;k<4;k++) s+=A.m[i][k]*B.m[k][j]; C.m[i][j]=s; }
  return C;
}
static Mat4 mT(float x,float y,float z){ Mat4 r=Mat4::ident(); r.m[0][3]=x; r.m[1][3]=y; r.m[2][3]=z; return r; }
static Mat4 mS(float x,float y,float z){ Mat4 r=Mat4::ident(); r.m[0][0]=x; r.m[1][1]=y; r.m[2][2]=z; return r; }
static Mat4 mRX(float a){ Mat4 r=Mat4::ident(); float c=cosf(a),s=sinf(a); r.m[1][1]=c; r.m[1][2]=-s; r.m[2][1]=s; r.m[2][2]=c; return r; }
static Mat4 mRY(float a){ Mat4 r=Mat4::ident(); float c=cosf(a),s=sinf(a); r.m[0][0]=c; r.m[0][2]=s; r.m[2][0]=-s; r.m[2][2]=c; return r; }
static Mat4 mRZ(float a){ Mat4 r=Mat4::ident(); float c=cosf(a),s=sinf(a); r.m[0][0]=c; r.m[0][1]=-s; r.m[1][0]=s; r.m[1][1]=c; return r; }
static Vec3 xform(const Mat4&M,const Vec3&v){ // ponto (w=1)
  float x=M.m[0][0]*v.x+M.m[0][1]*v.y+M.m[0][2]*v.z+M.m[0][3];
  float y=M.m[1][0]*v.x+M.m[1][1]*v.y+M.m[1][2]*v.z+M.m[1][3];
  float z=M.m[2][0]*v.x+M.m[2][1]*v.y+M.m[2][2]*v.z+M.m[2][3];
  float w=M.m[3][0]*v.x+M.m[3][1]*v.y+M.m[3][2]*v.z+M.m[3][3];
  return {x/w,y/w,z/w};
}
static Vec3 xvec(const Mat4&M,const Vec3&v){ // vetor (w=0)
  return { M.m[0][0]*v.x+M.m[0][1]*v.y+M.m[0][2]*v.z,
           M.m[1][0]*v.x+M.m[1][1]*v.y+M.m[1][2]*v.z,
           M.m[2][0]*v.x+M.m[2][1]*v.y+M.m[2][2]*v.z };
}
// matriz normal = inversa-transposta do 3x3 (cofactors/det), depois normalizar
static Vec3 xnormal(const Mat4&M,const Vec3&n){
  float a=M.m[0][0],b=M.m[0][1],c=M.m[0][2], d=M.m[1][0],e=M.m[1][1],f=M.m[1][2], g=M.m[2][0],h=M.m[2][1],i=M.m[2][2];
  float A= (e*i-f*h), B=-(d*i-f*g), C= (d*h-e*g);
  float D=-(b*i-c*h), E= (a*i-c*g), F=-(a*h-b*g);
  float G= (b*f-c*e), H=-(a*f-c*d), I= (a*e-b*d);
  float det=a*A+b*B+c*C; if(fabsf(det)<1e-12f) det=1e-12f;
  Vec3 r{ (A*n.x+B*n.y+C*n.z)/det, (D*n.x+E*n.y+F*n.z)/det, (G*n.x+H*n.y+I*n.z)/det };
  return norm(r);
}
static Mat4 mPersp(float fovYdeg,float aspect,float n,float f){
  Mat4 r; float ff=1.0f/tanf(rad(fovYdeg)*0.5f);
  r.m[0][0]=ff/aspect; r.m[1][1]=ff;
  r.m[2][2]=(f+n)/(n-f); r.m[2][3]=2.f*f*n/(n-f);
  r.m[3][2]=-1.f;
  return r;
}
static Mat4 mOrtho(float l,float r,float b,float t,float n,float f){
  Mat4 M=Mat4::ident();
  M.m[0][0]=2.f/(r-l); M.m[0][3]=-(r+l)/(r-l);
  M.m[1][1]=2.f/(t-b); M.m[1][3]=-(t+b)/(t-b);
  M.m[2][2]=-2.f/(f-n); M.m[2][3]=-(f+n)/(f-n);
  return M;
}
static Mat4 mLook(const Vec3&eye,const Vec3&target,const Vec3&up){
  Vec3 fwd=norm(target-eye); Vec3 right=norm(cross(fwd,up)); Vec3 up2=cross(right,fwd);
  Mat4 r=Mat4::ident();
  r.m[0][0]=right.x; r.m[0][1]=right.y; r.m[0][2]=right.z; r.m[0][3]=-dot(right,eye);
  r.m[1][0]=up2.x;   r.m[1][1]=up2.y;   r.m[1][2]=up2.z;   r.m[1][3]=-dot(up2,eye);
  r.m[2][0]=-fwd.x;  r.m[2][1]=-fwd.y;  r.m[2][2]=-fwd.z;  r.m[2][3]=dot(fwd,eye);
  return r;
}

// ---------------- Materiais / Malhas ----------------
struct Material{
  Vec3 albedo{1,1,1};
  Vec3 emissive{0,0,0};
  float spec=0.2f, shin=24.f;
  bool unlit=false, vcolor=false;
};
enum MATI { M_GRASS=0, M_STONE, M_WOOD, M_LEAF1, M_LEAF2, M_LEAF3, M_WHITE,
            M_ROOF1, M_ROOF2, M_ROOF3, M_WALL1, M_WALL2, M_WALL3, M_WALL4, M_WALL5,
            M_WIN, M_LAMP, M_ROBOT, M_ROBOT2, M_FACE, M_EYE, M_CHEST, M_ANT,
            M_STAR, M_GOLD, M_MOUNT, M_SNOW, M_WATER, M_PLAIN, M_TRUNK,
            M_ORB, M_FIREFLY, M_STARFIELD, M_FLOW1, M_FLOW2, M_FLOW3, M_COUNT };
static std::vector<Material> MATS;
static int matIdxColor(float r,float g,float b,float spec=0.15f,float shin=24.f){
  Material m; m.albedo={r,g,b}; m.spec=spec; m.shin=shin; MATS.push_back(m); return (int)MATS.size()-1;
}

struct Mesh{
  std::vector<Vec3> p, n, c;      // posicoes, normais, cores de vertice (opcional)
  std::vector<int> idx;
  bool smooth=true;
};
static void meshPush(Mesh&m,const Vec3&p,const Vec3&n){ m.p.push_back(p); m.n.push_back(n); m.c.push_back({1,1,1}); }
static Mesh makeBox(){
  Mesh m; m.smooth=false;
  const float h=0.5f;
  struct F{ Vec3 nrm; Vec3 v[4]; };
  F faces[6]={
    {{0,0,1},  {{-h,-h, h},{ h,-h, h},{ h, h, h},{-h, h, h}}},
    {{0,0,-1}, {{ h,-h,-h},{-h,-h,-h},{-h, h,-h},{ h, h,-h}}},
    {{1,0,0},  {{ h,-h, h},{ h,-h,-h},{ h, h,-h},{ h, h, h}}},
    {{-1,0,0}, {{-h,-h,-h},{-h,-h, h},{-h, h, h},{-h, h,-h}}},
    {{0,1,0},  {{-h, h, h},{ h, h, h},{ h, h,-h},{-h, h,-h}}},
    {{0,-1,0}, {{-h,-h,-h},{ h,-h,-h},{ h,-h, h},{-h,-h, h}}},
  };
  for(auto&f:faces){ int b=(int)m.p.size(); for(int i=0;i<4;i++) meshPush(m,f.v[i],f.nrm);
    m.idx.insert(m.idx.end(),{b,b+1,b+2,b,b+2,b+3}); }
  return m;
}
static Mesh makeSphere(int w=18,int h=12){
  Mesh m;
  for(int j=0;j<=h;j++){
    float th=PI*j/h, st=sinf(th), ct=cosf(th);
    for(int i=0;i<=w;i++){
      float ph=2*PI*i/w, sp=sinf(ph), cp=cosf(ph);
      Vec3 v{st*cp, ct, st*sp};
      meshPush(m,v,v);
    }
  }
  for(int j=0;j<h;j++) for(int i=0;i<w;i++){
    int a=j*(w+1)+i, b=a+w+1;
    m.idx.insert(m.idx.end(),{a,b,a+1, a+1,b,b+1});
  }
  return m;
}
static Mesh makeCylinder(int seg=16,bool caps=true){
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
static Mesh makeCone(int seg=14){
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
static Mesh makePrism(){ // telhado triangular, base 1x1 (x), altura 1 (y), prof 1 (z)
  Mesh m; m.smooth=false;
  auto tri=[&](Vec3 a,Vec3 b,Vec3 c){
    Vec3 fn=norm(cross(b-a,c-a)); int s=(int)m.p.size();
    meshPush(m,a,fn); meshPush(m,b,fn); meshPush(m,c,fn);
    m.idx.insert(m.idx.end(),{s,s+1,s+2});
  };
  Vec3 A{-0.5f,-0.5f,-0.5f}, B{0.5f,-0.5f,-0.5f}, C{0,0.5f,-0.5f};
  Vec3 A2{-0.5f,-0.5f,0.5f}, B2{0.5f,-0.5f,0.5f}, C2{0,0.5f,0.5f};
  tri(A,B,C);            // fundo (atrás) — normal -z via ordem
  tri(B2,A2,C2);         // frente +z
  tri(A,C,C2); tri(A,C2,A2);   // slope esquerdo
  tri(C,B,B2); tri(C,B2,C2);   // slope direito
  tri(B,A,A2); tri(B,A2,B2);   // base
  return m;
}
static Mesh makeDisc(int seg=26){
  Mesh m; m.smooth=false;
  int c=0; meshPush(m,{0,0,0},{0,1,0});
  for(int i=0;i<=seg;i++){ float a=2*PI*i/seg; meshPush(m,{cosf(a)*0.5f,0,sinf(a)*0.5f},{0,1,0}); }
  for(int i=0;i<seg;i++) m.idx.insert(m.idx.end(),{c,1+i,1+i+1});
  return m;
}
static Mesh makeRing(int seg=30){
  Mesh m; m.smooth=false;
  for(int i=0;i<=seg;i++){
    float a=2*PI*i/seg, ca=cosf(a), sa=sinf(a);
    meshPush(m,{ca*0.34f,0,sa*0.34f},{0,1,0});
    meshPush(m,{ca*0.5f,0,sa*0.5f},{0,1,0});
  }
  for(int i=0;i<seg;i++){ int a=i*2; m.idx.insert(m.idx.end(),{a,a+2,a+1, a+1,a+2,a+3}); }
  return m;
}
static Mesh makeOcta(){
  Mesh m; m.smooth=false;
  Vec3 T{0,1,0}, B{0,-1,0}, P{1,0,0}, N{0,0,1}, Mm{-1,0,0}, S{0,0,-1};
  auto tri=[&](Vec3 a,Vec3 b,Vec3 c){ Vec3 fn=norm(cross(b-a,c-a)); int s=(int)m.p.size();
    meshPush(m,a,fn); meshPush(m,b,fn); meshPush(m,c,fn); m.idx.insert(m.idx.end(),{s,s+1,s+2}); };
  tri(T,P,N); tri(T,N,Mm); tri(T,Mm,S); tri(T,S,P);
  tri(B,N,P); tri(B,Mm,N); tri(B,S,Mm); tri(B,P,S);
  return m;
}

// ---------------- Terreno procedural ----------------
static double terrainH(double x,double z){
  double d=sqrt(x*x+z*z);
  double flat=sstep(9.0,28.0,(float)d);
  double h=sin(x*0.11)*cos(z*0.09)*2.4 + sin(x*0.045+1.7)*cos(z*0.06)*3.2 + sin((x+z)*0.021)*2.2;
  h*=flat;
  h+=sstep(46.0,92.0,(float)d)*7.0;
  // lago: achata perto de (11,7.5)
  double dp=sqrt((x-11.0)*(x-11.0)+(z-7.5)*(z-7.5));
  double ph=0.12*flat;
  if(dp<6.0) h=lerpf((float)ph,(float)h,sstep(2.6,6.0,(float)dp));
  return h;
}
static Vec3 terrainColor(double x,double z,double h){
  double n=sin(x*0.53+sin(z*0.31)*2.0)*sin(z*0.47+1.3);
  Vec3 g1{0.30f,0.58f,0.26f}, g2{0.45f,0.68f,0.30f}, rock{0.50f,0.48,0.46f}, sand{0.82f,0.72,0.5f};
  Vec3 c=mixv(g1,g2,clampf((float)(n*0.5+0.5),0,1));
  c=mixv(c,rock,clampf((float)((h-3.4)/3.0),0,1));
  double dp=sqrt((x-11.0)*(x-11.0)+(z-7.5)*(z-7.5));
  c=mixv(c,sand,clampf((float)((4.2-dp)/1.6),0,1));
  return c;
}

// ---------------- Sopa de triangulos (mundo) ----------------
struct Vtx{ Vec3 p,n,c; };
struct Tri{ Vtx v[3]; int mat; };
static void addPrim(std::vector<Tri>&soup,const Mesh&mesh,const Mat4&M,int mat){
  size_t base=soup.size();
  size_t nt=mesh.idx.size()/3;
  soup.resize(base+nt);
  for(size_t i=0;i<nt;i++){
    Tri&t=soup[base+i]; t.mat=mat;
    for(int k=0;k<3;k++){
      int id=mesh.idx[i*3+k];
      t.v[k].p=xform(M,mesh.p[id]);
      t.v[k].n=xnormal(M,mesh.n[id]);
      t.v[k].c=mesh.c[id];
    }
  }
}
static Mat4 trs(const Vec3&t,const Vec3&rEulerRad,const Vec3&s){
  Mat4 M=mT(t.x,t.y,t.z);
  M=mmul(M,mRY(rEulerRad.y));
  M=mmul(M,mRX(rEulerRad.x));
  M=mmul(M,mRZ(rEulerRad.z));
  M=mmul(M,mS(s.x,s.y,s.z));
  return M;
}

// meshes unitarias globais
static Mesh BOX, SPH, SPH_LO, CYL, CONE, PRISM, DISC, RINGM, OCTA;

// ---------------- Construcao do mundo estatico ----------------
static void initMaterials(){
  MATS.assign(M_COUNT,Material());
  auto set=[&](int i,Vec3 alb,float sp,float sh){ MATS[i].albedo=alb; MATS[i].spec=sp; MATS[i].shin=sh; };
  MATS[M_GRASS].vcolor=true; MATS[M_GRASS].spec=0.04f;
  set(M_STONE,{0.50,0.49,0.52},.08,16);
  set(M_WOOD,{0.42,0.28,0.15},.05,10);
  set(M_TRUNK,{0.36,0.23,0.13},.05,10);
  set(M_LEAF1,{0.24,0.52,0.24},.06,12); set(M_LEAF2,{0.34,0.62,0.27},.06,12); set(M_LEAF3,{0.20,0.44,0.30},.06,12);
  set(M_WHITE,{0.96,0.97,1.0},.10,14);
  set(M_WALL1,{0.92,0.82,0.64},.05,10); set(M_WALL2,{0.94,0.62,0.52},.05,10);
  set(M_WALL3,{0.62,0.85,0.72},.05,10); set(M_WALL4,{0.62,0.76,0.94},.05,10); set(M_WALL5,{0.96,0.80,0.50},.05,10);
  set(M_ROOF1,{0.72,0.32,0.20},.15,20); set(M_ROOF2,{0.32,0.42,0.66},.15,20); set(M_ROOF3,{0.25,0.55,0.55},.15,20);
  MATS[M_WIN].albedo={0.20f,0.16f,0.10f}; MATS[M_WIN].emissive={1.0f,0.72f,0.35f}; MATS[M_WIN].spec=0.4f; MATS[M_WIN].shin=40;
  MATS[M_LAMP].albedo={0.3f,0.3f,0.3f}; MATS[M_LAMP].emissive={1.0f,0.78f,0.45f};
  set(M_ROBOT,{0.16,0.63,0.68},.85,64); set(M_ROBOT2,{0.85,0.88,0.88},.5,40);
  MATS[M_FACE].albedo={0.03f,0.04f,0.06f}; MATS[M_FACE].spec=1.0f; MATS[M_FACE].shin=90;
  MATS[M_EYE].unlit=true; MATS[M_EYE].emissive={0.35f,1.6f,1.7f};
  MATS[M_CHEST].unlit=true; MATS[M_CHEST].emissive={0.4f,1.4f,1.5f};
  MATS[M_ANT].unlit=true; MATS[M_ANT].emissive={1.5f,1.0f,0.35f};
  MATS[M_STAR].unlit=true; MATS[M_STAR].emissive={2.6f,1.8f,0.55f};
  MATS[M_GOLD].albedo={0.95f,0.72f,0.25f}; MATS[M_GOLD].spec=1.0f; MATS[M_GOLD].shin=80; MATS[M_GOLD].emissive={0.35f,0.22f,0.03f};
  set(M_MOUNT,{0.40,0.46,0.60},.03,8); set(M_SNOW,{0.93,0.95,0.99},.08,12);
  MATS[M_WATER].albedo={0.16f,0.38f,0.62f}; MATS[M_WATER].spec=1.3f; MATS[M_WATER].shin=140;
  MATS[M_PLAIN].albedo={0.85f,0.5f,0.25f}; MATS[M_PLAIN].spec=0.4f; MATS[M_PLAIN].shin=32;
  MATS[M_ORB].unlit=true; MATS[M_ORB].emissive={2.2f,1.5f,0.55f};
  MATS[M_FIREFLY].unlit=true; MATS[M_FIREFLY].emissive={1.4f,1.9f,0.5f};
  MATS[M_STARFIELD].unlit=true; MATS[M_STARFIELD].emissive={0,0,0};
  MATS[M_FLOW1].emissive={0.30f,0.06f,0.18f}; MATS[M_FLOW1].albedo={0.92f,0.35f,0.55f};
  MATS[M_FLOW2].emissive={0.28f,0.16f,0.02f}; MATS[M_FLOW2].albedo={0.98f,0.78f,0.30f};
  MATS[M_FLOW3].emissive={0.05f,0.10f,0.30f}; MATS[M_FLOW3].albedo={0.45f,0.55f,0.98f};
}

static void buildWorld(std::vector<Tri>&soup, unsigned seed){
  std::mt19937 rng(seed);
  auto U=[&](float a,float b){ return a+(b-a)*std::uniform_real_distribution<float>(0.f,1.f)(rng); };
  // terreno em grade
  const int SEG=76; const float SIZE=190.f;
  int nv=0; (void)nv;
  std::vector<Vec3> tp, tn, tc;
  for(int j=0;j<=SEG;j++) for(int i=0;i<=SEG;i++){
    double x=-SIZE/2 + SIZE*i/SEG, z=-SIZE/2 + SIZE*j/SEG;
    double h=terrainH(x,z);
    tp.push_back({(float)x,(float)h,(float)z});
    float e=1.2f;
    Vec3 n{ (float)(terrainH(x-e,z)-terrainH(x+e,z)), 2*e, (float)(terrainH(x,z-e)-terrainH(x,z+e)) };
    tn.push_back(norm(n));
    tc.push_back(terrainColor(x,z,h));
  }
  auto TV=[&](int i,int j)->int{ return j*(SEG+1)+i; };
  for(int j=0;j<SEG;j++) for(int i=0;i<SEG;i++){
    int a=TV(i,j), b=TV(i+1,j), c=TV(i,j+1), d=TV(i+1,j+1);
    Tri t1,t2; t1.mat=M_GRASS; t2.mat=M_GRASS;
    auto put=[&](Tri&t,int k,int id){ t.v[k].p=tp[id]; t.v[k].n=tn[id]; t.v[k].c=tc[id]; };
    put(t1,0,a); put(t1,1,c); put(t1,2,b);
    put(t2,0,b); put(t2,1,c); put(t2,2,d);
    soup.push_back(t1); soup.push_back(t2);
  }
  // praca central + caminho anular + pedestal
  addPrim(soup,DISC,trs({0,0.04f,0},{0,0,0},{13,1,13}),M_STONE);
  addPrim(soup,RINGM,trs({0,0.07f,0},{0,0,0},{17,1,17}),M_STONE);
  addPrim(soup,CYL,trs({0,0.30f,0},{0,0,0},{2.3f,0.6f,2.3f}),M_STONE);
  addPrim(soup,CYL,trs({0,0.68f,0},{0,0,0},{1.7f,0.18f,1.7f}),M_WOOD);
  // casas ao redor da praca
  const int wallM[5]={M_WALL1,M_WALL2,M_WALL3,M_WALL4,M_WALL5};
  const int roofM[3]={M_ROOF1,M_ROOF2,M_ROOF3};
  float houseAng[6]={18,78,138,198,258,318};
  for(int hi=0;hi<6;hi++){
    float ang=rad(houseAng[hi]);
    float R=13.5f + (hi%2)*2.0f;
    Vec3 pos{cosf(ang)*R, 0, sinf(ang)*R};
    pos.y=(float)terrainH(pos.x,pos.z);
    float yaw=-ang-PI/2; // fachada (+Z local) voltada ao centro da praca
    Vec3 fwd{sinf(yaw),0,cosf(yaw)};
    float w=U(3.0f,3.8f), hgt=U(2.4f,3.0f), d=U(2.8f,3.4f);
    int wm=wallM[hi%5], rm=roofM[hi%3];
    Mat4 base=mmul(mT(pos.x,pos.y,pos.z), mRY(yaw));
    addPrim(soup,BOX,mmul(base,mmul(mT(0,hgt/2,0),mS(w,hgt,d))),wm);
    addPrim(soup,PRISM,mmul(base,mmul(mT(0,hgt+0.65f,0),mS(w+0.7f,1.5f,d+0.7f))),rm);
    // porta (afinada na fachada +z local)
    addPrim(soup,BOX,mmul(base,mmul(mT(0,0.75f,d/2+0.03f),mS(0.85f,1.5f,0.08f))),M_WOOD);
    // janelas emissivas
    auto win=[&](float lx,float ly){
      addPrim(soup,BOX,mmul(base,mmul(mT(lx,ly,d/2+0.03f),mS(0.55f,0.65f,0.07f))),M_WIN);
    };
    win(-w*0.28f,hgt*0.62f); win(w*0.28f,hgt*0.62f);
    addPrim(soup,BOX,mmul(base,mmul(mT(w*0.32f,hgt+0.9f,0),mS(0.42f,0.8f,0.42f))),M_STONE); // chamine
    (void)fwd;
  }
  // arvores (tronco + copa esferica ou pinheiro cone)
  for(int i=0;i<26;i++){
    float ang=U(0,2*PI), R=U(9.5f,44.f);
    if(R>7.5f && R<13.f) R=13.f+U(0.f,5.f); // faixa orbital livre p/ camera do mini
    Vec3 pos{cosf(ang)*R,0,sinf(ang)*R};
    if(sqrtf((pos.x-11)*(pos.x-11)+(pos.z-7.5f)*(pos.z-7.5f))<5.f) continue;
    pos.y=(float)terrainH(pos.x,pos.z)-0.08f;
    float th=U(1.6f,2.8f), yaw=U(0,2*PI);
    int lm = (i%3==0?M_LEAF1:(i%3==1?M_LEAF2:M_LEAF3));
    Mat4 base=mmul(mT(pos.x,pos.y,pos.z),mRY(yaw));
    addPrim(soup,CYL,mmul(base,mmul(mT(0,th*0.32f,0),mS(0.30f,th*0.64f,0.30f))),M_TRUNK);
    if(i%4==3){ // pinheiro
      addPrim(soup,CONE,mmul(base,mmul(mT(0,th*0.85f,0),mS(2.2f,th*1.15f,2.2f))),M_LEAF3);
      addPrim(soup,CONE,mmul(base,mmul(mT(0,th*1.35f,0),mS(1.5f,th*0.95f,1.5f))),M_LEAF3);
    }else{
      float cr=U(1.1f,1.7f);
      addPrim(soup,SPH,mmul(base,mmul(mT(0,th+cr*0.55f,0),mS(cr,cr*0.92f,cr))),lm);
      addPrim(soup,SPH,mmul(base,mmul(mT(cr*0.55f,th+cr*0.25f,cr*0.3f),mS(cr*0.7f,cr*0.62f,cr*0.7f))),lm);
      addPrim(soup,SPH,mmul(base,mmul(mT(-cr*0.5f,th+cr*0.3f,-cr*0.35f),mS(cr*0.62f,cr*0.55f,cr*0.62f))),lm);
    }
  }
  // postes de luz da praca
  for(int i=0;i<4;i++){
    float ang=rad(45.f+90*i);
    Vec3 pos{cosf(ang)*5.6f,0.05f,sinf(ang)*5.6f};
    Mat4 base=mT(pos.x,pos.y,pos.z);
    addPrim(soup,CYL,mmul(base,mmul(mT(0,1.25f,0),mS(0.09f,2.5f,0.09f))),M_WOOD);
    addPrim(soup,SPH_LO,mmul(base,mmul(mT(0,2.58f,0),mS(0.21f,0.24f,0.21f))),M_LAMP);
  }
  // canteiro de flores ao redor do pedestal
  for(int i=0;i<30;i++){
    float ang=2*PI*i/30 + U(-0.06f,0.06f);
    float R=U(3.1f,3.9f);
    Vec3 pos{cosf(ang)*R,0.05f,sinf(ang)*R};
    Mat4 base=mT(pos.x,pos.y,pos.z);
    addPrim(soup,CYL,mmul(base,mmul(mT(0,0.16f,0),mS(0.035f,0.32f,0.035f))),M_LEAF2);
    int fm = (i%3==0?M_FLOW1:(i%3==1?M_FLOW2:M_FLOW3));
    addPrim(soup,SPH_LO,mmul(base,mmul(mT(0,0.38f,0),mS(0.13f,0.11f,0.13f))),fm);
  }
  // lago
  addPrim(soup,DISC,trs({11,0.16f,7.5f},{0,0,0},{5.2f,1,5.2f}),M_WATER);
  // montanhas distantes + neve
  for(int i=0;i<10;i++){
    float ang=2*PI*i/10 + U(-0.15f,0.15f);
    float R=U(72.f,95.f);
    Vec3 pos{cosf(ang)*R, -2.0f, sinf(ang)*R};
    float mh=U(20.f,34.f), mw=U(20.f,30.f);
    Mat4 base=mmul(mT(pos.x,pos.y,pos.z),mRY(U(0,PI)));
    addPrim(soup,CONE,mmul(base,mmul(mT(0,mh/2,0),mS(mw,mh,mw))),M_MOUNT);
    addPrim(soup,CONE,mmul(base,mmul(mT(0,mh*0.88f,0),mS(mw*0.36f,mh*0.24f,mw*0.36f))),M_SNOW);
  }
  // campo de estrelas (esferas distantes, brilho controlado pela preset)
  for(int i=0;i<160;i++){
    float az=U(0,2*PI), el=rad(U(8.f,80.f));
    float R=320.f;
    Vec3 pos{cosf(el)*cosf(az)*R, sinf(el)*R, cosf(el)*sinf(az)*R};
    float s=U(0.50f,0.95f);
    addPrim(soup,OCTA,mmul(mT(pos.x,pos.y,pos.z),mS(s,s,s)),M_STARFIELD);
  }
}

// ---------------- Ceu / presets de iluminacao ----------------
struct Preset{
  Vec3 top, hor, sunCol, hemiSky, hemiGnd;
  float fogD=0.006f, sunI=1.2f, ambI=0.5f, az=30.f, el=45.f, starI=0.f, winI=0.2f;
  Vec3 discCol{1,1,1}; float discR=1.0f, rimI=0.35f;
};
static Preset P_DAY = {{0.20f,0.46f,0.86f},{0.72f,0.87f,1.00f},{1.00f,0.95f,0.85f},{0.45f,0.55f,0.75f},{0.38f,0.32f,0.20f},
                       0.0050f,1.35f,0.48f,35.f,52.f,0.f,0.15f,{1.0f,0.97f,0.90f},1.0f,0.30f};
static Preset P_DUSK= {{0.17f,0.17f,0.40f},{1.00f,0.55f,0.30f},{1.00f,0.55f,0.30f},{0.32f,0.29f,0.47f},{0.26f,0.18f,0.13f},
                       0.0050f,1.35f,0.46f,-60.f,9.f,0.25f,0.85f,{1.0f,0.62f,0.38f},1.35f,0.55f};
static Preset P_NIGHT={{0.015f,0.03f,0.09f},{0.09f,0.13f,0.26f},{0.55f,0.66f,0.92f},{0.11f,0.13f,0.22f},{0.05f,0.05f,0.09f},
                       0.0070f,0.55f,0.48f,140.f,38.f,1.0f,1.0f,{0.82f,0.87f,1.0f},0.62f,0.65f};
static Preset P_DAWN = {{0.25f,0.39f,0.68f},{1.00f,0.73f,0.46f},{1.00f,0.76f,0.52f},{0.36f,0.39f,0.52f},{0.28f,0.22f,0.15f},
                        0.0060f,1.20f,0.52f,80.f,13.f,0.08f,0.5f,{1.0f,0.80f,0.58f},1.15f,0.50f};
static Preset lerpPreset(const Preset&a,const Preset&b,float t){
  Preset r;
  r.top=mixv(a.top,b.top,t); r.hor=mixv(a.hor,b.hor,t); r.sunCol=mixv(a.sunCol,b.sunCol,t);
  r.hemiSky=mixv(a.hemiSky,b.hemiSky,t); r.hemiGnd=mixv(a.hemiGnd,b.hemiGnd,t);
  r.fogD=lerpf(a.fogD,b.fogD,t); r.sunI=lerpf(a.sunI,b.sunI,t); r.ambI=lerpf(a.ambI,b.ambI,t);
  r.az=lerpf(a.az,b.az,t); r.el=lerpf(a.el,b.el,t); r.starI=lerpf(a.starI,b.starI,t); r.winI=lerpf(a.winI,b.winI,t);
  r.discCol=mixv(a.discCol,b.discCol,t); r.discR=lerpf(a.discR,b.discR,t); r.rimI=lerpf(a.rimI,b.rimI,t);
  return r;
}
static Vec3 sunDirOf(const Preset&p){
  float az=rad(p.az), el=rad(p.el);
  return norm(Vec3{cosf(el)*sinf(az), sinf(el), -cosf(el)*cosf(az)});
}

// ---------------- Robozinho BIBO ----------------
struct Pose{
  float bobY=0, armLx=0, armLz=0.12f, armRx=0, armRz=-0.12f;
  float legLx=0, legRx=0, headYaw=0, headPitch=0, headRoll=0;
  float eyeSY=1.0f, mouthW=0.20f, chestI=1.3f;
  Vec3 antCol{1.5f,1.0f,0.35f};
};
static void addRobot(std::vector<Tri>&soup,const Vec3&groundPos,float yaw,const Pose&po){
  Mat4 C=mmul(mT(groundPos.x,groundPos.y+po.bobY,groundPos.z), mRY(yaw));
  auto P=[&](const Mesh&mesh,const Mat4&M,int mat){ addPrim(soup,mesh,M,mat); };
  // pernas (pivot no quadril y=0.62)
  for(int s=-1;s<=1;s+=2){
    float sw = (s<0? po.legLx : po.legRx);
    Mat4 leg=mmul(C, mmul(mT(0.17f*s,0.62f,0), mRX(sw)));
    P(CYL, mmul(leg, mmul(mT(0,-0.27f,0), mS(0.15f,0.54f,0.15f))), M_ROBOT2);
    P(BOX, mmul(leg, mmul(mT(0,-0.57f,0.05f), mS(0.21f,0.10f,0.32f))), M_PLAIN);
  }
  // corpo
  P(BOX, mmul(C, mmul(mT(0,0.98f,0), mS(0.74f,0.80f,0.52f))), M_ROBOT);
  P(SPH, mmul(C, mmul(mT(0,0.94f,0.20f), mS(0.26f,0.30f,0.16f))), M_ROBOT2); // barriguinha
  P(BOX, mmul(C, mmul(mT(0,1.02f,-0.34f), mS(0.50f,0.60f,0.22f))), M_PLAIN); // mochila
  // bracos (pivot no ombro)
  for(int s=-1;s<=1;s+=2){
    float ax=(s<0?po.armLx:po.armRx), az=(s<0?po.armLz:po.armRz);
    Mat4 arm=mmul(C, mmul(mT(0.47f*s,1.26f,0), mmul(mRZ(az), mRX(ax))));
    P(CYL, mmul(arm, mmul(mT(0,-0.25f,0), mS(0.13f,0.50f,0.13f))), M_ROBOT);
    P(SPH_LO, mmul(arm, mmul(mT(0,-0.54f,0), mS(0.12f,0.12f,0.12f))), M_ROBOT2);
  }
  // pescoco + cabeca
  P(CYL, mmul(C, mmul(mT(0,1.44f,0), mS(0.16f,0.16f,0.16f))), M_ROBOT2);
  Mat4 H=mmul(C, mmul(mT(0,1.56f,0), mmul(mRY(po.headYaw), mmul(mRZ(po.headRoll), mRX(po.headPitch)))));
  P(BOX, mmul(H, mmul(mT(0,0.18f,0), mS(0.80f,0.64f,0.66f))), M_ROBOT);
  P(BOX, mmul(H, mmul(mT(0,0.16f,0.34f), mS(0.68f,0.50f,0.05f))), M_FACE);
  P(SPH_LO, mmul(H, mmul(mT(-0.17f,0.22f,0.375f), mS(0.085f,0.13f*po.eyeSY,0.035f))), M_EYE);
  P(SPH_LO, mmul(H, mmul(mT( 0.17f,0.22f,0.375f), mS(0.085f,0.13f*po.eyeSY,0.035f))), M_EYE);
  P(BOX, mmul(H, mmul(mT(0,0.03f,0.375f), mS(po.mouthW,0.035f,0.02f))), M_EYE);
  for(int s=-1;s<=1;s+=2)
    P(CYL, mmul(H, mmul(mT(0.45f*s,0.18f,0), mmul(mRZ(PI/2), mS(0.11f,0.10f,0.11f)))), M_PLAIN);
  P(CYL, mmul(H, mmul(mT(0,0.60f,0), mS(0.035f,0.30f,0.035f))), M_ROBOT2);
  P(SPH_LO, mmul(H, mmul(mT(0,0.80f,0), mS(0.095f,0.095f,0.095f))), M_ANT);
  // luz do peito (material alterado por frame)
  P(SPH_LO, mmul(C, mmul(mT(0,1.14f,0.30f), mS(0.105f,0.105f,0.07f))), M_CHEST);
}
static Pose poseForMode(int mode,float t,float tScene){
  Pose po;
  float w1=sinf(t*2*PI*1.15f);            // balanco idle ~1.15 Hz
  float blink = (fmodf(t,3.4f)<0.12f)? 0.15f:1.0f;
  po.eyeSY=blink;
  switch(mode){
    case 0: // idle
      po.bobY=0.025f*w1; po.armLz=-0.14f-0.05f*w1; po.armRz=0.14f+0.05f*w1;
      po.headRoll=0.06f*sinf(t*1.3f); po.headYaw=0.18f*sinf(t*0.7f); po.mouthW=0.16f;
      break;
    case 1: // andar
      { float ph=2*PI*1.7f*t;
        po.bobY=0.05f*fabsf(sinf(ph));
        po.legLx=0.55f*sinf(ph); po.legRx=0.55f*sinf(ph+PI);
        po.armLx=0.45f*sinf(ph+PI); po.armRx=0.45f*sinf(ph);
        po.armLz=0.18f; po.armRz=-0.18f; po.headPitch=0.06f; po.mouthW=0.18f; }
      break;
    case 2: // acenar
      po.bobY=0.02f*w1;
      po.armRz=2.55f+0.28f*sinf(t*7.0f); po.armRx=0.15f;
      po.armLz=-0.20f; po.headRoll=-0.14f; po.headYaw=-0.10f; po.mouthW=0.26f;
      po.eyeSY = (fmodf(t,2.2f)<0.12f)?0.15f:1.0f;
      break;
    case 3: // comemorar / pular
      { float ph=2*PI*1.25f*t;
        po.bobY=0.34f*fabsf(sinf(ph));
        po.armLz=-2.45f-0.15f*sinf(ph*2); po.armRz=2.45f+0.15f*sinf(ph*2);
        po.legLx=0.18f; po.legRx=0.18f; po.headPitch=-0.10f; po.mouthW=0.30f; }
      break;
    case 4: // carregar a estrela nos bracos
      po.bobY=0.02f*w1;
      po.armLx=-1.85f; po.armRx=-1.85f; po.armLz=0.30f; po.armRz=-0.30f;
      po.headPitch=0.22f; po.mouthW=0.22f;
      break;
    case 5: // dormir / sonhar (cabeca baixa, antena fraca)
      po.headPitch=0.34f; po.headRoll=0.18f;
      po.armLz=0.08f; po.armRz=-0.08f; po.eyeSY=0.12f; po.mouthW=0.08f;
      po.bobY=0.012f*sinf(t*2*PI*0.45f);
      break;
    default: break;
  }
  (void)tScene;
  return po;
}

// ---------------- Rasterizador ----------------
struct ScreenVtx{
  float x,y,z;      // tela (px), z ndc
  float invW;
  Vec3 wp, wn, wc;  // mundo / normal / cor (pre-interpolacao: guardar /w na interpolacao)
};
struct CB{
  int W=720,H=1280;
  std::vector<uint8_t> fb;
  std::vector<float> zb;
  Mat4 vp;      // view*proj
  Mat4 lightVP; // luz*ortho
  Vec3 camPos;
  Preset pr;
  bool shadows=true;
  std::vector<float> shadowMap; int shW=1024, shH=1024;
};
static CB* G=nullptr;
static std::atomic<int> g_threadBands{1};

// clip de poligono em espaco clip contra os 6 planos do frustum
static bool clipPlaneDist(const float v[4],int plane,float&d){
  // planos: -w<=x<=w etc. distancia >=0 dentro
  switch(plane){
    case 0: d=v[3]+v[0]; break; case 1: d=v[3]-v[0]; break;
    case 2: d=v[3]+v[1]; break; case 3: d=v[3]-v[1]; break;
    case 4: d=v[3]+v[2]; break; default: d=v[3]-v[2]; break;
  }
  return d>=-1e-6f;
}
struct ClipVtx{
  float c[4];
  Vec3 wp,wn,wc;
};
// clipping Sutherland-Hodgman em arrays fixos (sem alocacao por triangulo)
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
static float edgeFn(float ax,float ay,float bx,float by,float px,float py){
  return (px-ax)*(by-ay)-(py-ay)*(bx-ax);
}
// rasteriza um triangulo de tela no intervalo de linhas [y0,y1)
static void rasterTri(const ScreenVtx& A,const ScreenVtx& B,const ScreenVtx& C,int mat,int y0,int y1){
  CB&cb=*G;
  float minx=std::min({A.x,B.x,C.x}), maxx=std::max({A.x,B.x,C.x});
  float miny=std::min({A.y,B.y,C.y}), maxy=std::max({A.y,B.y,C.y});
  int x0=(int)fmaxf(0,floorf(minx)), x1=(int)fminf(cb.W-1,ceilf(maxx));
  int yy0=(int)fmaxf(y0,floorf(miny)), yy1=(int)fminf(y1-1,ceilf(maxy));
  if(x1<x0||yy1<yy0) return;
  float denom=edgeFn(A.x,A.y,B.x,B.y,C.x,C.y);
  if(fabsf(denom)<1e-9f) return;
  const Material&mt=MATS[mat];
  const Preset&pr=cb.pr;
  Vec3 sunDir=sunDirOf(pr);
  Vec3 rimDir=norm(Vec3{-sunDir.x,0.35f,-sunDir.z});
  for(int y=yy0;y<=yy1;y++){
    float py=y+0.5f;
    for(int x=x0;x<=x1;x++){
      float px=x+0.5f;
      float wA=edgeFn(B.x,B.y,C.x,C.y,px,py)/denom;
      float wB=edgeFn(C.x,C.y,A.x,A.y,px,py)/denom;
      float wC=1.f-wA-wB;
      if(wA<-0.001f||wB<-0.001f||wC<-0.001f) continue;
      float invW=wA*A.invW+wB*B.invW+wC*C.invW;
      float w=1.f/invW;
      float z=(wA*A.z*A.invW+wB*B.z*B.invW+wC*C.z*C.invW)*w;
      int pi=y*cb.W+x;
      if(z>=cb.zb[pi]) continue;
      cb.zb[pi]=z;
      Vec3 wp{(wA*A.wp.x*A.invW+wB*B.wp.x*B.invW+wC*C.wp.x*C.invW)*w,
              (wA*A.wp.y*A.invW+wB*B.wp.y*B.invW+wC*C.wp.y*C.invW)*w,
              (wA*A.wp.z*A.invW+wB*B.wp.z*B.invW+wC*C.wp.z*C.invW)*w};
      Vec3 N{ (wA*A.wn.x*A.invW+wB*B.wn.x*B.invW+wC*C.wn.x*C.invW)*w,
              (wA*A.wn.y*A.invW+wB*B.wn.y*B.invW+wC*C.wn.y*C.invW)*w,
              (wA*A.wn.z*A.invW+wB*B.wn.z*B.invW+wC*C.wn.z*C.invW)*w };
      N=norm(N);
      Vec3 vc{(wA*A.wc.x*A.invW+wB*B.wc.x*B.invW+wC*C.wc.x*C.invW)*w,
              (wA*A.wc.y*A.invW+wB*B.wc.y*B.invW+wC*C.wc.y*C.invW)*w,
              (wA*A.wc.z*A.invW+wB*B.wc.z*B.invW+wC*C.wc.z*C.invW)*w};
      Vec3 V=norm(cb.camPos-wp);
      if(dot(N,V)<0) N=N*(-1.f);
      Vec3 alb = mt.vcolor? vc*mt.albedo : mt.albedo;
      Vec3 col=mt.emissive;
      if(!mt.unlit){
        // sombra (PCF 3x3)
        float shadow=1.f;
        if(cb.shadows){
          Vec3 sp=wp+N*0.03f;
          float lx=cb.lightVP.m[0][0]*sp.x+cb.lightVP.m[0][1]*sp.y+cb.lightVP.m[0][2]*sp.z+cb.lightVP.m[0][3];
          float ly=cb.lightVP.m[1][0]*sp.x+cb.lightVP.m[1][1]*sp.y+cb.lightVP.m[1][2]*sp.z+cb.lightVP.m[1][3];
          float lz=cb.lightVP.m[2][0]*sp.x+cb.lightVP.m[2][1]*sp.y+cb.lightVP.m[2][2]*sp.z+cb.lightVP.m[2][3];
          float lw=cb.lightVP.m[3][0]*sp.x+cb.lightVP.m[3][1]*sp.y+cb.lightVP.m[3][2]*sp.z+cb.lightVP.m[3][3];
          float su=(lx/lw*0.5f+0.5f), sv=(ly/lw*0.5f+0.5f), sd=(lz/lw*0.5f+0.5f);
          if(su>0.f&&su<1.f&&sv>0.f&&sv<1.f&&sd>0.f&&sd<1.f){
            float bias=0.0016f+0.0012f*(1.f-fmaxf(dot(N,sunDir),0.f));
            int lit=0;
            for(int oy=-1;oy<=1;oy++) for(int ox=-1;ox<=1;ox++){
              int tx=(int)((su+ox*1.6f/cb.shW)*cb.shW), ty=(int)((sv+oy*1.6f/cb.shH)*cb.shH);
              if(tx<0||ty<0||tx>=cb.shW||ty>=cb.shH){ lit++; continue; }
              float stored=cb.shadowMap[ty*cb.shW+tx];
              if(sd-bias<=stored) lit++;
            }
            shadow=lit/9.f;
          }
        }
        float ndl=fmaxf(dot(N,sunDir),0.f);
        Vec3 key=pr.sunCol*(pr.sunI*ndl*shadow);
        Vec3 hemi=mixv(pr.hemiGnd,pr.hemiSky,clampf(N.y*0.5f+0.5f,0,1))*pr.ambI;
        col=col+alb*(key+hemi);
        // especular Blinn-Phong
        Vec3 H=norm(sunDir+V);
        float ndh=fmaxf(dot(N,H),0.f);
        col=col+pr.sunCol*(powf(ndh,mt.shin)*mt.spec*pr.sunI*shadow);
        // rim light (fresnel)
        float fres=powf(1.f-fmaxf(dot(N,V),0.f),3.f);
        float rimAmt=fres*clampf(dot(N,rimDir)*0.6f+0.55f,0.f,1.f);
        col=col+mixv(pr.hor,pr.sunCol,0.35f)*(rimAmt*pr.rimI);
      }
      // fog de profundidade (materiais unlit — estrelas/emissivos — nao sofrem fog)
      if(!mt.unlit){
        float depth=len(wp-cb.camPos);
        float fogF=1.f-expf(-pr.fogD*depth*0.75f);
        col=mixv(col,pr.hor,clampf(fogF,0.f,0.85f));
      }
      // gamma 2.2 + quantizacao
      uint8_t*dst=&cb.fb[pi*3];
      dst[0]=(uint8_t)(255.f*clampf(powf(fmaxf(col.x,0.f),1.f/2.2f),0,1));
      dst[1]=(uint8_t)(255.f*clampf(powf(fmaxf(col.y,0.f),1.f/2.2f),0,1));
      dst[2]=(uint8_t)(255.f*clampf(powf(fmaxf(col.z,0.f),1.f/2.2f),0,1));
    }
  }
}
static ScreenVtx toScreen(const ClipVtx&v,int W,int H){
  float iw=1.f/v.c[3];
  ScreenVtx s;
  s.x=(v.c[0]*iw*0.5f+0.5f)*W;
  s.y=(1.f-(v.c[1]*iw*0.5f+0.5f))*H;
  s.z=v.c[2]*iw;
  s.invW=iw; s.wp=v.wp; s.wn=v.wn; s.wc=v.wc;
  return s;
}
static void renderColorBand(const std::vector<Tri>&soup,int y0,int y1){
  ClipVtx poly[18];
  for(const Tri&t:soup){
    if(t.mat==M_STARFIELD && G->pr.starI<0.03f) continue; // ceu diurno: estrelas invisiveis
    int n=clipTriTo(G->vp,t,poly);
    if(n<3) continue;
    ScreenVtx s0=toScreen(poly[0],G->W,G->H);
    for(int i=1;i+1<n;i++){
      ScreenVtx s1=toScreen(poly[i],G->W,G->H);
      ScreenVtx s2=toScreen(poly[i+1],G->W,G->H);
      rasterTri(s0,s1,s2,t.mat,y0,y1);
    }
  }
}
// shadow map: rasteriza profundidade da luz
static void renderShadow(const std::vector<Tri>&soup,const Mat4&lightVP){
  CB&cb=*G;
  std::fill(cb.shadowMap.begin(),cb.shadowMap.end(),2.0f);
  ClipVtx poly[18];
  int SW=cb.shW, SH=cb.shH;
  for(const Tri&t:soup){
    int n=clipTriTo(lightVP,t,poly);
    if(n<3) continue;
    for(int i=1;i+1<n;i++){
      float sx[3],sy[3],sz[3];
      const ClipVtx* vv[3]={&poly[0],&poly[i],&poly[i+1]};
      for(int k=0;k<3;k++){
        float iw=1.f/vv[k]->c[3];
        sx[k]=(vv[k]->c[0]*iw*0.5f+0.5f)*SW;
        sy[k]=(1.f-(vv[k]->c[1]*iw*0.5f+0.5f))*SH;
        sz[k]=vv[k]->c[2]*iw*0.5f+0.5f;
      }
      float minx=std::min({sx[0],sx[1],sx[2]}), maxx=std::max({sx[0],sx[1],sx[2]});
      float miny=std::min({sy[0],sy[1],sy[2]}), maxy=std::max({sy[0],sy[1],sy[2]});
      int x0=(int)fmaxf(0,floorf(minx)), x1=(int)fminf(SW-1,ceilf(maxx));
      int y0=(int)fmaxf(0,floorf(miny)), y1=(int)fminf(SH-1,ceilf(maxy));
      float denom=edgeFn(sx[0],sy[0],sx[1],sy[1],sx[2],sy[2]);
      if(fabsf(denom)<1e-9f) continue;
      for(int y=y0;y<=y1;y++) for(int x=x0;x<=x1;x++){
        float px=x+0.5f, py=y+0.5f;
        float wA=edgeFn(sx[1],sy[1],sx[2],sy[2],px,py)/denom;
        float wB=edgeFn(sx[2],sy[2],sx[0],sy[0],px,py)/denom;
        float wC=1.f-wA-wB;
        if(wA<-0.001f||wB<-0.001f||wC<-0.001f) continue;
        float d=wA*sz[0]+wB*sz[1]+wC*sz[2];
        int pi=y*SW+x;
        if(d<cb.shadowMap[pi]) cb.shadowMap[pi]=d;
      }
    }
  }
}
static void fillSky(float fovYdeg,const Vec3&camPos){
  CB&cb=*G; const Preset&pr=cb.pr;
  float tanH=tanf(rad(fovYdeg)*0.5f);
  for(int y=0;y<cb.H;y++){
    float ndcY=1.f-(y+0.5f)/cb.H*2.f;
    float dirY=ndcY*tanH; // aprox: direcao Y do raio
    Vec3 base;
    if(dirY>=0) base=mixv(pr.hor,pr.top,powf(clampf(dirY*1.9f,0,1),0.72f));
    else base=mixv(pr.hor,pr.hor*0.72f,clampf(-dirY*2.2f,0,1));
    uint8_t r=(uint8_t)(255.f*clampf(powf(fmaxf(base.x,0.f),1.f/2.2f),0,1));
    uint8_t g=(uint8_t)(255.f*clampf(powf(fmaxf(base.y,0.f),1.f/2.2f),0,1));
    uint8_t b=(uint8_t)(255.f*clampf(powf(fmaxf(base.z,0.f),1.f/2.2f),0,1));
    uint8_t* row=&cb.fb[y*cb.W*3];
    for(int x=0;x<cb.W;x++){ row[x*3]=r; row[x*3+1]=g; row[x*3+2]=b; }
  }
  // disco solar/lunar + brilho na projecao da direcao da luz
  Vec3 sd=sunDirOf(pr);
  Vec3 pt=camPos+sd*200.f;
  Vec3 cs=xform(cb.vp,pt); // ndc aprox (xform divide por w)
  // recomputa corretamente:
  float cx=cb.vp.m[0][0]*pt.x+cb.vp.m[0][1]*pt.y+cb.vp.m[0][2]*pt.z+cb.vp.m[0][3];
  float cy=cb.vp.m[1][0]*pt.x+cb.vp.m[1][1]*pt.y+cb.vp.m[1][2]*pt.z+cb.vp.m[1][3];
  float cw=cb.vp.m[3][0]*pt.x+cb.vp.m[3][1]*pt.y+cb.vp.m[3][2]*pt.z+cb.vp.m[3][3];
  (void)cs;
  if(cw<=0) return;
  float sunX=(cx/cw*0.5f+0.5f)*cb.W;
  float sunY=(1.f-(cy/cw*0.5f+0.5f))*cb.H;
  float discR=pr.discR*cb.H*0.020f;
  float glowR=discR*7.f;
  int x0=(int)fmaxf(0,sunX-glowR), x1=(int)fminf(cb.W-1,sunX+glowR);
  int y0=(int)fmaxf(0,sunY-glowR), y1=(int)fminf(cb.H-1,sunY+glowR);
  for(int y=y0;y<=y1;y++) for(int x=x0;x<=x1;x++){
    float d=sqrtf((x+0.5f-sunX)*(x+0.5f-sunX)+(y+0.5f-sunY)*(y+0.5f-sunY));
    Vec3 add{0,0,0};
    if(d<discR) add=pr.discCol*1.6f;
    else add=pr.discCol*(expf(-(d-discR)*(d-discR)/(2.f*discR*discR*2.2f))*0.5f*pr.sunI);
    if(add.x==0&&add.y==0&&add.z==0) continue;
    uint8_t*dst=&cb.fb[(y*cb.W+x)*3];
    // le de volta aproximado (inverso do gamma) e soma
    auto ung=[&](uint8_t v){ float f=v/255.f; return powf(f,2.2f); };
    Vec3 cur{ung(dst[0]),ung(dst[1]),ung(dst[2])};
    Vec3 nc=cur+add;
    dst[0]=(uint8_t)(255.f*clampf(powf(fmaxf(nc.x,0.f),1.f/2.2f),0,1));
    dst[1]=(uint8_t)(255.f*clampf(powf(fmaxf(nc.y,0.f),1.f/2.2f),0,1));
    dst[2]=(uint8_t)(255.f*clampf(powf(fmaxf(nc.z,0.f),1.f/2.2f),0,1));
  }
}
static void renderFrame(CB&cb,const std::vector<Tri>&soup,float fovY){
  G=&cb;
  cb.fb.assign((size_t)cb.W*cb.H*3,0);
  cb.zb.assign((size_t)cb.W*cb.H,2.0f);
  fillSky(fovY,cb.camPos);
  if(cb.shadows){
    Vec3 sd=sunDirOf(cb.pr);
    Vec3 lightPos=sd*95.f;
    Mat4 lv=mLook(lightPos,{0,0,0},{0,1,0});
    Mat4 lo=mOrtho(-42,42,-42,42,10,200);
    cb.lightVP=mmul(lo,lv);
    renderShadow(soup,cb.lightVP);
  }
  int bands=g_threadBands.load();
  if(bands<=1){
    renderColorBand(soup,0,cb.H);
  }else{
    std::vector<std::thread> th;
    for(int i=1;i<bands;i++){
      int y0=cb.H*i/bands, y1=cb.H*(i+1)/bands;
      th.emplace_back([&,y0,y1]{ renderColorBand(soup,y0,y1); });
    }
    renderColorBand(soup,0,cb.H/bands);
    for(auto&t:th) t.join();
  }
}

// ---------------- Cenas: producao principal (config) ----------------
struct SceneCfg{
  float t0=0,t1=1; int sky=0;
  Vec3 camP0,camT0,camP1,camT1;
  int charMode=0; Vec3 charP0,charP1; float yaw0=0,yaw1=0;
  int starMode=0;
  float starPh0=0, starPh1=1; // fase da ascensao (opcionais na config)
};
static std::vector<SceneCfg> loadScenes(const char*path){
  std::vector<SceneCfg> out;
  FILE*f=fopen(path,"r");
  if(!f){ fprintf(stderr,"ERRO: nao abriu config %s\n",path); exit(2); }
  char line[2048];
  auto presOf=[&](int i)->Preset{ return i==1?P_DUSK:(i==2?P_NIGHT:(i==3?P_DAWN:P_DAY)); };
  (void)presOf;
  while(fgets(line,sizeof(line),f)){
    if(line[0]=='#'||line[0]=='\n'||line[0]=='\0') continue;
    std::stringstream ss(line);
    std::string tok; ss>>tok; if(tok!="scene") continue;
    SceneCfg s;
    ss>>s.t0>>s.t1>>s.sky;
    ss>>s.camP0.x>>s.camP0.y>>s.camP0.z>>s.camT0.x>>s.camT0.y>>s.camT0.z;
    ss>>s.camP1.x>>s.camP1.y>>s.camP1.z>>s.camT1.x>>s.camT1.y>>s.camT1.z;
    ss>>s.charMode;
    ss>>s.charP0.x>>s.charP0.z>>s.yaw0;
    ss>>s.charP1.x>>s.charP1.z>>s.yaw1;
    ss>>s.starMode;
    { float ph0,ph1; if(ss>>ph0>>ph1){ s.starPh0=ph0; s.starPh1=ph1; } }
    s.charP0.y=(float)terrainH(s.charP0.x,s.charP0.z);
    s.charP1.y=(float)terrainH(s.charP1.x,s.charP1.z);
    out.push_back(s);
  }
  fclose(f);
  return out;
}
static Preset presetById(int id){ return id==1?P_DUSK:(id==2?P_NIGHT:(id==3?P_DAWN:P_DAY)); }

struct FrameState{
  Vec3 camPos, camTgt; Preset pr;
  Vec3 charPos; float charYaw; int charMode;
  int starMode; float starBright; Vec3 starPos;
  float sceneT; // tempo dentro da cena
  float tNorm;  // 0..1 na cena
};

static void addClouds(std::vector<Tri>&soup,float t,float speed,int seed,int count){
  std::mt19937 rng(seed);
  auto U=[&](float a,float b){ return a+(b-a)*std::uniform_real_distribution<float>(0.f,1.f)(rng); };
  for(int i=0;i<count;i++){
    float baseX=U(-90.f,90.f), y=U(17.f,26.f), z=U(-70.f,40.f);
    float x=baseX + speed*t;
    // wrap suave na faixa [-110,110]
    x = fmodf(x+110.f,220.f); if(x<0) x+=220.f; x-=110.f;
    Mat4 base=mT(x,y,z);
    int puffs=4+(i%3);
    for(int k=0;k<puffs;k++){
      float ox=(k-puffs/2)*U(1.6f,2.6f), oy=U(-0.4f,0.5f), oz=U(-0.8f,0.8f);
      float sx=U(2.2f,4.2f), sy=U(0.9f,1.4f), sz=U(1.8f,3.0f);
      addPrim(soup,SPH_LO,mmul(base,mmul(mT(ox,oy,oz),mS(sx,sy,sz))),M_WHITE);
    }
  }
}
static void applyPresetGlow(const Preset&pr,float t){
  MATS[M_WIN].emissive=Vec3{1.0f,0.72f,0.35f}*(0.10f+pr.winI*1.1f);
  MATS[M_LAMP].emissive=Vec3{1.0f,0.75f,0.42f}*(0.10f+pr.winI*1.15f);
  MATS[M_STARFIELD].emissive=Vec3{0.85f,0.9f,1.0f}*(pr.starI*1.8f);
  (void)t;
}
static void addStar(std::vector<Tri>&soup,const Vec3&pos,float scale,float spin){
  Mat4 M=mmul(mT(pos.x,pos.y,pos.z), mmul(mRY(spin), mS(scale,scale*1.35f,scale)));
  addPrim(soup,OCTA,M,M_STAR);
  addPrim(soup,SPH_LO,mmul(mT(pos.x,pos.y,pos.z),mS(scale*0.42f,scale*0.42f,scale*0.42f)),M_STAR);
}

// ---------------- Mini filme 20 s em loop ----------------
struct MiniState{ Vec3 camPos,camTgt; Preset pr; float t; };
static MiniState miniState(float t){
  float T=20.f; float ph=2*PI*t/T;
  MiniState ms; ms.t=t;
  // camera: orbita 360 completa, altura/raio periodicos (periodo 20 s)
  float azim=ph;
  float R=10.2f+1.0f*sinf(2*ph);
  float H=4.9f+1.2f*sinf(ph+0.7f);
  ms.camPos={cosf(azim)*R, H, sinf(azim)*R};
  ms.camTgt={0,1.3f+0.25f*sinf(2*ph),0};
  // ceu: ciclo amanhecer -> dia -> entardecer -> noite -> amanhecer (chaves a cada 5 s)
  const Preset stops[4]={P_DAWN,P_DAY,P_DUSK,P_NIGHT};
  float u=fmodf(t,20.f)/5.f;
  int i0=(int)floorf(u)%4, i1=(i0+1)%4;
  float fr=u-floorf(u);
  // noite->amanhecer: az da noite (140) -> dawn (80): ok; dawn->day 80->35; day->dusk 35->-60; dusk->night -60->140 (atravessa 40)
  ms.pr=lerpPreset(stops[i0],stops[i1],smooth01(fr)*0.85f+ (fr>0.85f? (fr-0.85f)/0.15f*0.0f:0.f));
  // suaviza: usa transicao nos ultimos 20% de cada quarto
  float blend = fr<0.8f? 0.f : smooth01((fr-0.8f)/0.2f);
  ms.pr=lerpPreset(stops[i0],stops[i1],blend);
  return ms;
}
static void buildMiniActors(std::vector<Tri>&soup,float t,const Preset&pr){
  float T=20.f, ph=2*PI*t/T;
  // nuvens derivando com periodo exato de 20 s (velocidade = faixa/periodo * inteiro)
  addClouds(soup,t,8.0f,99,6);
  // orbe de luz sobre o pedestal: pulsa e flutua (periodos 20 s e 10 s)
  float orbY=1.55f+0.35f*sinf(2*ph);
  float pulse=2.0f+0.8f*sinf(2*ph+1.2f)+0.5f*sinf(4*ph);
  MATS[M_ORB].emissive=Vec3{1.0f,0.72f,0.30f}*pulse*(0.62f+0.35f*pr.winI);
  addPrim(soup,SPH_LO,mmul(mT(0,orbY,0),mS(0.34f,0.34f,0.34f)),M_ORB);
  addPrim(soup,SPH_LO,mmul(mT(0,orbY,0),mS(0.46f,0.46f,0.46f)),M_ORB);
  // vaga-lumes: orbitas periodicas
  MATS[M_FIREFLY].emissive=Vec3{0.55f,1.0f,0.25f}*(0.45f+1.5f*pr.starI+0.3f*sinf(4*ph));
  for(int i=0;i<6;i++){
    float k=1.f+(i%3); // 1,2,3 -> periodos 20/10/6.66s, todos fecham em 20s
    float a=ph*k + i*1.7f;
    float r=2.6f+0.9f*sinf(ph*(1+i%2)+i);
    Vec3 pos{cosf(a)*r, 1.1f+0.5f*sinf(ph*2+i*2.1f), sinf(a)*r};
    float s=0.07f+0.02f*sinf(ph*4+i);
    addPrim(soup,SPH_LO,mmul(mT(pos.x,pos.y,pos.z),mS(s,s,s)),M_FIREFLY);
  }
  // robo guardiao no pedestal: acena suavemente (funcao continua do angulo)
  float wave = 0.5f+0.5f*sinf(ph-1.2f);            // 0..1 no ciclo
  float waveS = smooth01(clampf(wave*1.6f-0.25f,0,1));
  Pose po;
  po.bobY=0.03f*sinf(2*ph)+0.05f*waveS*fabsf(sinf(2*ph));
  po.armRz=lerpf(0.18f,2.5f,waveS)+waveS*0.30f*sinf(6*ph);
  po.armLz=-0.18f; po.armLx=0.10f*sinf(2*ph);
  po.headYaw=0.35f*sinf(ph+0.5f); po.headRoll=-0.12f*waveS+0.05f*sinf(2*ph);
  po.eyeSY = (fmodf(t,2.5f)<0.14f)?0.15f:1.0f;
  po.mouthW=0.16f+0.12f*waveS;
  po.antCol={1.5f,1.0f,0.35f};
  // robo posicionado de frente para a camera em media... fixo olhando o orbe/praca, girando devagar 1 volta? nao: fixo olhando +z
  float ra=ph+2.35f; // azimute do robo = azimute da camera + offset fixo
  Vec3 rpos{cosf(ra)*2.45f, 0.0f, sinf(ra)*2.45f};
  float ryaw=atan2f(-rpos.x,-rpos.z)+0.30f*sinf(ph); // de frente ao orbe/pedestal
  addRobot(soup,rpos,ryaw,po);
  MATS[M_ANT].emissive=po.antCol*(1.1f+0.4f*sinf(2*ph));
  MATS[M_CHEST].emissive=Vec3{0.4f,1.4f,1.5f}*(1.0f+0.25f*sinf(2*ph));
}

// ---------------- Main ----------------
static void usage(){
  fprintf(stderr,"Uso: engine --prod main|mini [--config scenes.txt] [--t0 0] [--dur N] [--fps 30] [--w 720] [--h 1280] [--fov 52] [--shadows 1] [--threads 2] [--seed 7] [--ppm arquivo.ppm --t 1.5]\n");
}
int main(int argc,char**argv){
  std::string prod="main", config="";
  float t0=0, dur=-1, fps=30, fov=52;
  int W=720,H=1280, shadows=1, threads=0, seed=7;
  std::string ppmPath; float ppmT=0;
  for(int i=1;i<argc;i++){
    std::string a=argv[i]; auto nxt=[&](){ return std::string(argv[++i]); };
    if(a=="--prod") prod=nxt();
    else if(a=="--config") config=nxt();
    else if(a=="--t0") t0=atof(nxt().c_str());
    else if(a=="--dur") dur=atof(nxt().c_str());
    else if(a=="--fps") fps=atof(nxt().c_str());
    else if(a=="--fov") fov=atof(nxt().c_str());
    else if(a=="--w") W=atoi(nxt().c_str());
    else if(a=="--h") H=atoi(nxt().c_str());
    else if(a=="--shadows") shadows=atoi(nxt().c_str());
    else if(a=="--threads") threads=atoi(nxt().c_str());
    else if(a=="--seed") seed=atoi(nxt().c_str());
    else if(a=="--ppm"){ ppmPath=nxt(); }
    else if(a=="--t") ppmT=atof(nxt().c_str());
    else { fprintf(stderr,"arg desconhecido: %s\n",a.c_str()); usage(); return 2; }
  }
  initMaterials();
  BOX=makeBox(); SPH=makeSphere(18,12); SPH_LO=makeSphere(12,9);
  CYL=makeCylinder(18,true); CONE=makeCone(14); PRISM=makePrism();
  DISC=makeDisc(30); RINGM=makeRing(34); OCTA=makeOcta();
  std::vector<Tri> world;
  buildWorld(world,seed);
  fprintf(stderr,"[engine] mundo: %d triangulos\n",(int)world.size());

  std::vector<SceneCfg> scenes;
  float totalDur=dur;
  if(prod=="main"){
    if(config.empty()){ fprintf(stderr,"--config obrigatorio p/ prod main\n"); return 2; }
    scenes=loadScenes(config.c_str());
    if(scenes.empty()){ fprintf(stderr,"config sem cenas\n"); return 2; }
    if(totalDur<0) totalDur=scenes.back().t1;
  }else{
    totalDur=20.0f; // mini loop: exatos 20 s
  }
  int nFrames = (int)lroundf((totalDur-t0)*fps);
  if(ppmPath.size()) nFrames=1;
  int hw=(int)std::thread::hardware_concurrency();
  int bands = threads>0? threads : (hw>0? std::min(hw,4):1);
  g_threadBands={bands};
  CB cb; cb.W=W; cb.H=H; cb.shadows=(shadows!=0);
  cb.fb.assign((size_t)W*H*3,0); cb.zb.assign((size_t)W*H,2.f);
  cb.shadowMap.assign((size_t)cb.shW*cb.shH,2.f);
  setvbuf(stdout,nullptr,_IOFBF,1<<20);
  auto tStart=std::chrono::steady_clock::now();
  std::vector<Tri> soup; soup.reserve(world.size()+4000);
  for(int fi=0;fi<nFrames;fi++){
    float t = ppmPath.size()? ppmT : (t0 + fi/fps);
    soup.assign(world.begin(),world.end());
    Vec3 camPos, camTgt; Preset pr;
    if(prod=="mini"){
      MiniState ms=miniState(t);
      camPos=ms.camPos; camTgt=ms.camTgt; pr=ms.pr;
      buildMiniActors(soup,t,pr);
    }else{
      // encontra a cena
      const SceneCfg* sc=&scenes[0];
      int si=0;
      for(int i=0;i<(int)scenes.size();i++) if(t>=scenes[i].t0 && t<scenes[i].t1){ sc=&scenes[i]; si=i; break; }
      if(t>=scenes.back().t1){ sc=&scenes.back(); si=(int)scenes.size()-1; } // clamp final
      float tn = clampf((t-sc->t0)/fmaxf(sc->t1-sc->t0,1e-4f),0,1);
      float tScene=t-sc->t0;
      float u=smooth01(tn);
      camPos=mixv(sc->camP0,sc->camP1,u);
      camTgt=mixv(sc->camT0,sc->camT1,u);
      // micro-movimento de camera (garante movimento continuo, nada de frame congelado)
      camPos.x+=0.05f*sinf(t*1.63f); camPos.y+=0.04f*sinf(t*2.17f+1.0f); camPos.z+=0.05f*cosf(t*1.31f);
      camTgt.y+=0.02f*sinf(t*1.9f+0.5f);
      // ceu: mistura a preset anterior nos primeiros 0,8 s da cena
      Preset cur=presetById(sc->sky);
      if(si>0){
        float bu=smooth01(clampf(tScene/0.8f,0,1));
        pr=lerpPreset(presetById(scenes[si-1].sky),cur,bu);
      }else pr=cur;
      // deriva solar sutil dentro da cena
      pr.az+=2.0f*tn; pr.el+=1.0f*tn;
      // personagem
      float posU = (sc->charMode==1)? tn : u;
      Vec3 charPos=mixv(sc->charP0,sc->charP1,posU);
      charPos.y=(float)terrainH(charPos.x,charPos.z);
      float yaw=lerpf(sc->yaw0,sc->yaw1,posU);
      // normaliza yaw do encurtamento angular
      Pose po=poseForMode(sc->charMode,t,tScene);
      // piscada suave generica
      if(fmodf(t,3.7f)<0.12f && sc->charMode!=5) po.eyeSY=0.15f;
      addRobot(soup,charPos,yaw,po);
      MATS[M_ANT].emissive=po.antCol;
      MATS[M_CHEST].emissive=Vec3{0.4f,1.4f,1.5f}*po.chestI;
      // estrela conforme o modo
      Vec3 fwd{sinf(yaw),0,cosf(yaw)};
      float bright=0; Vec3 sp{0,-10,0}; bool show=false;
      float pulse=0.85f+0.15f*sinf(t*5.0f);
      switch(sc->starMode){
        case 1: sp=charPos+fwd*0.95f; sp.y+=0.42f+0.07f*sinf(t*3.0f); bright=0.38f*pulse; show=true; break;
        case 2: sp=charPos+fwd*0.45f; sp.y+=1.18f+po.bobY; bright=1.25f*pulse; show=true; break;
        case 3: { float ph=lerpf(sc->starPh0,sc->starPh1,tn);
          float e=smooth01(ph);
          float ang=t*2.2f, rr=0.7f+1.1f*ph;
          sp={charPos.x+fwd.x*0.9f+cosf(ang)*rr + 3.0f*ph, lerpf(0.7f,13.f,e), charPos.z+fwd.z*0.9f+sinf(ang)*rr - 7.0f*ph};
          bright=lerpf(0.8f,2.6f,e)*pulse; show=true; } break;
        case 4: sp={charPos.x-5.f,17.5f,charPos.z-27.f}; bright=2.8f*pulse; show=true; break;
        default: show=false; break;
      }
      if(show){
        MATS[M_STAR].emissive=Vec3{1.0f,0.70f,0.26f}*bright*1.35f;
        float sscale=(sc->starMode==1)?0.17f:(sc->starMode==4?0.34f:0.26f);
        addStar(soup,sp,sscale,t*2.6f);
      }
      addClouds(soup,t,0.55f,1234,5);
    }
    applyPresetGlow(pr,t);
    cb.pr=pr; cb.camPos=camPos;
    Mat4 view=mLook(camPos,camTgt,{0,1,0});
    Mat4 proj=mPersp(fov,(float)W/H,0.3f,700.f);
    cb.vp=mmul(proj,view);
    renderFrame(cb,soup,fov);
    if(!ppmPath.empty()){
      FILE*f=fopen(ppmPath.c_str(),"wb");
      fprintf(f,"P6\n%d %d\n255\n",W,H);
      fwrite(cb.fb.data(),1,cb.fb.size(),f);
      fclose(f);
      fprintf(stderr,"[engine] PPM escrito: %s (t=%.2f)\n",ppmPath.c_str(),t);
      break;
    }
    fwrite(cb.fb.data(),1,cb.fb.size(),stdout);
    if(fi%60==0){
      auto now=std::chrono::steady_clock::now();
      double el=std::chrono::duration<double>(now-tStart).count();
      fprintf(stderr,"[engine] frame %d/%d t=%.2fs elapsed=%.1fs (%.3f s/frame)\n",fi,nFrames,t,el,fi>0?el/fi:0.0);
    }
  }
  fflush(stdout);
  auto now=std::chrono::steady_clock::now();
  double el=std::chrono::duration<double>(now-tStart).count();
  fprintf(stderr,"[engine] FIM frames=%d tempo=%.1fs media=%.3f s/frame\n",nFrames,el,nFrames>0?el/nFrames:0.0);
  return 0;
}
