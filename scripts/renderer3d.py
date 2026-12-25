"""Renderer 3D verdadeiro (Metodo D v2): malhas 3D + rasterizador CPU (numba) com
z-buffer, normais interpoladas por pixel, texturas procedurais e iluminacao de
3 pontos direcionais + luzes pontuais (chandeliers, fogo, bola brilhante).
Consome os MESMOS estados de cena de scene_01..04 que o renderer 2.5D v1."""
import math
import numpy as np
from PIL import Image, ImageDraw
from numba import njit
from numba.typed import List as TypedList
import stickman3d as legacy

W, H = 1080, 1920

# ---------------- texturas procedurais (PIL -> float32 0..1) ----------------
def _tex_arr(img):
    a = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    return np.ascontiguousarray(a)

def tex_floor():
    s = 512; img = Image.new("RGB", (s, s), (118, 100, 90)); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(3)
    cell = s // 4
    for i in range(4):
        for j in range(4):
            base = (126, 106, 94) if (i + j) % 2 == 0 else (102, 86, 80)
            d.rectangle([i*cell, j*cell, (i+1)*cell, (j+1)*cell], fill=base)
            for _ in range(260):
                x, y = rng.integers(0, s, 2); r = int(rng.integers(1, 4))
                c = tuple(int(v * rng.uniform(0.82, 1.18)) for v in base)
                d.ellipse([x-r, y-r, x+r, y+r], fill=c)
    for k in range(5):
        p = k * cell
        d.line([(p, 0), (p, s)], fill=(58, 48, 44), width=3); d.line([(0, p), (s, p)], fill=(58, 48, 44), width=3)
    return _tex_arr(img)

def tex_carpet():
    w, h = 512, 1024; img = Image.new("RGB", (w, h), (142, 42, 50)); d = ImageDraw.Draw(img)
    d.rectangle([14, 14, w-14, h-14], outline=(224, 176, 84), width=7)
    d.rectangle([42, 42, w-42, h-42], outline=(224, 176, 84), width=3)
    for yy in range(90, h-60, 110):
        cx = w // 2
        d.polygon([(cx, yy-38), (cx+34, yy), (cx, yy+38), (cx-34, yy)], outline=(230, 188, 96))
        d.polygon([(cx, yy-16), (cx+14, yy), (cx, yy+16), (cx-14, yy)], fill=(176, 58, 64))
    rng = np.random.default_rng(5)
    for _ in range(2500):
        x, y = rng.integers(0, w), rng.integers(0, h); d.point((x, y), fill=(128, 36, 44))
    return _tex_arr(img)

def tex_stone():
    s = 512; img = Image.new("RGB", (s, s), (138, 116, 98)); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(8); rh = 64
    for row in range(s // rh + 1):
        y0 = row * rh; off = 64 if row % 2 else 0
        for col in range(-1, 5):
            x0 = col * 128 + off; base = (144 + rng.integers(-14, 14), 120 + rng.integers(-12, 12), 100 + rng.integers(-10, 10))
            d.rectangle([x0+3, y0+3, x0+125, y0+rh-3], fill=tuple(int(v) for v in base))
    for _ in range(1800):
        x, y = rng.integers(0, s, 2); d.point((x, y), fill=(112, 94, 80))
    return _tex_arr(img)

def tex_fluting():
    s = 256; img = Image.new("RGB", (s, s), (172, 150, 132)); d = ImageDraw.Draw(img)
    for x in range(0, s, 32):
        d.rectangle([x, 0, x+13, s], fill=(148, 126, 110))
        d.rectangle([x+24, 0, x+32, s], fill=(186, 164, 144))
    return _tex_arr(img)

def tex_fabric():
    s = 256; img = Image.new("RGB", (s, s), (242, 242, 242)); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(11)
    for x in range(0, s, 4): d.line([(x, 0), (x, s)], fill=(228, 228, 228))
    for y in range(0, s, 4): d.line([(0, y), (s, y)], fill=(234, 234, 234))
    for _ in range(500):
        x, y = rng.integers(0, s, 2); d.point((x, y), fill=(220, 220, 220))
    return _tex_arr(img)

def tex_bronze():
    w, h = 512, 512; img = Image.new("RGB", (w, h), (172, 120, 64)); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(13)
    for x in range(w):
        li = 0.80 + 0.28 * max(0.0, 0.65 - (x / w - 0.5) * 1.1) + 0.05 * math.sin(x * 0.11)
        d.line([(x, 0), (x, h)], fill=tuple(int(v * li) for v in (176, 124, 66)))
    for yy in (90, 210, 330, 430):
        d.line([(0, yy), (w, yy)], fill=(116, 80, 40), width=5)
        d.line([(0, yy+7), (w, yy+7)], fill=(214, 168, 92), width=3)
    for yy in (150, 270, 380):
        for i in range(10):
            xx = 30 + i * 52 + (10 if yy == 270 else 0)
            d.ellipse([xx-8, yy-8, xx+8, yy+8], fill=(238, 198, 100), outline=(120, 84, 42))
    for _ in range(900):
        x, y = rng.integers(0, w), rng.integers(0, h)
        d.ellipse([x-2, y-2, x+2, y+2], fill=(140, 98, 52) if rng.random() < .5 else (196, 146, 78))
    return _tex_arr(img)

def tex_banner():
    w, h = 256, 512; img = Image.new("RGB", (w, h), (108, 54, 188)); d = ImageDraw.Draw(img)
    d.rectangle([10, 10, w-10, h-10], outline=(240, 196, 84), width=5)
    cx, cy = w//2, h//2 - 30
    d.polygon([(cx, cy-70), (cx+52, cy), (cx, cy+70), (cx-52, cy)], outline=(240, 196, 84))
    d.polygon([(cx, cy-70), (cx+52, cy), (cx, cy+70), (cx-52, cy)], fill=(70, 44, 140))
    d.ellipse([cx-13, cy-13, cx+13, cy+13], fill=(240, 196, 84))
    return _tex_arr(img)

def tex_window():
    w, h = 128, 256; img = Image.new("RGB", (w, h), (255, 190, 96)); d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        c = tuple(int(255 - 60 * t - 20 * abs(t - .4)) for _ in range(1)) + (int(196 - 46 * t), int(104 - 20 * t))
        d.line([(0, y), (w, y)], fill=c)
    d.ellipse([w//2-26, 60, w//2+26, 130], fill=(255, 226, 150))
    return _tex_arr(img)

def tex_lava():
    s = 256; img = Image.new("RGB", (s, s), (196, 66, 20)); d = ImageDraw.Draw(img)
    rng = np.random.default_rng(17)
    for _ in range(70):
        x, y = rng.integers(0, s, 2); r = int(rng.integers(12, 46))
        c = (int(rng.integers(210, 255)), int(rng.integers(90, 150)), 26)
        d.ellipse([x-r, y-r//2, x+r, y+r//2], fill=c)
    for _ in range(26):
        x, y = rng.integers(0, s, 2); r = int(rng.integers(8, 26))
        d.ellipse([x-r, y-r, x+r, y+r], fill=(52, 30, 26))
    return _tex_arr(img)

def tex_sky():
    w, h = 1024, 512; img = Image.new("RGB", (w, h), (58, 38, 92)); d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        if t < .45: c = tuple(int(a + (b-a) * (t/.45)) for a, b in zip((58, 38, 92), (196, 96, 84)))
        else: c = tuple(int(a + (b-a) * ((t-.45)/.55)) for a, b in zip((196, 96, 84), (255, 176, 96)))
        d.line([(0, y), (w, y)], fill=c)
    d.ellipse([w*0.62-52, h*0.30-52, w*0.62+52, h*0.30+52], fill=(255, 200, 112))
    d.ellipse([w*0.62-80, h*0.30-80, w*0.62+80, h*0.30+80], outline=(255, 214, 140), width=6)
    # montanhas distantes
    d.polygon([(0, h), (0, h*0.80), (180, h*0.68), (360, h*0.82), (560, h*0.70), (760, h*0.84), (1024, h*0.74), (1024, h)], fill=(86, 58, 84))
    d.polygon([(0, h), (0, h*0.90), (260, h*0.82), (520, h*0.92), (800, h*0.84), (1024, h*0.90), (1024, h)], fill=(66, 46, 70))
    return _tex_arr(img)

def tex_face(expr):
    s = 256; img = Image.new("RGB", (s, s), (246, 244, 238)); d = ImageDraw.Draw(img)
    cx, cy = s//2, s//2; ink = (42, 36, 44)
    for sx in (-1, 1):  # tufos laterais de cabelo
        d.ellipse([cx + sx*86 - 14, cy + 6, cx + sx*86 + 14, cy + 44], fill=(52, 46, 54))
    ex, ey = 36, cy - 14
    if expr == "riso":
        for sgn in (-1, 1):
            x = cx + sgn*ex
            d.arc([x-15, ey-12, x+15, ey+14], 180, 360, fill=ink, width=6)
        my = cy + 8
        d.pieslice([cx-36, my-12, cx+36, my+42], 0, 180, fill=(96, 42, 46))
        d.ellipse([cx-16, my+16, cx+16, my+34], fill=(216, 110, 116))
        d.arc([cx-36, my-24, cx+36, my+32], 0, 180, fill=ink, width=5)
    elif expr == "surpreso":
        for sgn in (-1, 1):
            x = cx + sgn*ex
            d.ellipse([x-15, ey-19, x+15, ey+19], outline=ink, width=6)
            d.ellipse([x-5, ey-6, x+5, ey+6], fill=ink)
        d.ellipse([cx-16, cy+14, cx+16, cy+46], outline=ink, width=5)
    elif expr == "medo":
        for sgn in (-1, 1):
            x = cx + sgn*ex
            d.ellipse([x-12, ey-15, x+12, ey+15], fill=(255, 255, 255), outline=ink, width=4)
            d.ellipse([x-3, ey-4, x+3, ey+4], fill=ink)
        d.ellipse([cx-10, cy+18, cx+10, cy+40], fill=ink)
    elif expr == "tenso":
        for sgn in (-1, 1):
            x = cx + sgn*ex
            d.line([(x-14, ey+4), (x, ey-10), (x+14, ey+4)], fill=ink, width=6)
        pts = [(cx-30+i*15, cy+28 + (6 if i % 2 else -4)) for i in range(5)]
        d.line(pts, fill=ink, width=5)
    else:  # serio
        for sgn in (-1, 1):
            x = cx + sgn*ex
            d.line([(x-14, ey), (x+14, ey)], fill=ink, width=7)
        d.line([(cx-20, cy+30), (cx+20, cy+30)], fill=ink, width=5)
    brow = {"riso": 6, "surpreso": -10, "medo": -8, "tenso": 12, "serio": 9}.get(expr, 8)
    for sgn in (-1, 1):
        x = cx + sgn*ex
        d.line([(x-16, ey-20+brow*sgn*-1 if expr=="tenso" else ey-20+brow), (x+16, ey-20-brow)], fill=ink, width=5)
    return _tex_arr(img)

TEX_BUILDERS = {"floor": tex_floor, "carpet": tex_carpet, "stone": tex_stone, "fluting": tex_fluting,
                "fabric": tex_fabric, "bronze": tex_bronze, "banner": tex_banner, "window": tex_window,
                "lava": tex_lava, "sky": tex_sky, "face_": tex_face}
TEX = {}          # name -> array
order = []
for _n, _f in TEX_BUILDERS.items():
    if _n == "face_":
        for _e in ("serio", "surpreso", "tenso", "medo", "riso"):
            TEX["face_" + _e] = tex_face(_e); order.append("face_" + _e)
    else:
        TEX[_n] = _f(); order.append(_n)
TEXLIST = TypedList()
for _n in order: TEXLIST.append(TEX[_n])
TEX_ID = {n: i for i, n in enumerate(order)}

# ---------------- materiais ----------------
class Mats:
    def __init__(self):
        self.items = []   # (color_rgb_tuple_0_1, tex_id, shininess, spec, emissive)
        self.cache = {}
    def get(self, color, tex=None, shininess=14.0, spec=0.25, emissive=0.0):
        key = (tuple(color), tex, shininess, spec, emissive)
        if key in self.cache: return self.cache[key]
        col = tuple(v / 255.0 if v > 1 else float(v) for v in color)
        mid = len(self.items)
        self.items.append((col, TEX_ID[tex] if tex else -1, float(shininess), float(spec), float(emissive)))
        self.cache[key] = mid
        return mid
    def arrays(self):
        M = len(self.items)
        col = np.zeros((M, 3), np.float64); tex = np.zeros(M, np.int64); par = np.zeros((M, 3), np.float64)
        for i, (c, t, sh, sp, em) in enumerate(self.items):
            col[i] = c; tex[i] = t; par[i] = (sh, sp, em)
        return col, tex, par
MATS = Mats()
def M_(color, tex=None, shininess=14.0, spec=0.25, emissive=0.0):
    return MATS.get(color, tex, shininess, spec, emissive)
def shade255(c, f): return tuple(int(max(0, min(255, v * f))) for v in c)

# materiais nomeados (registrados sob demanda nos builders via M_)

# ---------------- primitivas de malha ----------------
def _norm_rows(a):
    n = np.linalg.norm(a, axis=1, keepdims=True); n[n == 0] = 1
    return (a / n).astype(np.float32)

def mesh_sphere(r=1.0, lon=18, lat=12, theta_max=math.pi, uv_shift=0.0, cap_bottom=False):
    verts, norms, uvs, faces = [], [], [], []
    for i in range(lat + 1):
        th = theta_max * i / lat
        st, ct = math.sin(th), math.cos(th)
        for j in range(lon + 1):
            ph = 2 * math.pi * j / lon
            v = np.array([st * math.cos(ph), ct, st * math.sin(ph)], np.float64)  # frente = +X (ph=0)
            verts.append(v * r); norms.append(v); uvs.append((j / lon + uv_shift, th / math.pi))
    verts = np.array(verts, np.float32); norms = np.array(norms, np.float32); uvs = np.array(uvs, np.float32)
    for i in range(lat):
        for j in range(lon):
            a = i * (lon+1) + j; b = a + 1; c = a + lon + 1; dd = c + 1
            faces += [(a, c, b), (b, c, dd)]
    if cap_bottom and theta_max < math.pi - 1e-6:
        ci = len(verts)
        rim_y = math.cos(theta_max) * r; rim_r = math.sin(theta_max) * r
        verts = np.vstack([verts, [[0, rim_y, 0]]]); norms = np.vstack([norms, [[0, -1, 0]]]); uvs = np.vstack([uvs, [[0.5, 0.9]]])
        base = lat * (lon + 1)
        for j in range(lon):
            faces.append((ci, base + j + 1, base + j))
    return verts, norms, uvs, np.array(faces, np.int32)

def mesh_cylinder(r1=1.0, r2=0.8, h=1.0, seg=12, capped=True):
    # eixo Y, y em [-h/2, h/2], r1 embaixo, r2 em cima
    verts, norms, uvs, faces = [], [], [], []
    slope = (r2 - r1) / max(h, 1e-6)
    for (yy, rr, vv) in ((-h/2, r1, 0.0), (h/2, r2, 1.0)):
        for j in range(seg + 1):
            ph = 2 * math.pi * j / seg
            radial = np.array([math.cos(ph), 0, math.sin(ph)])
            n = radial.copy(); n[1] = -slope * 0.6
            verts.append(np.array([radial[0]*rr, yy, radial[2]*rr])); norms.append(n); uvs.append((j/seg, vv))
    verts = np.array(verts, np.float32); norms = _norm_rows(np.array(norms, np.float32)); uvs = np.array(uvs, np.float32)
    for j in range(seg):
        a = j; b = j + 1; c = j + seg + 1; dd = c + 1
        faces += [(a, c, b), (b, c, dd)]
    if capped:
        for (yy, rr, ny, vv) in ((-h/2, r1, -1.0, 0.0), (h/2, r2, 1.0, 1.0)):
            ci = len(verts)
            verts = np.vstack([verts, [[0, yy, 0]]]); norms = np.vstack([norms, [[0, ny, 0]]]); uvs = np.vstack([uvs, [[0.5, vv]]])
            ring0 = ci + 1
            ring = []
            for j in range(seg + 1):
                ph = 2 * math.pi * j / seg
                ring.append([math.cos(ph)*rr, yy, math.sin(ph)*rr])
            verts = np.vstack([verts, ring])
            norms = np.vstack([norms, np.tile(np.array([[0, ny, 0]], np.float32), (seg+1, 1))])
            uvs = np.vstack([uvs, np.array([[0.5 + 0.5*math.cos(2*math.pi*j/seg), vv + 0.5*math.sin(2*math.pi*j/seg)] for j in range(seg+1)], np.float32)])
            for j in range(seg):
                if ny > 0: faces.append((ci, ring0 + j, ring0 + j + 1))
                else: faces.append((ci, ring0 + j + 1, ring0 + j))
    return verts, norms, uvs, np.array(faces, np.int32)

def mesh_box(sx=1.0, sy=1.0, sz=1.0):
    faces_def = [((0,0,-1), [(-.5,-.5,-.5),(.5,-.5,-.5),(.5,.5,-.5),(-.5,.5,-.5)]),
                 ((0,0,1),  [(.5,-.5,.5),(-.5,-.5,.5),(-.5,.5,.5),(.5,.5,.5)]),
                 ((-1,0,0), [(-.5,-.5,.5),(-.5,-.5,-.5),(-.5,.5,-.5),(-.5,.5,.5)]),
                 ((1,0,0),  [(.5,-.5,-.5),(.5,-.5,.5),(.5,.5,.5),(.5,.5,-.5)]),
                 ((0,1,0),  [(-.5,.5,-.5),(.5,.5,-.5),(.5,.5,.5),(-.5,.5,.5)]),
                 ((0,-1,0), [(-.5,-.5,.5),(.5,-.5,.5),(.5,-.5,-.5),(-.5,-.5,-.5)])]
    verts, norms, uvs, faces = [], [], [], []
    for n, quad in faces_def:
        bi = len(verts)
        for (x, y, z) in quad:
            verts.append([x*sx, y*sy, z*sz]); norms.append(n); uvs.append((x + .5, y + .5) if abs(n[2]) else (z + .5, y + .5))
        faces += [(bi, bi+1, bi+2), (bi, bi+2, bi+3)]
    return np.array(verts, np.float32), np.array(norms, np.float32), np.array(uvs, np.float32), np.array(faces, np.int32)

def mesh_torus(R=1.0, r=0.1, segR=24, segT=8):
    verts, norms, uvs, faces = [], [], [], []
    for i in range(segR + 1):
        ph = 2 * math.pi * i / segR; cp, sp = math.cos(ph), math.sin(ph)
        for j in range(segT + 1):
            ps = 2 * math.pi * j / segT
            off = np.array([r*math.cos(ps)*cp, r*math.sin(ps), r*math.cos(ps)*sp])
            pos = np.array([R*cp, 0, R*sp]) + off
            verts.append(pos); norms.append(off / max(r, 1e-6)); uvs.append((i/segR, j/segT))
    verts = np.array(verts, np.float32); norms = _norm_rows(np.array(norms, np.float32)); uvs = np.array(uvs, np.float32)
    for i in range(segR):
        for j in range(segT):
            a = i*(segT+1)+j; b = a+segT+1
            faces += [(a, b, a+1), (a+1, b, b+1)]
    return verts, norms, uvs, np.array(faces, np.int32)

def mesh_lathe(profile, seg=24):
    # profile: [(r,y)...] de baixo p/ cima
    verts, norms, uvs, faces = [], [], [], []
    P = [(max(r, 0.0), y) for r, y in profile]
    y0, y1 = P[0][1], P[-1][1]
    for idx, (rr, yy) in enumerate(P):
        if idx == 0: dr, dy = P[1][0]-rr, P[1][1]-yy
        elif idx == len(P)-1: dr, dy = rr-P[-2][0], yy-P[-2][1]
        else: dr, dy = P[idx+1][0]-P[idx-1][0], P[idx+1][1]-P[idx-1][1]
        ln = math.hypot(dr, dy) or 1.0
        nr, ny = dy/ln, -dr/ln
        for j in range(seg + 1):
            ph = 2 * math.pi * j / seg
            radial = np.array([math.cos(ph), 0, math.sin(ph)])
            verts.append([radial[0]*rr, yy, radial[2]*rr])
            norms.append(radial * nr + np.array([0, ny, 0]))
            uvs.append((j/seg, 1 - (yy - y0) / max(y1 - y0, 1e-9)))
    verts = np.array(verts, np.float32); norms = _norm_rows(np.array(norms, np.float32)); uvs = np.array(uvs, np.float32)
    for i in range(len(P)-1):
        for j in range(seg):
            a = i*(seg+1)+j; b = a+1; c = a+seg+1; dd = c+1
            faces += [(a, c, b), (b, c, dd)]
    return verts, norms, uvs, np.array(faces, np.int32)

def mesh_plane_xz(w=1.0, d=1.0, nx=1, nz=1, repeat=1.0, wave=None):
    verts, norms, uvs, faces = [], [], [], []
    for iz in range(nz + 1):
        for ix in range(nx + 1):
            x = -w/2 + w * ix/nx; z = -d/2 + d * iz/nz
            y = wave(x, z, ix/nx, iz/nz) if wave else 0.0
            verts.append([x, y, z]); norms.append([0, 1, 0]); uvs.append((ix/nx*repeat, iz/nz*repeat))
    verts = np.array(verts, np.float32); norms = np.array(norms, np.float32); uvs = np.array(uvs, np.float32)
    for iz in range(nz):
        for ix in range(nx):
            a = iz*(nx+1)+ix; b = a+1; c = a+nx+1; dd = c+1
            faces += [(a, c, b), (b, c, dd)]
    if wave:
        # normais por diferencas finitas na grade
        V = verts.reshape(nz+1, nx+1, 3).astype(np.float64)
        N = np.zeros_like(V)
        for iz in range(nz+1):
            for ix in range(nx+1):
                xa = V[iz, max(ix-1, 0)]; xb = V[iz, min(ix+1, nx)]
                za = V[max(iz-1, 0), ix]; zb = V[min(iz+1, nz), ix]
                n = np.cross(zb-za, xb-xa)
                if n[1] < 0: n = -n
                N[iz, ix] = n
        norms = _norm_rows(N.reshape(-1, 3).astype(np.float32))
        if "{FLIP}" in str(wave):
            norms = -norms
    return verts, norms, uvs, np.array(faces, np.int32)

def mesh_plane_xy(w=1.0, h=1.0, nx=1, ny=1, wave_z=None, flip_normals=False):
    verts, norms, uvs, faces = [], [], [], []
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            x = -w/2 + w * ix/nx; y = -h/2 + h * iy/ny
            z = wave_z(ix/nx, iy/ny) if wave_z else 0.0
            verts.append([x, y, z]); norms.append([0, 0, -1]); uvs.append((ix/nx, 1 - iy/ny))
    verts = np.array(verts, np.float32); norms = np.array(norms, np.float32); uvs = np.array(uvs, np.float32)
    for iy in range(ny):
        for ix in range(nx):
            a = iy*(nx+1)+ix; b = a+1; c = a+nx+1; dd = c+1
            faces += [(a, b, c), (b, dd, c)]
    if wave_z:
        V = verts.reshape(ny+1, nx+1, 3).astype(np.float64); N = np.zeros_like(V)
        for iy in range(ny+1):
            for ix in range(nx+1):
                xa = V[iy, max(ix-1, 0)]; xb = V[iy, min(ix+1, nx)]
                ya = V[max(iy-1, 0), ix]; yb = V[min(iy+1, ny), ix]
                n = np.cross(xb-xa, yb-ya)
                if n[2] > 0: n = -n
                N[iy, ix] = n
        norms = _norm_rows(N.reshape(-1, 3).astype(np.float32))
    if flip_normals: norms = -norms
    return verts, norms, uvs, np.array(faces, np.int32)

def mesh_disc(r=1.0, seg=20, normal_up=True):
    verts = [[0, 0, 0]]; norms = [[0, 1 if normal_up else -1, 0]]; uvs = [[0.5, 0.5]]; faces = []
    for j in range(seg):
        ph = 2 * math.pi * j / seg
        verts.append([math.cos(ph)*r, 0, math.sin(ph)*r]); norms.append(norms[0]); uvs.append((0.5 + 0.5*math.cos(ph), 0.5 + 0.5*math.sin(ph)))
    for j in range(seg):
        faces.append((0, 1 + (j+1) % seg, 1 + j) if normal_up else (0, 1 + j, 1 + (j+1) % seg))
    return np.array(verts, np.float32), np.array(norms, np.float32), np.array(uvs, np.float32), np.array(faces, np.int32)

def mesh_octa(r=1.0):
    V = np.array([[0,1,0],[0,-1,0],[1,0,0],[-1,0,0],[0,0,1],[0,0,-1]], float) * r
    F = [(0,2,4),(0,4,3),(0,3,5),(0,5,2),(1,4,2),(1,3,4),(1,5,3),(1,2,5)]
    verts = []; norms = []; faces = []
    for f in F:
        n = np.cross(V[f[1]]-V[f[0]], V[f[2]]-V[f[0]]); n = n/(np.linalg.norm(n) or 1)
        bi = len(verts)
        for i in f: verts.append(V[i]); norms.append(n)
        faces.append((bi, bi+1, bi+2))
    uvs = np.zeros((len(verts), 2), np.float32)
    return np.array(verts, np.float32), np.array(norms, np.float32), uvs, np.array(faces, np.int32)

def arch_outline(cx, base_y, w, h, z):
    spring = base_y + h - w/2
    pts = [(cx-w/2, base_y, z), (cx+w/2, base_y, z), (cx+w/2, spring, z)]
    for k in range(1, 10):
        a = math.pi * k/10
        pts.append((cx + math.cos(a)*w/2, spring + math.sin(a)*w/2, z))
    pts.append((cx-w/2, spring, z))
    return pts

def mesh_arch(cx, base_y, w, h, z):
    pts = arch_outline(cx, base_y, w, h, z)
    cy = base_y + h*0.45
    verts = [[cx, cy, z]]; norms = [[0, 0, -1]]; uvs = [[0.5, 0.5]]; faces = []
    for (x, y, zz) in pts:
        verts.append([x, y, zz]); norms.append([0, 0, -1]); uvs.append(((x-(cx-w/2))/w, 1-(y-base_y)/h))
    for i in range(len(pts)):
        faces.append((0, 1+i, 1+(i+1) % len(pts)))
    return np.array(verts, np.float32), np.array(norms, np.float32), np.array(uvs, np.float32), np.array(faces, np.int32)

# ---------------- builder ----------------
class Builder:
    def __init__(self):
        self.V = []; self.N = []; self.U = []; self.F = []; self.FM = []; self.nv = 0
    def add(self, mesh, mat, M=None, off=None):
        V, N, U, F = mesh
        if M is not None:
            V = (V @ M.T).astype(np.float32); N = _norm_rows((N @ M.T).astype(np.float32))
        if off is not None:
            V = (V + np.array(off, np.float32)).astype(np.float32)
        self.V.append(V); self.N.append(N); self.U.append(U)
        self.F.append((F + self.nv).astype(np.int32)); self.FM.append(np.full(len(F), mat, np.int32))
        self.nv += len(V)
        return self.nv - len(V)
    def add_multi(self, mesh4, M=None, off=None):
        V, N, U, F, FM = mesh4
        if M is not None:
            V = (V @ M.T).astype(np.float32); N = _norm_rows((N @ M.T).astype(np.float32))
        if off is not None:
            V = (V + np.array(off, np.float32)).astype(np.float32)
        self.V.append(V); self.N.append(N); self.U.append(U)
        self.F.append((F + self.nv).astype(np.int32)); self.FM.append(FM.astype(np.int32))
        self.nv += len(V); return self.nv - len(V)
    def rotate_range(self, v0, v1, centre, axis, deg):
        """Rotaciona verts[v0:v1] e suas normais em torno de centre (Rodrigues)."""
        if abs(deg) < 1e-9: return
        a = np.array(axis, float); a = a / (np.linalg.norm(a) or 1)
        th = math.radians(deg); c, s = math.cos(th), math.sin(th)
        K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
        R = c*np.eye(3) + s*K + (1-c)*np.outer(a, a)
        for lst in (self.V, self.N):
            arr = lst  # placeholder (ranges cruzam multiplos arrays: tratar via concat abaixo)
        V = np.concatenate(self.V, axis=0); N = np.concatenate(self.N, axis=0)
        cen = np.array(centre, float)
        V[v0:v1] = ((V[v0:v1].astype(float) - cen) @ R.T + cen).astype(np.float32)
        N[v0:v1] = _norm_rows((N[v0:v1].astype(float) @ R.T).astype(np.float32))
        # regrava fatiando de volta nos tamanhos originais
        pos = 0
        for i, part in enumerate(self.V):
            ln = len(part); self.V[i] = V[pos:pos+ln]; self.N[i] = N[pos:pos+ln]; pos += ln
    def finalize(self):
        return (np.concatenate(self.V, axis=0), np.concatenate(self.N, axis=0),
                np.concatenate(self.U, axis=0), np.concatenate(self.F, axis=0),
                np.concatenate(self.FM, axis=0))

SPHERE_CACHE = {}
def sphere_mesh(lon=18, lat=12, theta_max=math.pi, uv_shift=0.0, cap=False):
    key = (lon, lat, round(theta_max, 3), uv_shift, cap)
    if key not in SPHERE_CACHE:
        SPHERE_CACHE[key] = mesh_sphere(1.0, lon, lat, theta_max, uv_shift, cap)
    return SPHERE_CACHE[key]
CYL_CACHE = {}
def cyl_template(seg=10, r_top_ratio=0.78):
    key = (seg, r_top_ratio)
    if key not in CYL_CACHE:
        CYL_CACHE[key] = mesh_cylinder(1.0, r_top_ratio, 1.0, seg, True)
    return CYL_CACHE[key]

def _basis_from_dir(d, r_hint_scale=1.0):
    d = np.array(d, float); d = d / (np.linalg.norm(d) or 1)
    a = np.array([1., 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 0, 1.])
    X = np.cross(a, d); X = X / (np.linalg.norm(X) or 1)
    Z = np.cross(X, d)
    return X, d, Z

def limb(b, p1, p2, r, mat, seg=10, taper=0.78):
    p1 = np.array(p1, float); p2 = np.array(p2, float)
    d = p2 - p1; ln = np.linalg.norm(d)
    if ln < 1e-6: return
    X, Y, Z = _basis_from_dir(d)
    M = np.column_stack([X*r, Y*ln, Z*r]).astype(np.float32)
    b.add(cyl_template(seg, taper), mat, M=M, off=(p1+p2)/2)

def cone_between(b, p1, p2, r, mat, seg=8):
    p1 = np.array(p1, float); p2 = np.array(p2, float)
    d = p2 - p1; ln = np.linalg.norm(d)
    if ln < 1e-6: return
    X, Y, Z = _basis_from_dir(d)
    # template: cilindro unitario com topo quase pontudo (r_top=0.03, base embaixo)
    key = ("cone", seg)
    if key not in CYL_CACHE: CYL_CACHE[key] = mesh_cylinder(1.0, 0.03, 1.0, seg, True)
    M = np.column_stack([X*r, Y*ln, Z*r]).astype(np.float32)
    b.add(CYL_CACHE[key], mat, M=M, off=(p1+p2)/2)

def ball_at(b, centre, r, mat, lon=16, lat=12):
    M = np.eye(3, dtype=np.float32) * np.float32(r)
    b.add(sphere_mesh(lon, lat), mat, M=M, off=centre)

def box_at(b, centre, size, mat, yaw_deg=0.0):
    th = math.radians(yaw_deg); c, s = math.cos(th), math.sin(th)
    Ry = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], np.float32)
    M = (Ry @ np.diag(np.array(size, np.float32)))
    b.add(mesh_box(1, 1, 1), mat, M=M.astype(np.float32), off=centre)

# ---------------- rasterizador (numba) ----------------
@njit(cache=True)
def rasterize(fb, zb, sx, sy, invw, wn, wp, uv, faces, fmat, matcol, mattex, matpar,
              texlist, ddir, dcol, ppos, pcol, cam_pos, bg, fog_r, fog_g, fog_b, fog_den):
    Hh = fb.shape[0]; Ww = fb.shape[1]
    for y in range(Hh):
        br, bgc, bb = bg[y, 0], bg[y, 1], bg[y, 2]
        for x in range(Ww):
            fb[y, x, 0] = np.uint8(br * 255); fb[y, x, 1] = np.uint8(bgc * 255); fb[y, x, 2] = np.uint8(bb * 255)
            zb[y, x] = 1e9
    ndir = ddir.shape[0]; npt = ppos.shape[0]
    for ti in range(faces.shape[0]):
        i0 = faces[ti, 0]; i1 = faces[ti, 1]; i2 = faces[ti, 2]
        iw0i = invw[i0]; iw1i = invw[i1]; iw2i = invw[i2]
        if iw0i <= 0.0 or iw1i <= 0.0 or iw2i <= 0.0: continue
        x0 = sx[i0]; y0 = sy[i0]; x1 = sx[i1]; y1 = sy[i1]; x2 = sx[i2]; y2 = sy[i2]
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if denom > -1e-7 and denom < 1e-7: continue
        minx = int(min(x0, min(x1, x2))); maxx = int(max(x0, max(x1, x2)))
        miny = int(min(y0, min(y1, y2))); maxy = int(max(y0, max(y1, y2)))
        if minx < 0: minx = 0
        if miny < 0: miny = 0
        if maxx > Ww - 1: maxx = Ww - 1
        if maxy > Hh - 1: maxy = Hh - 1
        mat = fmat[ti]; texid = mattex[mat]
        mc0 = matcol[mat, 0]; mc1 = matcol[mat, 1]; mc2 = matcol[mat, 2]
        shin = matpar[mat, 0]; specstr = matpar[mat, 1]; emis = matpar[mat, 2]
        for yy in range(miny, maxy + 1):
            for xx in range(minx, maxx + 1):
                w0 = ((y1 - y2) * (xx - x2) + (x2 - x1) * (yy - y2)) / denom
                w1 = ((y2 - y0) * (xx - x2) + (x0 - x2) * (yy - y2)) / denom
                w2 = 1.0 - w0 - w1
                if w0 < -0.001 or w1 < -0.001 or w2 < -0.001: continue
                a0 = w0 * iw0i; a1 = w1 * iw1i; a2 = w2 * iw2i
                asum = a0 + a1 + a2
                if asum <= 0.0: continue
                zc = 1.0 / asum
                if zc >= zb[yy, xx] or zc < 0.15: continue
                nx = (a0*wn[i0,0] + a1*wn[i1,0] + a2*wn[i2,0]) / asum
                ny = (a0*wn[i0,1] + a1*wn[i1,1] + a2*wn[i2,1]) / asum
                nz = (a0*wn[i0,2] + a1*wn[i1,2] + a2*wn[i2,2]) / asum
                nl = math.sqrt(nx*nx + ny*ny + nz*nz)
                if nl < 1e-9: continue
                nx /= nl; ny /= nl; nz /= nl
                px = (a0*wp[i0,0] + a1*wp[i1,0] + a2*wp[i2,0]) / asum
                py = (a0*wp[i0,1] + a1*wp[i1,1] + a2*wp[i2,1]) / asum
                pz = (a0*wp[i0,2] + a1*wp[i1,2] + a2*wp[i2,2]) / asum
                cr = mc0; cg = mc1; cb = mc2
                if texid >= 0:
                    tex = texlist[texid]; th = tex.shape[0]; tw = tex.shape[1]
                    u = (a0*uv[i0,0] + a1*uv[i1,0] + a2*uv[i2,0]) / asum
                    v = (a0*uv[i0,1] + a1*uv[i1,1] + a2*uv[i2,1]) / asum
                    uu = u - math.floor(u); vv = v - math.floor(v)
                    fx = uu * (tw - 1); fy = vv * (th - 1)
                    xlo = int(math.floor(fx)); ylo = int(math.floor(fy))
                    xhi = xlo + 1
                    if xhi > tw - 1: xhi = 0
                    yhi = ylo + 1
                    if yhi > th - 1: yhi = th - 1
                    tx = fx - math.floor(fx); ty = fy - math.floor(fy)
                    tr = (tex[ylo,xlo,0]*(1-tx) + tex[ylo,xhi,0]*tx)*(1-ty) + (tex[yhi,xlo,0]*(1-tx) + tex[yhi,xhi,0]*tx)*ty
                    tg = (tex[ylo,xlo,1]*(1-tx) + tex[ylo,xhi,1]*tx)*(1-ty) + (tex[yhi,xlo,1]*(1-tx) + tex[yhi,xhi,1]*tx)*ty
                    tb = (tex[ylo,xlo,2]*(1-tx) + tex[ylo,xhi,2]*tx)*(1-ty) + (tex[yhi,xlo,2]*(1-tx) + tex[yhi,xhi,2]*tx)*ty
                    cr *= tr; cg *= tg; cb *= tb
                vx = cam_pos[0] - px; vy = cam_pos[1] - py; vz = cam_pos[2] - pz
                vl = math.sqrt(vx*vx + vy*vy + vz*vz) or 1.0
                vx /= vl; vy /= vl; vz /= vl
                if nx*vx + ny*vy + nz*vz < 0.0:
                    nx = -nx; ny = -ny; nz = -nz
                amb = 0.30 + 0.10 * ny
                lr = cr * amb; lg = cg * amb; lb = cb * amb
                for li in range(ndir):
                    lx = ddir[li,0]; ly = ddir[li,1]; lz = ddir[li,2]
                    dif = nx*lx + ny*ly + nz*lz
                    if dif <= 0.0: continue
                    lr += cr * dcol[li,0] * dif; lg += cg * dcol[li,1] * dif; lb += cb * dcol[li,2] * dif
                    hx = lx + vx; hy = ly + vy; hz = lz + vz
                    hl = math.sqrt(hx*hx + hy*hy + hz*hz) or 1.0
                    sp = nx*(hx/hl) + ny*(hy/hl) + nz*(hz/hl)
                    if sp > 0.0:
                        sv = math.pow(sp, shin) * specstr * dif
                        lr += dcol[li,0] * sv; lg += dcol[li,1] * sv; lb += dcol[li,2] * sv
                for pi in range(npt):
                    lx = ppos[pi,0] - px; ly = ppos[pi,1] - py; lz = ppos[pi,2] - pz
                    d2 = lx*lx + ly*ly + lz*lz
                    dist = math.sqrt(d2) or 1.0
                    lx /= dist; ly /= dist; lz /= dist
                    dif = nx*lx + ny*ly + nz*lz
                    if dif <= 0.0: continue
                    att = 1.0 / (1.0 + 0.10 * d2)
                    lr += cr * pcol[pi,0] * dif * att; lg += cg * pcol[pi,1] * dif * att; lb += cb * pcol[pi,2] * dif * att
                    hx = lx + vx; hy = ly + vy; hz = lz + vz
                    hl = math.sqrt(hx*hx + hy*hy + hz*hz) or 1.0
                    sp = nx*(hx/hl) + ny*(hy/hl) + nz*(hz/hl)
                    if sp > 0.0:
                        sv = math.pow(sp, shin) * specstr * dif * att
                        lr += pcol[pi,0] * sv; lg += pcol[pi,1] * sv; lb += pcol[pi,2] * sv
                lr += cr * emis; lg += cg * emis; lb += cb * emis
                ff = math.exp(-zc * fog_den)
                lr = lr * ff + fog_r * (1.0 - ff); lg = lg * ff + fog_g * (1.0 - ff); lb = lb * ff + fog_b * (1.0 - ff)
                zb[yy, xx] = zc
                fb[yy, xx, 0] = np.uint8(min(1.0, max(0.0, lr)) * 255.0)
                fb[yy, xx, 1] = np.uint8(min(1.0, max(0.0, lg)) * 255.0)
                fb[yy, xx, 2] = np.uint8(min(1.0, max(0.0, lb)) * 255.0)

class Cam3:
    def __init__(self, pos, look, fov=42):
        self.pos = np.array(pos, float)
        f = np.array(look, float) - self.pos; f = f / (np.linalg.norm(f) or 1); self.fwd = f
        r = np.cross(np.array([0, 1, 0.0]), f); r = r / (np.linalg.norm(r) or 1); self.right = r
        self.up = np.cross(f, r)
        self.focal = (H/2) / math.tan(math.radians(fov/2))

def _bg_gradient(top, mid, bot):
    bg = np.zeros((H, 3), np.float64)
    for y in range(H):
        t = y / H
        c = [top[i] + (mid[i]-top[i]) * (t*2) if t < .5 else mid[i] + (bot[i]-mid[i]) * ((t-.5)*2) for i in range(3)]
        bg[y] = [v/255 for v in c]
    return bg
BGS = {"hall": _bg_gradient((26, 18, 42), (56, 34, 50), (68, 40, 34)),
       "walls": _bg_gradient((58, 38, 92), (196, 96, 84), (255, 176, 96))}
BGS["close"] = BGS["hall"]; BGS["pit"] = BGS["hall"]
FOGS = {"hall": (0.14, 0.10, 0.11, 0.010), "walls": (0.74, 0.44, 0.32, 0.007)}
FOGS["close"] = FOGS["hall"]; FOGS["pit"] = (0.20, 0.10, 0.08, 0.010)

DIR_DIR = np.array([[-0.55, 0.72, -0.42], [0.72, 0.22, -0.45], [0.12, 0.38, 0.92]], np.float64)
DIR_DIR = (DIR_DIR / np.linalg.norm(DIR_DIR, axis=1, keepdims=True))
DIR_COL = np.array([[0.80, 0.73, 0.60], [0.20, 0.24, 0.32], [0.55, 0.40, 0.26]], np.float64)

# ---------------- cena estatica ----------------
def _column(b, cx, cz):
    stone = M_((172, 150, 132), tex="fluting", shininess=10, spec=0.18)
    trim = M_((216, 168, 92), shininess=26, spec=0.5)
    base_m = M_((150, 128, 112), tex="stone", shininess=8, spec=0.15)
    # plinto + base + fuste + capitulo
    box_at(b, (cx, 0.16, cz), (1.05, 0.32, 1.05), base_m)
    b.add(mesh_cylinder(0.50, 0.44, 0.34, 18), base_m, off=(cx, 0.49, cz))
    b.add(mesh_cylinder(0.37, 0.34, 4.35, 18), stone, off=(cx, 2.84, cz))
    b.add(mesh_cylinder(0.46, 0.52, 0.36, 18), trim, off=(cx, 5.20, cz))
    box_at(b, (cx, 5.50, cz), (1.02, 0.24, 1.02), base_m)

def _window(b, cx, base_y=1.7, w=1.15, h=2.5, z=8.10):
    glow = M_((255, 255, 255), tex="window", shininess=0, spec=0.0, emissive=0.40)
    frame = M_((168, 146, 128), tex="stone", shininess=8, spec=0.15)
    dark = M_((70, 50, 44), shininess=6, spec=0.1)
    b.add(mesh_arch(cx, base_y, w, h, z), glow)
    pts = arch_outline(cx, base_y, w*1.16, h*1.07, z - 0.06)
    for i in range(len(pts) - 1):
        limb(b, pts[i], pts[i+1], 0.085, frame, seg=8, taper=1.0)
    limb(b, pts[-1], pts[0], 0.085, frame, seg=8, taper=1.0)
    box_at(b, (cx, base_y + h*0.42, z - 0.07), (0.07, h*0.92, 0.07), dark)
    box_at(b, (cx, base_y + h*0.40, z - 0.07), (w*0.92, 0.07, 0.07), dark)
    box_at(b, (cx, base_y - 0.09, z - 0.10), (w*1.35, 0.16, 0.22), frame)

def _curtain(b, cx, cz):
    red = M_((158, 40, 52), tex="fabric", shininess=7, spec=0.12)
    gold = M_((220, 170, 80), shininess=26, spec=0.5)
    wave = lambda u, v: math.sin(u * math.pi * 10) * 0.085 * (0.55 + 0.45 * math.sin(v * math.pi))
    b.add(mesh_plane_xy(1.15, 4.6, 24, 10, wave_z=wave), red, off=(cx, 3.05, cz))
    box_at(b, (cx, 5.42, cz), (1.42, 0.30, 0.34), gold)
    b.add(mesh_torus(0.62, 0.045, 18, 6), gold, off=(cx, 2.05, cz - 0.12))

def _throne(b):
    red = M_((150, 44, 56), tex="fabric", shininess=9, spec=0.2)
    purple = M_((70, 44, 140), tex="fabric", shininess=9, spec=0.2)
    gold = M_((226, 176, 84), shininess=30, spec=0.6)
    stone = M_((150, 128, 112), tex="stone", shininess=8, spec=0.15)
    box_at(b, (0, 0.14, 6.9), (2.6, 0.28, 1.9), stone)
    box_at(b, (0, 0.42, 7.1), (2.1, 0.28, 1.5), stone)
    box_at(b, (0, 0.98, 7.15), (1.55, 0.55, 1.05), purple)
    box_at(b, (0, 1.95, 7.45), (1.65, 2.15, 0.55), red)
    box_at(b, (0, 3.08, 7.45), (1.9, 0.22, 0.7), gold)
    box_at(b, (0, 1.05, 7.82), (0.14, 1.9, 0.1), gold)
    for sx in (-1, 1):
        limb(b, (sx*0.88, 1.45, 7.35), (sx*0.88, 1.45, 6.75), 0.11, gold, seg=10)
        ball_at(b, (sx*0.88, 1.45, 6.68), 0.16, gold)
    pass  # crista removida (losango flutuante)

def _banner(b, cx, cz):
    mat = M_((255, 255, 255), tex="banner", shininess=8, spec=0.15)
    gold = M_((220, 170, 80), shininess=26, spec=0.5)
    wave = lambda u, v: math.sin(u * math.pi * 3 + v * 2) * 0.05
    b.add(mesh_plane_xy(0.95, 3.1, 10, 12, wave_z=wave), mat, off=(cx, 3.15, cz))
    limb(b, (cx-0.62, 4.78, cz), (cx+0.62, 4.78, cz), 0.045, gold, seg=8, taper=1.0)
    for i in range(7):
        cone_between(b, (cx-0.39+i*0.13, 1.62, cz), (cx-0.39+i*0.13, 1.44, cz), 0.035, gold, seg=6)

def _chandelier(b, pos):
    x, y, z = pos
    gold = M_((232, 190, 80), shininess=34, spec=0.65)
    wax = M_((246, 238, 220), shininess=10, spec=0.15)
    flame = M_((255, 176, 64), shininess=0, spec=0.0, emissive=1.5)
    crystal = M_((196, 220, 255), shininess=48, spec=0.8, emissive=0.25)
    darkm = M_((60, 48, 52), shininess=16, spec=0.4)
    limb(b, (x, y + 2.3, z), (x, y + 0.18, z), 0.04, darkm, seg=8, taper=1.0)
    ball_at(b, (x, y, z), 0.13, gold)
    b.add(mesh_torus(0.62, 0.045, 28, 8), gold, off=(x, y, z))
    for i in range(8):
        a = i/8 * 2*math.pi
        px, pz = x + math.cos(a)*0.62, z + math.sin(a)*0.62
        limb(b, (px, y + 0.02, pz), (px, y + 0.24, pz), 0.038, wax, seg=8, taper=0.85)
        cone_between(b, (px, y + 0.24, pz), (px, y + 0.42, pz), 0.045, flame, seg=8)
    for i in range(6):
        a = i/6 * 2*math.pi + 0.26
        px, pz = x + math.cos(a)*0.62, z + math.sin(a)*0.62
        M = np.diag([0.07, 0.16, 0.07]).astype(np.float32)
        b.add(mesh_octa(1.0), crystal, M=M, off=(px, y - 0.24, pz))

def _hall_static(with_pit=False):
    b = Builder()
    floor_m = M_((255, 255, 255), tex="floor", shininess=22, spec=0.18)
    stone = M_((170, 148, 126), tex="stone", shininess=8, spec=0.16)
    gold = M_((226, 176, 84), shininess=30, spec=0.6)
    wood = M_((96, 66, 48), tex="fabric", shininess=7, spec=0.12)
    if not with_pit:
        b.add(mesh_plane_xz(16, 13.5, 1, 1, repeat=5.0), floor_m, off=(0, 0, 3.0))
    else:
        cx, hw = 0.85, 1.7; za, zb = 2.1, 4.3
        b.add(mesh_plane_xz(hw*2 + 8 - 1.7 - 0.85, 13.5, 1, 1, repeat=5.0), floor_m, off=(-8 + (cx-hw+8)/2 - (cx-hw+8)/2 + (-8 + (cx-hw))/2 - 0, 0, 3.0)) if False else None
        # 4 pecas ao redor do fosso (x: cx+-hw, z: za..zb)
        left_w = (cx-hw) - (-8); right_w = 8 - (cx+hw)
        b.add(mesh_plane_xz(left_w, 13.5, 1, 1, repeat=3.0), floor_m, off=(-8+left_w/2, 0, 3.0))
        b.add(mesh_plane_xz(right_w, 13.5, 1, 1, repeat=3.0), floor_m, off=(cx+hw+right_w/2, 0, 3.0))
        b.add(mesh_plane_xz(hw*2, za+3.5, 1, 1, repeat=2.0), floor_m, off=(cx, 0, (-3.5+za)/2))
        b.add(mesh_plane_xz(hw*2, 9.75-zb, 1, 1, repeat=2.0), floor_m, off=(cx, 0, (zb+9.75)/2))
        darkpit = M_((34, 26, 26), shininess=4, spec=0.05)
        lava = M_((255, 255, 255), tex="lava", shininess=0, spec=0.0, emissive=0.80)
        for (ccx, ccz, ssx, ssz) in [(cx-hw-0.03, (za+zb)/2, 0.06, zb-za), (cx+hw+0.03, (za+zb)/2, 0.06, zb-za),
                                     (cx, za-0.03, hw*2, 0.06), (cx, zb+0.03, hw*2, 0.06)]:
            box_at(b, (ccx, -0.28, ccz), (ssx, 0.56, ssz), darkpit)
        b.add(mesh_plane_xz(hw*2-0.15, (zb-za)-0.15, 1, 1, repeat=2.0), lava, off=(cx, -0.55, (za+zb)/2))
        for (ccx, ccz, ssx, ssz) in [(cx-hw-0.10, (za+zb)/2, 0.20, (zb-za)+0.4), (cx+hw+0.10, (za+zb)/2, 0.20, (zb-za)+0.4),
                                     (cx, za-0.10, hw*2+0.4, 0.20), (cx, zb+0.10, hw*2+0.4, 0.20)]:
            box_at(b, (ccx, 0.055, ccz), (ssx, 0.11, ssz), stone)
    carpet_m = M_((255, 255, 255), tex="carpet", shininess=6, spec=0.10)
    if with_pit:
        b.add(mesh_plane_xz(2.5, 5.25, 1, 1, repeat=1.0), carpet_m, off=(0, 0.018, -0.57))
        b.add(mesh_plane_xz(2.5, 4.25, 1, 1, repeat=1.0), carpet_m, off=(0, 0.018, 6.47))
    else:
        b.add(mesh_plane_xz(2.5, 11.8, 1, 1, repeat=1.0), carpet_m, off=(0, 0.018, 2.7))
    box_at(b, (0, 3.1, 8.45), (15, 6.4, 0.5), stone)
    box_at(b, (0, 0.32, 8.32), (15, 0.64, 0.72), wood)
    box_at(b, (0, 5.78, 8.14), (15, 0.13, 0.10), gold)
    for wx in (-4.6, -1.8, 1.8, 4.6): _window(b, wx)
    for sx in (-3.2, 3.2): _curtain(b, sx, 7.92)
    _throne(b)
    for (cx, cz) in ((-4.6, 4.2), (4.6, 4.2), (-2.6, 6.4), (2.6, 6.4)): _column(b, cx, cz)
    for sx in (-5.6, 5.6): _banner(b, sx, 5.95)
    for zz in (1.0, 4.0, 7.0):
        box_at(b, (0, 6.15, zz), (13.5, 0.38, 0.55), wood)
    _chandelier(b, (-1.9, 4.25, 5.8)); _chandelier(b, (1.9, 4.25, 5.8))
    return b.finalize()

def _walls_static():
    b = Builder()
    floor_m = M_((255, 255, 255), tex="floor", shininess=18, spec=0.28)
    stone = M_((176, 152, 128), tex="stone", shininess=8, spec=0.16)
    stone_d = M_((138, 116, 100), tex="stone", shininess=8, spec=0.14)
    wood = M_((96, 66, 48), tex="fabric", shininess=7, spec=0.12)
    iron = M_((62, 58, 66), shininess=22, spec=0.55)
    redm = M_((186, 52, 62), tex="fabric", shininess=8, spec=0.15)
    sky_m = M_((255, 255, 255), tex="sky", shininess=0, spec=0.0, emissive=0.32)
    b.add(mesh_plane_xy(48, 22, 1, 1), sky_m, off=(0, 7.5, 20.0))
    b.add(mesh_plane_xz(17, 12), floor_m, off=(0, 0, 3.6))
    box_at(b, (0, 1.95, 8.2), (16, 3.9, 0.8), stone)
    for i in range(13):
        box_at(b, (-7.2 + i*1.2, 4.18, 8.2), (0.64, 0.56, 0.8), stone)
    for sx in (-3.55, 3.55):
        box_at(b, (sx, 2.95, 8.2), (2.1, 5.9, 1.3), stone)
        box_at(b, (sx, 6.02, 8.2), (2.5, 0.28, 1.6), stone_d)
        b.add(mesh_cylinder(0.02, 1.45, 1.5, 14), M_((120, 52, 64), shininess=10, spec=0.2), off=(sx, 6.9, 8.2))
        limb(b, (sx, 6.1, 8.2), (sx, 7.75, 8.2), 0.035, iron, seg=8, taper=1.0)
        ball_at(b, (sx, 7.66, 8.2), 0.09, M_((226, 176, 84), shininess=30, spec=0.6))
    # torres distantes
    for sx in (-4.7, 4.7):
        box_at(b, (sx, 1.8, 13.5), (1.7, 3.6, 1.2), M_((94, 70, 88), shininess=5, spec=0.08))
        b.add(mesh_cylinder(0.02, 1.15, 1.2, 10), M_((80, 56, 76), shininess=5, spec=0.08), off=(sx, 4.2, 13.5))
    # portao em arco + grades
    dark_open = M_((40, 32, 44), shininess=4, spec=0.05)
    b.add(mesh_arch(0, 0.0, 3.0, 3.3, 7.78), dark_open)
    pts = arch_outline(0, 0.0, 3.3, 3.55, 7.72)
    for i in range(len(pts)-1): limb(b, pts[i], pts[i+1], 0.11, stone_d, seg=8, taper=1.0)
    limb(b, pts[-1], pts[0], 0.11, stone_d, seg=8, taper=1.0)
    for gx in (-1.05, -0.55, 0.0, 0.55, 1.05):
        limb(b, (gx, 0.08, 7.70), (gx, 2.55, 7.70), 0.045, iron, seg=8, taper=1.0)
    for gy in (0.7, 1.6, 2.45):
        limb(b, (-1.25, gy, 7.70), (1.25, gy, 7.70), 0.04, iron, seg=8, taper=1.0)
    # sol
    ball_at(b, (3.2, 5.4, 16.0), 0.95, M_((255, 196, 110), shininess=0, spec=0.0, emissive=1.05), lon=20, lat=14)
    return b.finalize()

STATIC = {}
def get_static(variant):
    key = "walls" if variant == "walls" else ("pit" if variant == "pit" else "hall")
    if key not in STATIC:
        STATIC[key] = _walls_static() if key == "walls" else _hall_static(with_pit=(key == "pit"))
    return STATIC[key]

# ---------------- personagens ----------------
def _rings_mesh(b, rings, R, F, mat, seg=14):
    # rings: [(centre(3), rx, rz)]
    verts = []; norms = []; uvs = []; faces = []
    for ri, (cen, rx, rz) in enumerate(rings):
        cen = np.array(cen, float)
        for j in range(seg + 1):
            a = 2*math.pi*j/seg
            off = R*(math.cos(a)*rx) + F*(math.sin(a)*rz)
            verts.append(cen + off)
            n = R*math.cos(a) + F*math.sin(a); n[1] += 0.18
            norms.append(n); uvs.append((j/seg, ri/max(len(rings)-1, 1)))
    verts = np.array(verts, np.float32); norms = _norm_rows(np.array(norms, np.float32)); uvs = np.array(uvs, np.float32)
    for i in range(len(rings)-1):
        for j in range(seg):
            a = i*(seg+1)+j; bb = a+1; c = a+seg+1; dd = c+1
            faces += [(a, c, bb), (bb, c, dd)]
    b.add((verts, norms, uvs, np.array(faces, np.int32)), mat)

def build_character(b, c):
    J = legacy.char_points(c); s = J["s"]
    yaw = math.radians(c.get("yaw", 0))
    F = np.array([math.sin(yaw), 0, -math.cos(yaw)]); R = np.array([math.cos(yaw), 0, math.sin(yaw)])
    U = np.array([0., 1, 0])
    robe_c = c.get("robe", (126, 58, 242)); robe_d = shade255(robe_c, 0.72)
    m_robe = M_(robe_c, tex="fabric", shininess=9, spec=0.18)
    m_robe_d = M_(robe_d, tex="fabric", shininess=9, spec=0.18)
    m_gold = M_((240, 196, 84), shininess=30, spec=0.6)
    m_pants = M_((238, 232, 220), tex="fabric", shininess=8, spec=0.12)
    m_shoe = M_((52, 40, 48), shininess=20, spec=0.4)
    m_hand = M_((246, 242, 234), shininess=10, spec=0.15)
    m_skin = M_((240, 226, 212), shininess=10, spec=0.15)
    # sombra de contacto (ancoragem visual)
    x, z = c["pos"]
    b.add(mesh_disc(0.40*s, 20), M_((72, 60, 64), shininess=2, spec=0.0), M=np.diag([1.25, 1, 0.55]).astype(np.float32), off=(x, 0.028, z))
    # pernas + sapatos
    for hip, knee, foot in ((J["hip_l"], J["knee_l"], J["foot_l"]), (J["hip_r"], J["knee_r"], J["foot_r"])):
        limb(b, hip, knee, 0.072*s, m_robe_d, seg=10)
        limb(b, knee, foot, 0.056*s, m_pants, seg=10)
        ball_at(b, knee, 0.068*s, m_robe_d, lon=12, lat=9)
        Msh = np.column_stack([R*0.10*s, U*0.058*s, F*0.17*s]).astype(np.float32)
        b.add(sphere_mesh(14, 10), m_shoe, M=Msh, off=np.array(foot) + F*0.045*s + np.array([0, 0.040*s, 0]))
    # robe: saia + torso em aneis
    hem_c = (np.array(J["hem_l"]) + np.array(J["hem_r"])) / 2
    hip_c = (np.array(J["hip_l"]) + np.array(J["hip_r"])) / 2
    sh_c = (np.array(J["sh_l"]) + np.array(J["sh_r"])) / 2
    neck_c = sh_c + np.array([0, 0.06*s, 0])
    def lerp3(a, bb, t): return a + (np.array(bb) - np.array(a)) * t
    rings = [(hem_c, 0.37*s, 0.25*s),
             (lerp3(hem_c, hip_c, .55), 0.30*s, 0.205*s),
             (hip_c + np.array([0, 0.03*s, 0]), 0.228*s, 0.168*s),
             (lerp3(hip_c, sh_c, .5), 0.248*s, 0.178*s),
             (lerp3(hip_c, sh_c, .88), 0.268*s, 0.188*s),
             (neck_c, 0.195*s, 0.140*s)]
    _rings_mesh(b, rings, R, F, m_robe)
    # cinto + gola
    _rings_mesh(b, [(hip_c + np.array([0, 0.05*s, 0]), 0.238*s, 0.178*s),
                    (hip_c + np.array([0, 0.17*s, 0]), 0.242*s, 0.180*s)], R, F, m_gold, seg=16)
    _rings_mesh(b, [(neck_c + np.array([0, -0.10*s, 0]), 0.205*s, 0.150*s),
                    (neck_c + np.array([0, -0.02*s, 0]), 0.198*s, 0.144*s)], R, F, m_robe_d, seg=16)
    # faixa X dourada no peito
    limb(b, np.array(J["sh_l"]) + F*0.185*s, np.array(J["hip_r"]) + F*0.175*s, 0.032*s, m_gold, seg=4, taper=1.0)
    limb(b, np.array(J["sh_r"]) + F*0.185*s, np.array(J["hip_l"]) + F*0.175*s, 0.032*s, m_gold, seg=4, taper=1.0)
    # bracos articulados + ombreiras + maos
    for sh, el, hand in ((J["sh_l"], J["elbow_l"], J["hand_l"]), (J["sh_r"], J["elbow_r"], J["hand_r"])):
        limb(b, sh, el, 0.084*s, m_robe, seg=10)
        limb(b, el, hand, 0.064*s, m_robe_d, seg=10)
        ball_at(b, sh, 0.112*s, m_robe, lon=12, lat=9)
        ball_at(b, el, 0.068*s, m_robe_d, lon=12, lat=9)
        ball_at(b, hand, 0.082*s, m_hand, lon=14, lat=10)
    # pescoco + cabeca com textura de rosto
    limb(b, sh_c, np.array(J["head"]) - np.array([0, 0.15*s, 0]), 0.072*s, m_skin, seg=10)
    tilt = math.radians(c.get("tilt", 0.0))
    # base rolada: eixos (F, U', R') com roll em torno de F
    U2 = U*math.cos(tilt) + R*math.sin(tilt)
    R2 = -U*math.sin(tilt) + R*math.cos(tilt)
    r_head = 0.215*s
    Mhead = np.column_stack([F*r_head, U2*r_head, R2*r_head]).astype(np.float32)
    expr = c.get("expr", "serio")
    m_face = M_((255, 255, 255), tex="face_" + expr, shininess=12, spec=0.18)
    b.add(sphere_mesh(24, 16, uv_shift=0.5), m_face, M=Mhead, off=J["head"])
    hc = np.array(J["head"], float)
    role = c.get("role", "corte")
    if role == "imperador":
        m_cap = M_((70, 44, 140), tex="fabric", shininess=10, spec=0.2)
        Mcap = np.column_stack([F*0.205*s, U2*0.175*s, R2*0.205*s]).astype(np.float32)
        # cilindro unitario (r=1,h=1 eixo Y) -> mapear eixo Y p/ U2: colunas (F, U2, R2)
        b.add(mesh_cylinder(0.82, 1.0, 1.0, 18), m_cap, M=Mcap, off=hc + U2*0.20*s)
        Mband = np.column_stack([F*0.222*s, U2*0.055*s, R2*0.222*s]).astype(np.float32)
        b.add(mesh_cylinder(1.0, 1.0, 1.0, 18), m_gold, M=Mband, off=hc + U2*0.125*s)
        ball_at(b, hc + F*0.185*s + U2*0.20*s, 0.045*s, m_gold, lon=12, lat=9)
    elif role == "guarda":
        m_helm = M_((176, 184, 198), shininess=38, spec=0.65)
        Mh = np.column_stack([F*r_head*1.08, U2*r_head*1.08, R2*r_head*1.08]).astype(np.float32)
        b.add(sphere_mesh(18, 10, theta_max=math.pi*0.44, cap=True), m_helm, M=Mh, off=hc + U2*0.055*s)
        Mt = np.column_stack([F*0.248*s, U2*0.022*s, R2*0.248*s]).astype(np.float32)
        b.add(mesh_torus(1.0, 0.10, 22, 6), m_gold, M=Mt, off=hc + U2*0.085*s)
        cone_between(b, hc + U2*0.24*s - F*0.03*s, hc + U2*0.52*s - F*0.16*s, 0.050*s, M_((200, 60, 70), tex="fabric", shininess=8, spec=0.15), seg=8)
    else:
        m_hat = M_((40, 36, 48), shininess=10, spec=0.2)
        Mhat = np.column_stack([F*0.165*s, U2*0.15*s, R2*0.165*s]).astype(np.float32)
        b.add(mesh_cylinder(0.9, 1.0, 1.0, 16), m_hat, M=Mhat, off=hc + U2*0.22*s)
        ball_at(b, hc + U2*0.335*s, 0.042*s, m_gold, lon=12, lat=9)

# ---------------- jarro + dragoes ----------------
JAR_PROFILE = [(0.0, 0.0), (0.52, 0.0), (0.78, 0.07), (0.98, 0.20), (1.0, 0.34), (0.90, 0.50),
               (0.74, 0.64), (0.58, 0.76), (0.56, 0.85), (0.68, 0.93), (0.74, 1.0)]
JAR_CACHE = {}
def jar_template(height, radius):
    key = (round(height, 3), round(radius, 3))
    if key not in JAR_CACHE:
        prof = [(r*radius, y*height) for r, y in JAR_PROFILE]
        JAR_CACHE[key] = mesh_lathe(prof, seg=28)
    return JAR_CACHE[key]

DRAGON_TEMPLATE = None
def dragon_template():
    global DRAGON_TEMPLATE
    if DRAGON_TEMPLATE is not None: return DRAGON_TEMPLATE
    b = Builder()
    gold = M_((236, 190, 80), shininess=36, spec=0.65)
    goldd = M_((180, 138, 44), shininess=30, spec=0.55)
    eye = M_((48, 30, 18), shininess=24, spec=0.5)
    # cranio escalado (focinho = +Z local)
    M = np.diag([0.095, 0.085, 0.150]).astype(np.float32)
    b.add_multi((lambda m: (m[0], m[1], m[2], m[3], np.full(len(m[3]), gold, np.int32)))(sphere_mesh(14, 10)), M=M)
    cone_between(b, (0, -0.01, 0.12), (0, -0.05, 0.34), 0.072, goldd, seg=10)
    for sx in (-1, 1):
        cone_between(b, (sx*0.055, 0.055, -0.05), (sx*0.10, 0.135, -0.155), 0.026, goldd, seg=7)
        ball_at(b, (sx*0.072, 0.028, 0.105), 0.021, eye, lon=8, lat=6)
        cone_between(b, (sx*0.085, 0.01, -0.02), (sx*0.17, 0.045, -0.06), 0.022, gold, seg=7)
    DRAGON_TEMPLATE = b.finalize()
    return DRAGON_TEMPLATE

def build_jar(b, j, cam, t):
    base = np.array(j["base"], float); h = j.get("height", 2.0); r = j.get("radius", 0.65)
    tilt = j.get("tilt", 0.0); nd = j.get("dragons", 13)
    v_start = b.nv
    bronze = M_((255, 255, 255), tex="bronze", shininess=30, spec=0.55)
    gold = M_((236, 190, 80), shininess=36, spec=0.65)
    b.add(jar_template(h, r), bronze, off=base)
    # boca: diametro escuro + aro
    b.add(mesh_disc(r*0.62, 24), M_((34, 24, 14), shininess=4, spec=0.05), off=base + np.array([0, h*0.94, 0]))
    Mt = np.diag([1.0, 1.0, 1.0]).astype(np.float32)
    torus = mesh_torus(r*0.70, r*0.085, 26, 8)
    b.add(torus, M_((206, 158, 74), shininess=32, spec=0.6), off=base + np.array([0, h*0.99, 0]))
    # dragoes ao redor da boca (arco frontal relativo a camera)
    fwd_h = np.array([cam.fwd[0], 0, cam.fwd[2]]); fwd_h = fwd_h / (np.linalg.norm(fwd_h) or 1)
    right_h = np.array([cam.right[0], 0, cam.right[2]]); right_h = right_h / (np.linalg.norm(right_h) or 1)
    top_c = base + np.array([0, h*0.99, 0])
    tmpl = dragon_template()
    for i in range(nd):
        a = math.pi/2 + 2*math.pi*i/max(1, nd)  # circulo completo ao redor do jarro
        off = np.cos(a) * right_h * r*1.00 + math.sin(a) * (-fwd_h) * r*1.00
        bob = 0.05 * math.sin(t * 2 + i * 1.7)
        hp = top_c + off + np.array([0, bob + 0.03, 0])
        unit = off / max(np.linalg.norm(off), 1e-9)
        neck_low = base + unit * r*0.60 + np.array([0, h*0.82, 0])  # nasce na superficie do jarro
        limb(b, neck_low, hp, 0.052, gold, seg=8, taper=0.9)
        fwd_dir = off * 1.35 + np.array([0, -0.20, 0])  # focinho p/ fora, levemente p/ baixo
        fwd_dir = fwd_dir / (np.linalg.norm(fwd_dir) or 1)
        upv = np.array([0, 1., 0]) - fwd_dir * fwd_dir[1]
        upv = upv / (np.linalg.norm(upv) or 1)
        xv = np.cross(upv, fwd_dir); xv = xv / (np.linalg.norm(xv) or 1)
        M = np.column_stack([xv*1.35, upv*1.35, fwd_dir*1.35]).astype(np.float32)
        b.add_multi(tmpl, M=M, off=hp)
    if tilt:
        centre = base + np.array([0, h/2, 0])
        b.rotate_range(v_start, b.nv, centre, cam.fwd, tilt)

def build_ball(b, ball):
    ball_at(b, ball["pos"], ball.get("r", 0.16),
            M_((242, 198, 86), shininess=52, spec=0.9, emissive=0.25 + 0.8 * ball.get("glow", 0.0)), lon=20, lat=14)

def build_flames(b, t_local):
    org = M_((232, 102, 30), shininess=0, spec=0.0, emissive=1.05)
    yel = M_((255, 214, 120), shininess=0, spec=0.0, emissive=1.15)
    cx = 0.85
    for i, fx in enumerate((cx-1.3, cx-0.65, cx, cx+0.65, cx+1.3)):
        hgt = 0.55 + 0.22 * math.sin(t_local * 7 + i * 1.7)
        for zz in (2.5, 3.9):
            tip = (fx + 0.05 * math.sin(t_local * 6 + i), hgt, zz)
            cone_between(b, (fx, -0.45, zz), tip, 0.17, org, seg=9)
            cone_between(b, (fx, -0.45, zz), (fx, hgt*0.55, zz), 0.09, yel, seg=8)

def build_flag(b, sx, t):
    red = M_((190, 52, 62), tex="fabric", shininess=8, spec=0.15)
    verts, norms, uvs, faces = [], [], [], []
    nx, ny = 10, 5
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            u, v = ix/nx, iy/ny
            dirx = -1.0 if sx > 0 else 1.0
            x = sx + dirx * u * 0.85
            y = 7.68 - v * 0.30 + math.sin(u*6 - t*7) * 0.05 * u
            z = 8.2 + math.sin(u*5 - t*6) * 0.10 * u
            verts.append([x, y, z]); norms.append([0, 0, -1]); uvs.append((u, 1-v))
    for iy in range(ny):
        for ix in range(nx):
            a = iy*(nx+1)+ix; bb = a+1; c = a+nx+1; dd = c+1
            faces += [(a, bb, c), (bb, dd, c)]
    b.add((np.array(verts, np.float32), np.array(norms, np.float32), np.array(uvs, np.float32), np.array(faces, np.int32)), red)

def build_foreground(b):
    m = M_((52, 42, 62), tex="stone", shininess=6, spec=0.12)
    box_at(b, (-5.4, 3.2, -2.2), (1.6, 7.5, 1.6), m)
    box_at(b, (5.4, 3.2, -2.2), (1.6, 7.5, 1.6), m)

# ---------------- montagem por frame ----------------
def render_state(state, t_local, t_global):
    cam = Cam3(state["camera_pos"], state["camera_look"], state.get("fov", 42))
    variant = state.get("variant", "hall")
    static = get_static(variant)
    b = Builder()
    # copia estatica via add_multi de arrays ja montados
    b.add_multi(static)
    # caixas/correntes declarados pela cena
    for bx in state.get("boxes", []):
        # cor da caixa -> material (pedestal de pedra / barra escura)
        col = bx["color"]
        mm = M_(col, tex="stone", shininess=8, spec=0.15) if col[0] > 100 else M_(col, shininess=16, spec=0.4)
        box_at(b, bx["center"], bx["size"], mm, bx.get("yaw", 0))
    if state.get("chains"):
        mm = M_((74, 60, 66), shininess=18, spec=0.45)
        for (p1, p2) in state["chains"]:
            limb(b, p1, p2, 0.028, mm, seg=6, taper=1.0)
    if variant == "pit":
        build_flames(b, t_local)
    if variant == "walls":
        # bandeiras animadas so aparecem aqui (torres existem na estatica walls)
        build_flag(b, -3.55, t_global); build_flag(b, 3.55, t_global)
    if "jar" in state and state["jar"]:
        build_jar(b, state["jar"], cam, t_local)
    if "ball" in state and state["ball"]:
        build_ball(b, state["ball"])
    chars = sorted(state.get("characters", []),
                   key=lambda c: float(np.dot(np.array([c["pos"][0], 1, c["pos"][1]]) - cam.pos, cam.fwd)), reverse=True)
    for c in chars:
        build_character(b, c)
    if state.get("foreground", True) and variant != "walls":
        build_foreground(b)
    V, N, U, F, FM = b.finalize()
    # transformacao de vista + projecao (vetorizado)
    d = V.astype(np.float64) - cam.pos
    xc = d @ cam.right; yc = d @ cam.up; zc = d @ cam.fwd
    valid = zc > 0.15
    zsafe = np.where(valid, zc, 1.0)
    sx = (W/2 + cam.focal * xc / zsafe).astype(np.float64)
    sy = (H/2 - cam.focal * yc / zsafe).astype(np.float64)
    invw = np.where(valid, 1.0 / zsafe, 0.0)
    matcol, mattex, matpar = MATS.arrays()
    # luzes pontuais
    ppos, pcol = [], []
    flick = 1.0 + 0.07 * math.sin(t_global * 11) + 0.04 * math.sin(t_global * 23)
    if variant != "walls":
        for cp in ((-1.9, 4.25, 5.8), (1.9, 4.25, 5.8)):
            ppos.append(cp); pcol.append((2.4 * flick, 1.9 * flick, 1.15 * flick))
    if variant == "pit":
        fi = 2.6 + 0.9 * math.sin(t_local * 9.0) * math.sin(t_local * 5.3)
        ppos.append((0.85, 0.7, 3.2)); pcol.append((fi, fi*0.42, fi*0.12))
    ball = state.get("ball")
    if ball and ball.get("glow", 0) > 0.03:
        gi = ball["glow"] * 3.0
        ppos.append(tuple(ball["pos"])); pcol.append((gi, gi*0.8, gi*0.42))
    if not ppos:
        ppos = [(0, -10, 0)]; pcol = [(0, 0, 0)]
    fb = np.zeros((H, W, 3), np.uint8); zb = np.zeros((H, W), np.float64)
    fog = FOGS.get(variant, FOGS["hall"])
    rasterize(fb, zb, sx, sy, invw, N.astype(np.float64), V.astype(np.float64), U.astype(np.float64),
              F, FM, matcol, mattex, matpar, TEXLIST, DIR_DIR, DIR_COL,
              np.array(ppos, np.float64), np.array(pcol, np.float64), cam.pos,
              BGS.get(variant, BGS["hall"]), fog[0], fog[1], fog[2], fog[3])
    img = Image.fromarray(fb, "RGB").convert("RGBA")
    if state.get("flash", 0.0) > 0:
        ov = Image.new("RGBA", (W, H), (255, 246, 220, int(255 * max(0.0, min(1.0, state["flash"])))))
        img.alpha_composite(ov)
    img.alpha_composite(legacy.VIGNETTE)
    dr = ImageDraw.Draw(img)
    if state.get("hook_text"):
        fnt = legacy.font(92); txt = state["hook_text"]
        tw = dr.textlength(txt, font=fnt); x = (W - 140 - tw) / 2
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle([x-26, 268, x+tw+26, 408], radius=24, fill=(18, 12, 22, 165))
        img.alpha_composite(ov); dr = ImageDraw.Draw(img)
        dr.text((x + 3, 293), txt, font=fnt, fill=(24, 16, 10))
        dr.text((x, 290), txt, font=fnt, fill=(255, 214, 92))
    legacy.draw_captions(img, dr, t_global, state.get("caption_idx", int(t_global // 3)))
    return img.convert("RGB")
