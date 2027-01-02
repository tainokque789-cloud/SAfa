"""render3d.py — Renderizador 3D procedural CPU-only (Método D do plano).

Recria os 20s (9:16) do vídeo-alvo: stickmen 3D hierárquicos (fábrica única
buildStickman3D), cenário da Av. Paulista procedural (pedra portuguesa,
concreto manchado, ônibus, banca, balancim, suporte em L), câmeras de edição
TikTok (hook, whip tilt, zenital, pan, tracking + velocímetro), legendas
karaokê palavra-por-palavra (audio/words.json) e pôr do sol com fog.

Projeção perspectiva real + painter por profundidade + shading flat.
Rasterização via Pillow (C). Sem GPU, determinístico.

Uso:
  .venv/bin/python src/render3d.py --still 1.0,4.2,14.0,19.0 [--w 540 --h 960]
  .venv/bin/python src/render3d.py --mode preview   # 540x960  -> renders/preview.mp4
  .venv/bin/python src/render3d.py --mode final     # 1080x1920 -> web/video_final.mp4 (mux mix.wav)
"""
import argparse, json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.path.join(ROOT, "bin", "ffmpeg")
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
DUR, FPS = 20.0, 24

# ---------------- matemática básica ----------------
def clamp(v, a, b): return a if v < a else (b if v > b else v)
def lerp(a, b, t): return a + (b - a) * t
def smooth(t): t = clamp(t, 0, 1); return t * t * (3 - 2 * t)
def ease_in_out(t): return smooth(t)
def ease_in(t): t = clamp(t, 0, 1); return t * t * t
def ease_out(t): t = clamp(t, 0, 1); return 1 - (1 - t) ** 3
def vadd(a, b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def vsub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def vmul(a, s): return (a[0]*s, a[1]*s, a[2]*s)
def vdot(a, b): return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
def vcross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def vnorm(a):
    l = math.sqrt(vdot(a, a)) or 1e-9
    return (a[0]/l, a[1]/l, a[2]/l)
def vmix(a, b, t): return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))
def rot_axis(v, axis, ang):
    """Rodrigues: rotaciona v em torno de axis (unitário) por ang rad."""
    c, s = math.cos(ang), math.sin(ang)
    return vadd(vadd(vmul(v, c), vmul(vcross(axis, v), s)), vmul(axis, vdot(axis, v) * (1 - c)))

SUN_DIR = vnorm((-0.30, 0.34, -0.89))          # direção PARA o sol (oeste, fim de tarde)
FOG_RGB = (238, 158, 102)
def shade(rgb, normal, fog_depth=0.0):
    d = max(0.0, vdot(vnorm(normal), SUN_DIR))
    f = 0.52 + 0.62 * d
    r, g, b = rgb[0]*f*1.06, rgb[1]*f*0.98, rgb[2]*f*0.86
    if fog_depth > 0:
        k = min(0.78, 1 - math.exp(-fog_depth * 0.020))
        r, g, b = lerp(r, FOG_RGB[0], k), lerp(g, FOG_RGB[1], k), lerp(b, FOG_RGB[2], k)
    return (int(clamp(r, 0, 255)), int(clamp(g, 0, 255)), int(clamp(b, 0, 255)))

# ---------------- câmera ----------------
class Cam:
    def __init__(self, pos, target, W, H, vfov_deg=68.0, up_hint=(0, 1, 0)):
        self.pos, self.W, self.H = pos, W, H
        self.fwd = vnorm(vsub(target, pos))
        self.right = vnorm(vcross(self.fwd, up_hint))
        self.up = vcross(self.right, self.fwd)
        self.focal = (H / 2) / math.tan(math.radians(vfov_deg) / 2)
    def to_cam(self, p):
        d = vsub(p, self.pos)
        return (vdot(d, self.right), vdot(d, self.up), vdot(d, self.fwd))
    def project(self, p):
        cx, cy, cz = self.to_cam(p)
        if cz < 0.05: return None
        return (self.W/2 + cx * self.focal / cz, self.H/2 - cy * self.focal / cz, cz)
    def clip_poly_cam(self, pts_cam):
        """Sutherland–Hodgman: mantém cz >= 0.25."""
        out = list(pts_cam)
        for _ in range(1):
            inp, out = out, []
            if not inp: break
            S = inp[-1]
            for E in inp:
                ein, sin_ = E[2] >= 0.25, S[2] >= 0.25
                if ein:
                    if not sin_:
                        t = (0.25 - S[2]) / (E[2] - S[2])
                        out.append((lerp(S[0], E[0], t), lerp(S[1], E[1], t), 0.25))
                    out.append(E)
                elif sin_:
                    t = (0.25 - S[2]) / (E[2] - S[2])
                    out.append((lerp(S[0], E[0], t), lerp(S[1], E[1], t), 0.25))
                S = E
        return out
    def proj_poly(self, pts3d):
        cam_pts = [self.to_cam(p) for p in pts3d]
        clipped = self.clip_poly_cam(cam_pts)
        if len(clipped) < 3: return None
        pts2d = [(self.W/2 + x*self.focal/z, self.H/2 - y*self.focal/z) for x, y, z in clipped]
        depth = sum(p[2] for p in clipped) / len(clipped)
        # clip Sutherland ao retângulo da tela (evita arestas gigantes atravessando o quadro)
        m = 90.0
        bounds = [(0, -m, 1), (0, self.W+m, -1), (1, -m, 1), (1, self.H+m, -1)]
        for axis, val, keep in bounds:
            if not pts2d: break
            inp, out = pts2d, []
            S = inp[-1]
            for E in inp:
                ein = (E[axis] >= val) if keep > 0 else (E[axis] <= val)
                sin_ = (S[axis] >= val) if keep > 0 else (S[axis] <= val)
                if ein:
                    if not sin_:
                        t = (val - S[axis]) / (E[axis] - S[axis]) if E[axis] != S[axis] else 0
                        out.append((lerp(S[0], E[0], t), lerp(S[1], E[1], t)))
                    out.append(E)
                elif sin_:
                    t = (val - S[axis]) / (E[axis] - S[axis]) if E[axis] != S[axis] else 0
                    out.append((lerp(S[0], E[0], t), lerp(S[1], E[1], t)))
                S = E
            pts2d = out
        if len(pts2d) < 3: return None
        return pts2d, depth

# ---------------- coletor de desenho (painter) ----------------
class Canvas:
    def __init__(self, cam):
        self.cam = cam
        self.items = []  # (depth, seq, kind, payload)
        self.seq = 0
    def _add(self, depth, kind, payload):
        self.items.append((depth, self.seq, kind, payload)); self.seq += 1
    def poly(self, pts3d, color, normal=None):
        r = self.cam.proj_poly(pts3d)
        if r is None: return
        pts2d, depth = r
        # cull fora da tela (bbox grossa)
        xs = [p[0] for p in pts2d]; ys = [p[1] for p in pts2d]
        m = 80
        if max(xs) < -m or min(xs) > self.cam.W+m or max(ys) < -m or min(ys) > self.cam.H+m: return
        col = shade(color, normal, depth) if normal else color
        self._add(depth, "poly", (pts2d, col))
    def poly_raw(self, pts3d, color): self.poly(pts3d, color, None)
    def line3d(self, a, b, r_m, color):
        ca, cb = self.cam.to_cam(a), self.cam.to_cam(b)
        if ca[2] < 0.25 and cb[2] < 0.25: return
        if ca[2] < 0.25 or cb[2] < 0.25:
            t = (0.25 - ca[2]) / (cb[2] - ca[2]) if cb[2] != ca[2] else 0
            if ca[2] < 0.25: ca = (lerp(ca[0], cb[0], t), lerp(ca[1], cb[1], t), 0.25)
            else: cb = (lerp(cb[0], ca[0], t), lerp(cb[1], ca[1], t), 0.25)
        W, H, f = self.cam.W, self.cam.H, self.cam.focal
        pa = (W/2 + ca[0]*f/ca[2], H/2 - ca[1]*f/ca[2])
        pb = (W/2 + cb[0]*f/cb[2], H/2 - cb[1]*f/cb[2])
        r_px = max(0.7, r_m * f / max(0.3, (ca[2]+cb[2])/2))
        depth = (ca[2]+cb[2])/2
        self._add(depth, "seg", (pa, pb, r_px, color))
    def capsule(self, a, b, r_m, color):
        self.line3d(a, b, r_m, color)
        for p in (a, b):
            pr = self.cam.project(p)
            if pr is None: continue
            r_px = max(0.8, r_m * self.cam.focal / pr[2])
            self._add(pr[2], "disc", (pr[0], pr[1], r_px, color))
    def disc(self, center, r_m, color, ax1, ax2):
        """Disco 3D: centro + dois eixos unitários (para elipse projetada)."""
        pc = self.cam.project(center)
        if pc is None or pc[2] < 1.3: return
        a1p = vadd(center, vmul(ax1, r_m)); a2p = vadd(center, vmul(ax2, r_m))
        if self.cam.to_cam(a1p)[2] < 1.4 or self.cam.to_cam(a2p)[2] < 1.4: return  # eixo perto demais: elipse explode
        p1 = self.cam.project(a1p); p2 = self.cam.project(a2p)
        if p1 is None or p2 is None: return
        e1 = (p1[0]-pc[0], p1[1]-pc[1]); e2 = (p2[0]-pc[0], p2[1]-pc[1])
        cap = 1.7 * max(self.cam.W, self.cam.H)
        if abs(e1[0]) > cap or abs(e1[1]) > cap or abs(e2[0]) > cap or abs(e2[1]) > cap: return
        pts = []
        for i in range(14):
            th = 2*math.pi*i/14
            pts.append((pc[0] + e1[0]*math.cos(th) + e2[0]*math.sin(th),
                        pc[1] + e1[1]*math.cos(th) + e2[1]*math.sin(th)))
        self._add(pc[2], "poly", (pts, color))
    def circle_billboard(self, center, r_m, color):
        pc = self.cam.project(center)
        if pc is None or pc[2] < 1.6: return
        r_px = max(0.8, r_m * self.cam.focal / pc[2])
        self._add(pc[2], "disc", (pc[0], pc[1], r_px, color))
    def ellipse_ground(self, center, rx_m, rz_m, color):
        self.disc(center, 1.0, color, (rx_m, 0, 0), (0, 0, rz_m))
    def text_quad(self, corners, text, fg, bg, font_px=64, pad=10, bold=True):
        """corners 3D: TL,TR,BR,BL. Desenha texto rotacionado/escalado no quad."""
        pr = [self.cam.project(c) for c in corners]
        if any(p is None or p[2] < 1.2 for p in pr): return
        (x0, y0, _), (x1, y1, _) = pr[0], pr[1]
        width = math.hypot(x1-x0, y1-y0)
        if width < 6 or width > 2.2 * self.cam.W: return
        depth = sum(p[2] for p in pr) / 4
        cx = sum(p[0] for p in pr) / 4; cy = sum(p[1] for p in pr) / 4
        angle = math.degrees(math.atan2(y1-y0, x1-x0))
        # altura do quad em px (borda esquerda)
        hgt = math.hypot(pr[3][0]-x0, pr[3][1]-y0)
        img = make_text_img(text, fg, bg, font_px, pad, bold)
        scale = width / img.width
        nh = max(2, int(img.height * scale))
        if nh > max(4, hgt * 1.6):  # evita estourar a altura do quad
            scale = (hgt * 0.92) / img.height
            img2 = img.resize((max(2, int(img.width*scale)), max(2, int(img.height*scale))), Image.LANCZOS)
        else:
            img2 = img.resize((max(2, int(width)), nh), Image.LANCZOS)
        rot = img2.rotate(-angle, expand=True, resample=Image.BICUBIC)
        self._add(depth, "paste", (rot, cx - rot.width/2, cy - rot.height/2))
    def render(self, base_img):
        dr = ImageDraw.Draw(base_img)
        for depth, seq, kind, payload in sorted(self.items, key=lambda it: (-it[0], it[1])):
            if kind == "poly":
                pts, col = payload
                dr.polygon(pts, fill=col)
            elif kind == "disc":
                x, y, r, col = payload
                dr.ellipse([x-r, y-r, x+r, y+r], fill=col)
            elif kind == "seg":
                pa, pb, r_px, col = payload
                wdt = max(1, int(round(2*r_px)))
                dr.line([pa, pb], fill=col, width=wdt)
                for (x, y) in (pa, pb):
                    dr.ellipse([x-r_px, y-r_px, x+r_px, y+r_px], fill=col)
            elif kind == "paste":
                img, x, y = payload
                if x < -img.width or y < -img.height or x > base_img.width + img.width or y > base_img.height + img.height:
                    continue
                if base_img.mode == "RGBA":
                    # recorta se sair da borda (alpha_composite não aceita negativo)
                    x0 = max(0, int(x)); y0 = max(0, int(y))
                    x1 = min(base_img.width, int(x) + img.width); y1 = min(base_img.height, int(y) + img.height)
                    if x1 <= x0 or y1 <= y0: continue
                    sub = img.crop((x0-int(x), y0-int(y), x1-int(x), y1-int(y)))
                    base_img.alpha_composite(sub, (x0, y0))
                else:
                    base_img.paste(img, (int(x), int(y)), img)
        return base_img

_text_cache = {}
def make_text_img(text, fg, bg, font_px, pad, bold=True):
    key = (text, fg, bg, font_px, pad)
    if key in _text_cache: return _text_cache[key]
    font = ImageFont.truetype(FONT_BOLD if bold else FONT_BOLD, font_px)
    tmp = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2]-bbox[0], bbox[3]-bbox[1]
    img = Image.new("RGBA", (tw + pad*2, th + pad*2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if bg is not None:
        d.rounded_rectangle([0, 0, img.width-1, img.height-1], radius=min(10, pad+4), fill=bg + (255,))
    d.text((pad-bbox[0], pad-bbox[1]), text, font=font, fill=fg + (255,))
    _text_cache[key] = img
    return img

# ---------------- céu / sol / vinheta ----------------
_sky_cache = {}
def sky_image(W, H):
    key = (W, H)
    if key in _sky_cache: return _sky_cache[key].copy()
    ys = np.linspace(0, 1, H)[:, None]
    stops = [(0.0, (46, 58, 95)), (0.38, (112, 78, 110)), (0.62, (205, 108, 88)), (0.82, (247, 168, 102)), (1.0, (255, 201, 138))]
    img = np.zeros((H, W, 3), dtype=np.float32)
    for i in range(len(stops)-1):
        y0, c0 = stops[i]; y1, c1 = stops[i+1]
        m = (ys[:, 0] >= y0) & (ys[:, 0] <= y1)
        t = ((ys[m, 0] - y0) / max(1e-6, y1-y0))[:, None]          # (n,1)
        rows = np.array(c0, dtype=np.float32)*(1-t) + np.array(c1, dtype=np.float32)*t  # (n,3)
        img[m] = rows[:, None, :]
    # nuvens horizontais suaves (faixas senoidais escuras perto do horizonte)
    yy, xx = np.mgrid[0:H, 0:W]
    band = np.exp(-((yy/H - 0.66)**2) / 0.004) * (0.5 + 0.5*np.sin(xx*0.004 + yy*0.02))
    img *= (1 - 0.22*band[:, :, None])
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    _sky_cache[key] = out
    return out.copy()

_sun_sprite = None
def sun_sprite():
    global _sun_sprite
    if _sun_sprite is not None: return _sun_sprite
    S = 256
    yy, xx = np.mgrid[0:S, 0:S]
    r = np.sqrt((xx-S/2)**2 + (yy-S/2)**2) / (S/2)
    a = np.clip(1 - r, 0, 1) ** 2.2
    img = np.zeros((S, S, 4), dtype=np.uint8)
    img[:, :, 0] = 255; img[:, :, 1] = 214; img[:, :, 2] = 150
    img[:, :, 3] = (a * 235).astype(np.uint8)
    _sun_sprite = Image.fromarray(img, "RGBA")
    return _sun_sprite

_vig_cache = {}
def vignette(W, H):
    key = (W, H)
    if key in _vig_cache: return _vig_cache[key]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xx - W/2) / (W/2); dy = (yy - H/2) / (H/2)
    d2 = dx*dx + dy*dy
    f = 1 - 0.34 * np.clip(d2 - 0.35, 0, None) ** 1.3
    _vig_cache[key] = f.astype(np.float32)
    return _vig_cache[key]

# ---------------- utilidades de cena ----------------
def box(cv, cx, cy, cz, sx, sy, sz, color, rotz=0.0, rotx=0.0):
    """Caixa centrada (cx,cy,cz) tamanhos (sx,sy,sz); rotações Z (tumble) e X opcionais."""
    hx, hy, hz = sx/2, sy/2, sz/2
    corners = []
    for dx in (-hx, hx):
        for dy in (-hy, hy):
            for dz in (-hz, hz):
                v = (dx, dy, dz)
                if rotz: v = rot_axis(v, (0, 0, 1), rotz)
                if rotx: v = rot_axis(v, (1, 0, 0), rotx)
                corners.append(vadd((cx, cy, cz), v))
    # índice: 0:(-,-,-) 1:(-,-,+) 2:(-,+,-) 3:(-,+,+) 4:(+,-,-) 5:(+,-,+) 6:(+,+,-) 7:(+,+,+)
    faces = [
        ([corners[2], corners[6], corners[7], corners[3]], (-1, 0, 0)),  # -x (frente p/ rua)
        ([corners[0], corners[1], corners[5], corners[4]], (1, 0, 0)),
        ([corners[4], corners[5], corners[7], corners[6]], (0, 1, 0)),   # topo
        ([corners[0], corners[2], corners[3], corners[1]], (0, -1, 0)),
        ([corners[0], corners[4], corners[6], corners[2]], (0, 0, -1)),
        ([corners[1], corners[3], corners[7], corners[5]], (0, 0, 1)),
    ]
    for pts, n in faces:
        if rotz: n = rot_axis(n, (0, 0, 1), rotz)
        if rotx: n = rot_axis(n, (1, 0, 0), rotx)
        cv.poly(pts, color, n)

def catenary(a, b, sag, n=10):
    pts = []
    for i in range(n+1):
        t = i/n
        p = vmix(a, b, t)
        pts.append((p[0], p[1] - sag * 4 * t * (1-t), p[2]))
    return pts

def draw_tube(cv, pts, r, color):
    for i in range(len(pts)-1):
        cv.line3d(pts[i], pts[i+1], r, color)

# ---------------- cenário paulistano ----------------
FACADE_X = 4.5
rng_world = np.random.default_rng(7)
# unidades de AC decorativas na fachada (padrão fixo)
DECOR_AC = set()
for f in range(1, 12):
    for b in range(20):
        if rng_world.random() < 0.16:
            DECOR_AC.add((f, b))

def build_city(cv, t, cam, opts):
    W, H = cam.W, cam.H
    # ---- calçada de pedra portuguesa (tiles P&B) ----
    x0, x1 = -2.6, FACADE_X
    z_far, z_near = -46, 16
    cv.poly_raw([(x0, -0.015, z_far), (x1, -0.015, z_far), (x1, -0.015, z_near), (x0, -0.015, z_near)], (104, 100, 94))
    tile = 0.5
    iz0, iz1 = int(z_far/tile), int(z_near/tile)
    ix0, ix1 = int(x0/tile), int(x1/tile)
    for iz in range(iz0, iz1):
        for ix in range(ix0, ix1):
            cx = (ix+0.5)*tile; cz = (iz+0.5)*tile
            # cull rápido por projeção do centro
            pr = cam.project((cx, 0, cz))
            if pr is None or pr[2] > 48 or pr[0] < -60 or pr[0] > W+60 or pr[1] < -60 or pr[1] > H+60:
                continue
            wave = (math.sin(cz*0.55) > 0)
            dark = ((ix + iz) % 2 == 0) if not wave else ((ix + iz//2) % 2 == 0)
            base = (52, 52, 58) if dark else (196, 192, 182)
            if (ix*7+iz*13) % 11 == 0: base = tuple(int(c*0.86) for c in base)
            m = 0.02
            cv.poly_raw([(cx-tile/2+m, 0, cz-tile/2+m), (cx+tile/2-m, 0, cz-tile/2+m),
                         (cx+tile/2-m, 0, cz+tile/2-m), (cx-tile/2+m, 0, cz+tile/2-m)],
                        shade(base, (0, 1, 0), pr[2]))
    # faixa tátil / meio-fio
    cv.poly([(-2.85, 0.02, z_far), (-2.6, 0.02, z_far), (-2.6, 0.02, z_near), (-2.85, 0.02, z_near)], (150, 148, 140), (0, 0, 1))
    cv.poly([(-2.6, 0.02, z_far), (-2.6, 0.14, z_far), (-2.6, 0.14, z_near), (-2.6, 0.02, z_near)], (168, 164, 152), (-1, 0, 0))
    # ---- asfalto + faixa de ônibus ----
    cv.poly_raw([(-10.5, -0.02, z_far), (-2.85, -0.02, z_far), (-2.85, -0.02, z_near), (-10.5, -0.02, z_near)], (58, 58, 64))
    cv.poly_raw([(-10.5, -0.01, z_far), (-10.2, -0.01, z_far), (-10.2, -0.01, z_near), (-10.5, -0.01, z_near)], (90, 90, 96))
    for zz in range(-44, 16, 6):
        cv.poly_raw([(-6.15, 0.0, zz), (-5.95, 0.0, zz), (-5.95, 0.0, zz+2.4), (-6.15, 0.0, zz+2.4)], (232, 228, 210))
    cv.poly_raw([(-2.95, 0.0, z_far), (-2.88, 0.0, z_far), (-2.88, 0.0, z_near), (-2.95, 0.0, z_near)], (240, 200, 60))
    # ---- prédio principal (fachada bege manchada) ----
    FH = 36.0
    cv.poly([(FACADE_X, 0, -38), (FACADE_X, 0, 9), (FACADE_X, FH, 9), (FACADE_X, FH, -38)], (199, 178, 143), (-1, 0, 0))
    cv.poly([(FACADE_X, FH, -38), (FACADE_X, FH, 9), (FACADE_X+7.5, FH, 9), (FACADE_X+7.5, FH, -38)], (170, 152, 120), (0, 1, 0))
    cv.poly([(FACADE_X, 0, 9), (FACADE_X, FH, 9), (FACADE_X+7.5, FH, 9), (FACADE_X+7.5, 0, 9)], (178, 158, 124), (0, 0, 1))
    # faixa do topo / platibanda
    cv.poly([(FACADE_X-0.06, FH-1.1, -38), (FACADE_X-0.06, FH-1.1, 9), (FACADE_X-0.06, FH, 9), (FACADE_X-0.06, FH, -38)], (150, 132, 104), (-1, 0, 0))
    # janelas + escorrido de sujeira + varandas + ACs decorativos
    for f in range(12):
        y_base = f*3.0 + 0.85
        for b in range(20):
            zc = -36.2 + b*2.2
            pr = cam.project((FACADE_X, y_base+0.85, zc))
            if pr is None or pr[2] > 55 or pr[0] < -90 or pr[0] > W+90 or pr[1] < -90 or pr[1] > H+90: continue
            lit = ((f*31 + b*17) % 7 == 0)
            glass = (255, 196, 110) if lit else (44, 62, 78)
            x = FACADE_X - 0.04
            cv.poly_raw([(x, y_base, zc-0.72), (x, y_base, zc+0.72), (x, y_base+1.7, zc+0.72), (x, y_base+1.7, zc-0.72)], glass)
            cv.poly_raw([(x-0.01, y_base+1.62, zc-0.78), (x-0.01, y_base+1.62, zc+0.78), (x-0.01, y_base+1.78, zc+0.78), (x-0.01, y_base+1.78, zc-0.78)], (120, 116, 108))
            cv.poly_raw([(x-0.01, y_base-0.1, zc-0.78), (x-0.01, y_base-0.1, zc+0.78), (x-0.01, y_base+0.08, zc+0.78), (x-0.01, y_base+0.08, zc-0.78)], (120, 116, 108))
            # escorrido de sujeira
            cv.poly_raw([(x+0.02, y_base-1.25, zc-0.5), (x+0.02, y_base-1.25, zc+0.5), (x+0.02, y_base-0.05, zc+0.62), (x+0.02, y_base-0.05, zc-0.62)], (168, 150, 120))
            if (f, b) in DECOR_AC:
                ux = FACADE_X - 0.18
                box(cv, ux, y_base+0.55, zc+0.95, 0.34, 0.55, 0.7, (196, 198, 200))
                cv.poly_raw([(ux-0.18, y_base+0.32, zc+0.66), (ux-0.18, y_base+0.32, zc+1.24), (ux-0.18, y_base+0.78, zc+1.24), (ux-0.18, y_base+0.78, zc+0.66)], (105, 108, 112))
            if f in (2, 5, 8) and b % 3 == 1 and not (f == 8 and 14 <= b <= 17):
                # varanda: laje + gradil
                cv.poly([(FACADE_X-0.95, y_base-0.06, zc-1.0), (FACADE_X, y_base-0.06, zc-1.0), (FACADE_X, y_base-0.06, zc+1.0), (FACADE_X-0.95, y_base-0.06, zc+1.0)], (176, 174, 168), (0, 1, 0))
                cv.poly_raw([(FACADE_X-0.95, y_base-0.06, zc-1.0), (FACADE_X-0.95, y_base-0.06, zc+1.0), (FACADE_X-0.95, y_base+0.85, zc+1.0), (FACADE_X-0.95, y_base+0.85, zc-1.0)], (120, 124, 128))
    # térreo comercial (vitrines)
    for b in range(0, 20, 2):
        zc = -36.2 + b*2.2
        pr = cam.project((FACADE_X, 1.4, zc))
        if pr is None or pr[2] > 50 or pr[0] < -120 or pr[0] > W+120 or pr[1] < -60 or pr[1] > H+60: continue
        cv.poly_raw([(FACADE_X-0.05, 0.25, zc-0.95), (FACADE_X-0.05, 0.25, zc+0.95), (FACADE_X-0.05, 2.45, zc+0.95), (FACADE_X-0.05, 2.45, zc-0.95)], (66, 92, 104))
    # ---- prédios do outro lado + fundo (silhuetas) ----
    cv.poly([(-13.5, 0, -40), (-13.5, 0, 10), (-13.5, 15, 10), (-13.5, 15, -40)], (128, 132, 150), (1, 0, 0))
    for f in range(5):
        for b in range(12):
            zc = -37 + b*3.8
            pr = cam.project((-13.4, 1.5+f*2.8, zc))
            if pr is None or pr[2] > 55 or pr[0] < -60 or pr[0] > W+60 or pr[1] < -60 or pr[1] > H+60: continue
            lit = ((f*13+b*7) % 5 == 0)
            cv.poly_raw([(-13.42, 1.5+f*2.8, zc-0.8), (-13.42, 1.5+f*2.8, zc+0.8), (-13.42, 3.0+f*2.8, zc+0.8), (-13.42, 3.0+f*2.8, zc-0.8)], (255, 198, 112) if lit else (58, 70, 88))
    cv.poly([(-14, 0, -44), (13, 0, -44), (13, 19, -44), (-14, 19, -44)], (96, 84, 96), (0, 0, 1))
    for f in range(6):
        for b in range(14):
            xc = -12.5 + b*1.9
            pr = cam.project((xc, 1.6+f*2.9, -43.9))
            if pr is None or pr[2] > 70 or pr[0] < -60 or pr[0] > W+60 or pr[1] < -60 or pr[1] > H+60: continue
            lit = ((f*7+b*11) % 4 == 0)
            cv.poly_raw([(xc-0.65, 1.6+f*2.9, -43.9), (xc+0.65, 1.6+f*2.9, -43.9), (xc+0.65, 3.0+f*2.9, -43.9), (xc-0.65, 3.0+f*2.9, -43.9)], (255, 200, 120) if lit else (66, 74, 92))
    # ---- postes, fiação, semáforo, árvores ----
    for pz in (-24, -14, -4, 6):
        top = (-3.05, 5.6, pz)
        cv.capsule((-3.05, 0, pz), top, 0.055, (52, 56, 60))
        cv.capsule(top, (-4.15, 5.75, pz), 0.045, (52, 56, 60))
        cv.circle_billboard((-4.3, 5.62, pz), 0.13, (255, 222, 150))
    for pz, sag in ((-8, 0.8), (-18, 0.9)):
        draw_tube(cv, catenary((-3.05, 5.5, pz), (-13.4, 7.5, pz+1.5), sag), 0.016, (28, 26, 28))
        draw_tube(cv, catenary((-3.05, 5.3, pz), (FACADE_X-0.1, 8.5, pz-2), sag*0.8), 0.016, (28, 26, 28))
    draw_tube(cv, catenary((-3.05, 5.6, -24), (-3.05, 5.6, 6), 0.7), 0.018, (30, 28, 30))
    # semáforo
    cv.capsule((-2.85, 0, -15.5), (-2.85, 4.6, -15.5), 0.05, (44, 46, 50))
    cv.capsule((-2.85, 4.6, -15.5), (-4.3, 4.7, -15.5), 0.04, (44, 46, 50))
    box(cv, -4.35, 4.25, -15.5, 0.32, 0.95, 0.3, (30, 30, 32))
    for i, c in enumerate(((232, 60, 48), (255, 196, 64), (64, 210, 96))):
        cv.circle_billboard((-4.52, 4.55-i*0.3, -15.5), 0.085, c if i == 2 else tuple(int(v*0.35) for v in c))
    # árvores de calçada
    for (tx, tz, s) in ((0.1, -13, 1.0), (-0.4, -21, 1.15), (0.6, 7.5, 0.95), (-0.2, -32, 1.05)):
        cv.capsule((tx, 0, tz), (tx, 2.4*s, tz), 0.09*s, (96, 74, 54))
        for (ox, oy, oz, r) in ((0, 3.1, 0, 1.15), (0.7, 2.7, 0.3, 0.8), (-0.7, 2.8, -0.2, 0.85), (0.1, 3.8, -0.3, 0.75)):
            cv.circle_billboard((tx+ox*s, oy*s, tz+oz*s), r*s, (74, 104, 58))
    # placa de rua
    cv.capsule((-2.7, 0, -9.5), (-2.7, 3.3, -9.5), 0.035, (70, 72, 76))
    cv.text_quad([(-3.55, 3.15, -9.5), (-1.85, 3.15, -9.5), (-1.85, 3.62, -9.5), (-3.55, 3.62, -9.5)],
                 "Av. Paulista", (20, 80, 52), (245, 245, 240), font_px=52, pad=12)
    # adesivos de andar (8º, 9º, 10º) ao lado da baia do balancim
    for fl in (8, 9, 10):
        y = (fl-1)*3.0 + 1.55
        cv.text_quad([(FACADE_X-0.07, y-0.34, -1.15), (FACADE_X-0.07, y-0.34, -0.35), (FACADE_X-0.07, y+0.34, -0.35), (FACADE_X-0.07, y+0.34, -1.15)],
                     f"{fl}º", (30, 30, 34), (245, 240, 225), font_px=64, pad=8)

def build_bus(cv, cz):
    """Ônibus verde 675A PAULISTA na faixa (x≈-5.8), sentido +z."""
    x = -5.3; L, Wd, Ht = 11.0, 2.55, 3.0
    box(cv, x, 0.55+Ht/2, cz, Wd, Ht, L, (34, 140, 72))
    # faixa de janelas
    cv.poly_raw([(x-Wd/2-0.02, 1.85, cz-L/2+0.4), (x-Wd/2-0.02, 1.85, cz+L/2-0.4), (x-Wd/2-0.02, 2.65, cz+L/2-0.4), (x-Wd/2-0.02, 2.65, cz-L/2+0.4)], (70, 120, 128))
    cv.poly_raw([(x+Wd/2+0.02, 1.85, cz-L/2+0.4), (x+Wd/2+0.02, 1.85, cz+L/2-0.4), (x+Wd/2+0.02, 2.65, cz+L/2-0.4), (x+Wd/2+0.02, 2.65, cz-L/2+0.4)], (70, 120, 128))
    # letreiro frontal (destino)
    fz = cz + L/2 + 0.03
    cv.text_quad([(x-1.0, 2.72, fz), (x+1.0, 2.72, fz), (x+1.0, 3.12, fz), (x-1.0, 3.12, fz)],
                 "675A  PAULISTA", (255, 214, 74), (18, 18, 20), font_px=56, pad=10)
    # lateral: número da linha
    cv.text_quad([(x+Wd/2+0.04, 1.15, cz+2.2), (x+Wd/2+0.04, 1.15, cz-1.2), (x+Wd/2+0.04, 1.62, cz-1.2), (x+Wd/2+0.04, 1.62, cz+2.2)],
                 "675A PAULISTA", (255, 255, 255), None, font_px=60, pad=6)
    # rodas + faróis
    for wz in (cz+L/2-1.6, cz-L/2+1.6):
        cv.disc((x-Wd/2-0.06, 0.5, wz), 0.5, (26, 26, 30), (0, 0, 1), (0, 1, 0))
        cv.disc((x+Wd/2+0.06, 0.5, wz), 0.5, (26, 26, 30), (0, 0, 1), (0, 1, 0))
        cv.disc((x-Wd/2-0.08, 0.5, wz), 0.2, (150, 152, 156), (0, 0, 1), (0, 1, 0))
    cv.circle_billboard((x-0.85, 1.05, fz+0.05), 0.14, (255, 240, 190))
    cv.circle_billboard((x+0.85, 1.05, fz+0.05), 0.14, (255, 240, 190))
    cv.ellipse_ground((x, 0.03, cz), Wd*0.72, L*0.42, (38, 40, 48))

def build_banca(cv):
    """Banca de revistas na calçada (x≈3.7,z≈2.5), frente p/ rua (-x)."""
    x, z = 3.7, 2.5
    box(cv, x, 1.05, z, 1.1, 2.1, 2.6, (176, 92, 52))
    # toldo listrado inclinado
    for i in range(6):
        za = z - 1.3 + i*0.44
        col = (214, 64, 52) if i % 2 == 0 else (240, 236, 224)
        cv.poly([(x-1.55, 2.18, za), (x-1.55, 2.18, za+0.43), (x-0.45, 2.52, za+0.43), (x-0.45, 2.52, za)], col, (-0.4, 1, 0))
    # letreiro
    cv.text_quad([(x-0.57, 1.86, z-1.05), (x-0.57, 1.86, z+1.05), (x-0.57, 2.14, z+1.05), (x-0.57, 2.14, z-1.05)],
                 "BANCA", (255, 255, 255), (120, 28, 120), font_px=72, pad=10)
    # revistas coloridas no expositor
    cols = [(232, 84, 60), (248, 196, 60), (64, 150, 220), (90, 200, 120), (240, 130, 180), (250, 240, 220)]
    for i in range(6):
        za = z - 1.05 + i*0.38
        cv.poly_raw([(x-0.58, 0.55, za), (x-0.62, 0.55, za+0.3), (x-0.62, 1.35, za+0.3), (x-0.58, 1.35, za)], cols[i])
    cv.ellipse_ground((x, 0.03, z), 0.95, 1.6, (70, 68, 66))

# ---------------- unidade de ar-condicionado (herói) ----------------
def build_ac_unit(cv, c, rotz=0.0, rotx=0.0, cable_pts=None, sc=1.0):
    """Unidade externa: caixa branca, grade, ventoinha, rótulo 35 kg, tubos."""
    box(cv, c[0], c[1], c[2], 0.30*sc, 0.62*sc, 0.88*sc, (218, 220, 222), rotz, rotx)
    # frente (-x): grade vertical + ventoinha + rótulo
    def loc(dx, dy, dz):
        v = (dx*sc, dy*sc, dz*sc)
        if rotz: v = rot_axis(v, (0, 0, 1), rotz)
        if rotx: v = rot_axis(v, (1, 0, 0), rotx)
        return vadd(c, v)
    for i in range(6):
        dz = -0.36 + i*0.145
        cv.line3d(loc(-0.16, -0.24, dz), loc(-0.16, 0.24, dz), 0.012, (120, 124, 128))
    cv.disc(loc(-0.17, 0.02, 0), 0.17*sc, (96, 100, 106), (0, 1, 0), (0, 0, 1))
    cv.disc(loc(-0.18, 0.02, 0), 0.07*sc, (150, 154, 158), (0, 1, 0), (0, 0, 1))
    # moldura frontal laranja (identidade visual da unidade-herói)
    for (dy0, dy1, dz0, dz1) in ((-0.31, -0.24, -0.44, 0.44), (0.24, 0.31, -0.44, 0.44), (-0.24, 0.24, -0.44, -0.37), (-0.24, 0.24, 0.37, 0.44)):
        cv.poly_raw([loc(-0.16, dy0, dz0), loc(-0.16, dy0, dz1), loc(-0.16, dy1, dz1), loc(-0.16, dy1, dz0)], (242, 116, 28))
    # faixa laranja no topo (destaque da unidade-herói)
    cv.poly_raw([loc(-0.16, 0.315, -0.44), loc(0.16, 0.315, -0.44), loc(0.16, 0.315, -0.27), loc(-0.16, 0.315, -0.27)], (242, 116, 28))
    cv.poly_raw([loc(-0.155, 0.315, -0.44), loc(-0.155, 0.315, 0.44), loc(-0.155, 0.20, 0.44), loc(-0.155, 0.20, -0.44)], (242, 116, 28))
    tl = loc(-0.17, -0.29, -0.43); tr = loc(-0.17, -0.29, 0.43); br = loc(-0.17, -0.12, 0.43); bl = loc(-0.17, -0.12, -0.43)
    cv.text_quad([tl, tr, br, bl], "35 kg", (20, 20, 22), (255, 205, 40), font_px=60, pad=8)
    # tubos de cobre + cabo pendurado
    p0 = loc(0.05, -0.32, 0.30)
    tube = [p0, loc(0.18, -0.55, 0.38), loc(0.30, -0.75, 0.30)]
    if cable_pts: tube = cable_pts
    draw_tube(cv, tube, 0.0135, (150, 94, 54))
    draw_tube(cv, [loc(-0.05, -0.32, -0.28), loc(0.05, -0.62, -0.34)], 0.02, (40, 40, 44))

def build_bracket(cv, tilt=0.0, crack=0.0, chunk_t=None):
    """Suporte em L na fachada (x=4.5, y≈28.4, z=-3) + rachaduras + fragmentos."""
    xw, yc, zc = FACADE_X, 28.35, -3.0
    # placa de parede
    cv.poly_raw([(xw-0.05, yc-0.45, zc-0.35), (xw-0.05, yc-0.45, zc+0.35), (xw-0.05, yc+0.45, zc+0.35), (xw-0.05, yc+0.45, zc-0.35)], (118, 122, 128))
    for (dy, dzc) in ((-0.32, -0.22), (-0.32, 0.22), (0.32, -0.22), (0.32, 0.22)):
        cv.circle_billboard((xw-0.07, yc+dy, zc+dzc), 0.045, (66, 68, 74))
    # braços horizontais + travessa diagonal (inclinam com tilt)
    def arm(dy, dzc):
        a = (xw-0.05, yc+dy, zc+dzc)
        b = (xw-0.62, yc+dy - tilt*0.5, zc+dzc)
        cv.capsule(a, b, 0.045, (140, 146, 154))
        return b
    b1 = arm(0.18, -0.26); b2 = arm(0.18, 0.26)
    cv.capsule((xw-0.05, yc-0.42, zc-0.26), (xw-0.58, yc+0.16-tilt*0.5, zc-0.26), 0.035, (120, 126, 134))
    cv.capsule((xw-0.05, yc-0.42, zc+0.26), (xw-0.58, yc+0.16-tilt*0.5, zc+0.26), 0.035, (120, 126, 134))
    cv.line3d(b1, b2, 0.03, (140, 146, 154))
    # mancha de destacamento ao redor da placa (cresce com o crack)
    if crack > 0:
        ms = 0.55 + 0.85*crack
        cv.poly_raw([(xw-0.045, yc-ms, zc-ms*0.8), (xw-0.045, yc-ms, zc+ms*0.8), (xw-0.045, yc+ms, zc+ms*0.8), (xw-0.045, yc+ms, zc-ms*0.8)], (172, 154, 122))
    # rachaduras progressivas (crack 0..1)
    if crack > 0:
        paths = [
            [(xw-0.06, yc+0.42, zc-0.2), (xw-0.06, yc+0.72, zc-0.34), (xw-0.06, yc+1.05, zc-0.3)],
            [(xw-0.06, yc+0.1, zc+0.3), (xw-0.06, yc-0.25, zc+0.55), (xw-0.06, yc-0.6, zc+0.5)],
            [(xw-0.06, yc-0.42, zc-0.1), (xw-0.06, yc-0.78, zc+0.05)],
        ]
        for pi, path in enumerate(paths):
            lim = crack * 1.6 - pi*0.25
            if lim <= 0: continue
            nseg = int(clamp(lim * (len(path)-1), 0, len(path)-1))
            pts = path[:nseg+1]
            if nseg < len(path)-1 and lim > 0:
                f = lim*(len(path)-1) - nseg
                pts = pts + [vmix(path[nseg], path[nseg+1], clamp(f, 0, 1))]
            draw_tube(cv, pts, 0.034, (52, 46, 38))
    # fragmentos de concreto caindo
    if chunk_t is not None:
        for i, (ox, oz, t0) in enumerate(((-0.2, -0.15, 13.9), (0.1, 0.2, 14.6), (-0.05, 0.05, 15.15))):
            dt = chunk_t
            if dt < 0: continue
            y = yc - 0.2 - 4.9*dt*dt
            if y < 0.5: continue
            box(cv, xw-0.25-ox*0.3, y, zc+oz, 0.16, 0.13, 0.15, (168, 154, 128), rotz=dt*3+i)
    return (xw-0.35, yc+0.18, zc)

def build_balancim(cv, recoil=0.0, tilt=0.0):
    """Balancim suspenso a ~29m. recoil: 0=perto da fachada, 1=afastado (cena 6)."""
    x = lerp(3.52, 2.62, recoil); y = 29.0 - 0.35*recoil; zc = -3.0
    # plataforma (grade) + guarda-corpos
    cv.poly([(x-0.42, y, zc-1.35), (x+0.42, y, zc-1.35), (x+0.42, y, zc+1.35), (x-0.42, y, zc+1.35)], (150, 152, 156), (0, 1, 0))
    for i in range(7):
        cv.line3d((x-0.4, y+0.02, zc-1.25+i*0.42), (x+0.4, y+0.02, zc-1.25+i*0.42), 0.015, (110, 112, 116))
    for sx in (-0.4, 0.4):
        cv.capsule((x+sx, y, zc-1.32), (x+sx, y+1.0, zc-1.32), 0.025, (170, 90, 40))
        cv.capsule((x+sx, y, zc+1.32), (x+sx, y+1.0, zc+1.32), 0.025, (170, 90, 40))
        cv.capsule((x+sx, y+1.0, zc-1.32), (x+sx, y+1.0, zc+1.32), 0.025, (170, 90, 40))
        cv.capsule((x+sx, y+0.55, zc-1.32), (x+sx, y+0.55, zc+1.32), 0.018, (170, 90, 40))
    # cabos de suspensão até o terraço
    for dzc in (-1.3, 1.3):
        draw_tube(cv, [(x, y+1.0, zc+dzc), (x+0.5, 33.5, zc+dzc), (FACADE_X-0.3, 36.2, zc+dzc)], 0.02, (60, 60, 64))
    # motores das pontas
    box(cv, x, y-0.22, zc-1.3, 0.26, 0.34, 0.26, (200, 120, 40))
    box(cv, x, y-0.22, zc+1.3, 0.26, 0.34, 0.26, (200, 120, 40))
    return (x, y, zc)

# ---------------- FÁBRICA DE STICKMAN 3D ----------------
def build_stickman3D(cv, cfg):
    """Stickman 3D hierárquico. cfg: pos, yaw, walk_phase(ou None), pose{}, colors{},
    accessories{}, expression, head_look(yaw,pitch), scale, lean."""
    pos = cfg["pos"]; yaw = cfg.get("yaw", 0.0); sc = cfg.get("scale", 1.0)
    F = (math.sin(yaw), 0, math.cos(yaw)); R = (math.cos(yaw), 0, -math.sin(yaw)); U = (0, 1, 0)
    def P(x, y, z):  # local (direita, cima, frente) -> mundo
        return vadd(pos, vadd(vadd(vmul(R, x*sc), vmul(U, y*sc)), vmul(F, z*sc)))
    col = cfg["colors"]; skin = col.get("skin", (242, 201, 160))
    shirt = col.get("shirt", (255, 210, 63)); pants = col.get("pants", (34, 85, 170))
    shoes = col.get("shoes", (40, 40, 46)); hair = col.get("hair", (52, 40, 30))
    pose = cfg.get("pose", {})
    phase = cfg.get("walk_phase")
    walking = phase is not None
    s = math.sin(phase) if walking else 0.0
    bob = (0.035*abs(math.sin(phase))) if walking else 0.0
    sway = bob
    lean = pose.get("lean", 0.10 if walking else 0.02)

    def leg(side, ph):
        hip = P(side*0.11, 0.97, 0)
        swing = math.sin(ph)*0.52 if walking else 0.0
        bend = 0.6*max(0.0, math.sin(ph+2.1)) if walking else 0.0
        knee = P(side*0.11, 0.97-math.cos(swing)*0.46, math.sin(swing)*0.46)
        shin = swing - bend*0.8
        ankle = P(side*0.11, knee[1] and (0.97-math.cos(swing)*0.46-math.cos(shin)*0.44), math.sin(swing)*0.46+math.sin(shin)*0.44)
        # corrige ankle.y via P local: recalcula em (x,y,z) locais
        ankle = P(side*0.11, 0.97-math.cos(swing)*0.46-math.cos(shin)*0.44, math.sin(swing)*0.46+math.sin(shin)*0.44)
        toe = P(side*0.11, max(0.045, ankle_y(cfg, side, ph, walking)), 0)
        toe = vadd(ankle, vmul(F, 0.17*sc)); toe = (toe[0], max(0.05, toe[1]-0.02), toe[2])
        lip = pose.get("legL" if side < 0 else "legR")
        if lip:  # pose estática (flex, joelho) — técnicos em pé
            pass
        return hip, knee, ankle, toe

    def ankle_y(cfg, side, ph, walking):
        if not walking: return 0.07
        swing = math.sin(ph)*0.52
        bend = 0.6*max(0.0, math.sin(ph+2.1))
        shin = swing - bend*0.8
        return 0.97-math.cos(swing)*0.46-math.cos(shin)*0.44

    def arm(side, ph, pose_key):
        sh = P(side*0.215, 1.46, 0)
        flex, abd, elb = pose.get(pose_key, (None, None, None))
        if flex is None:
            flex = (math.sin(ph+math.pi)*0.42 if walking else 0.05)
            abd = 0.12; elb = 0.25 if walking else 0.15
        # direção do braço (espaço local): para baixo, flexão p/ frente + abdução p/ fora
        def adir(fl, ab):
            return vnorm((side*math.sin(ab)*math.cos(fl), -math.cos(ab)*math.cos(fl), math.sin(fl)*math.cos(ab)))
        d = adir(flex, abd)
        el = vadd(sh, vadd(vadd(vmul(R, d[0]*0.30*sc), vmul(U, d[1]*0.30*sc)), vmul(F, d[2]*0.30*sc)))
        # antebraço: soma a flexão do cotovelo à flexão do ombro (plano sagital local)
        d2 = adir(flex + elb*0.92, abd*0.55)
        hand = vadd(el, vadd(vadd(vmul(R, d2[0]*0.27*sc), vmul(U, d2[1]*0.27*sc)), vmul(F, d2[2]*0.27*sc)))
        return sh, el, hand

    phL = phase if walking else 0.0
    phR = (phase+math.pi) if walking else 0.0
    # remove balanço dos braços quando pose fixa
    hipL, kneeL, ankL, toeL = leg(-1, phL)
    hipR, kneeR, ankR, toeR = leg(1, phR)
    shL, elL, handL = arm(-1, phL, "armL")
    shR, elR, handR = arm(1, phR, "armR")

    # tronco (quadril -> ombros) com inclinação
    hipC = P(0, 0.99+bob, -0.01)
    shC = P(0, 1.48+bob, math.sin(lean)*0.17)
    neck = P(0, 1.56+bob, math.sin(lean)*0.19)
    # sombra no chão é desenhada pelo chamador
    # pernas
    for (hip, knee, ank, toe) in ((hipL, kneeL, ankL, toeL), (hipR, kneeR, ankR, toeR)):
        cv.capsule(hip, knee, 0.068, pants)
        cv.capsule(knee, ank, 0.055, pants)
        cv.capsule(ank, toe, 0.05, shoes)
    # pélvis
    cv.capsule((hipC[0]-R[0]*0.10*sc, hipC[1], hipC[2]-R[2]*0.10*sc), (hipC[0]+R[0]*0.10*sc, hipC[1], hipC[2]+R[2]*0.10*sc), 0.115, pants)
    # tronco
    acc = cfg.get("accessories", {})
    cv.capsule(hipC, shC, 0.125, shirt)
    if acc.get("harness"):
        cv.line3d(vadd(hipC, vmul(F, 0.115*sc)), vadd(shC, vmul(F, 0.12*sc)), 0.028, (40, 40, 44))
        cv.line3d(vadd(vadd(hipC, vmul(F, 0.115*sc)), vmul(R, -0.12*sc)), vadd(vadd(shC, vmul(F, 0.12*sc)), vmul(R, 0.05*sc)), 0.022, (40, 40, 44))
    # braços: manga (shirt) até 55% do braço, resto pele/overalls
    sleeve_col = col.get("sleeve", shirt)
    for (sh, el, hand) in ((shL, elL, handL), (shR, elR, handR)):
        mid = vmix(sh, el, 0.55)
        cv.capsule(sh, mid, 0.058, sleeve_col)
        cv.capsule(mid, el, 0.045, sleeve_col if pose.get("long_sleeve") else skin)
        cv.capsule(el, hand, 0.042, skin if not pose.get("long_sleeve") else sleeve_col)
        cv.circle_billboard(hand, 0.052, col.get("glove", skin))
    # cabeça + acessórios
    look_yaw, look_pitch = pose.get("head", cfg.get("head_look", (0.0, 0.0)))
    face_dir = vnorm(vadd(vmul(F, math.cos(look_pitch)), vmul(U, math.sin(look_pitch))))
    if abs(look_yaw) > 0.001:
        face_dir = rot_axis(face_dir, U, look_yaw)
    headC = vadd(neck, vmul(U, 0.17*sc))
    headC = vadd(headC, vmul(F, 0.02*sc))
    hr = 0.16*sc
    if acc.get("helmet"):
        cv.circle_billboard(headC, hr*1.06, acc["helmet"])
        cv.circle_billboard(vadd(vadd(headC, vmul(face_dir, hr*0.34)), vmul(U, -hr*0.22)), hr*0.92, skin)
        # aba do capacete
        brim = vadd(headC, vmul(face_dir, hr*1.18))
        cv.capsule(vadd(headC, vmul(face_dir, hr*0.55)), brim, 0.028*sc, acc["helmet"])
    elif acc.get("hair"):
        cv.circle_billboard(headC, hr*1.03, hair)
        cv.circle_billboard(vadd(vadd(headC, vmul(face_dir, hr*0.30)), vmul(U, -hr*0.14)), hr*0.94, skin)
    else:
        cv.circle_billboard(headC, hr, skin)
    expr = cfg.get("expression", "neutro")
    _draw_face(cv, headC, face_dir, U, R, hr, expr)
    if acc.get("headphones"):
        band_pts = []
        for i in range(9):
            th = math.pi*i/8
            p = vadd(headC, vadd(vmul(R, math.cos(th)*hr*1.08), vmul(U, math.sin(th)*hr*1.12)))
            band_pts.append(p)
        draw_tube(cv, band_pts, 0.03*sc, (32, 32, 38))
        for sgn in (-1, 1):
            ec = vadd(headC, vmul(R, sgn*hr*1.02))
            cv.circle_billboard(ec, hr*0.42, (36, 36, 44))
            cv.circle_billboard(ec, hr*0.22, (255, 170, 40))
    if acc.get("backpack"):
        bc = vadd(vadd(hipC, vmul(U, 0.28*sc)), vmul(F, -0.20*sc))
        # retângulo nas costas (plano R×U)
        bcol = acc["backpack"]
        c1 = vadd(vadd(bc, vmul(R, -0.17*sc)), vmul(U, 0.24*sc))
        c2 = vadd(vadd(bc, vmul(R, 0.17*sc)), vmul(U, 0.24*sc))
        c3 = vadd(vadd(bc, vmul(R, 0.17*sc)), vmul(U, -0.22*sc))
        c4 = vadd(vadd(bc, vmul(R, -0.17*sc)), vmul(U, -0.22*sc))
        n = vmul(F, -1)
        cv.poly([c1, c2, c3, c4], bcol, n)
        # bolso + aba superior
        pc_ = vmul(F, -0.045*sc)
        p1 = vadd(vadd(bc, vmul(R, -0.10*sc)), vadd(vmul(U, -0.20*sc), pc_))
        p2 = vadd(vadd(bc, vmul(R, 0.10*sc)), vadd(vmul(U, -0.20*sc), pc_))
        p3 = vadd(vadd(bc, vmul(R, 0.10*sc)), vadd(vmul(U, 0.02*sc), pc_))
        p4 = vadd(vadd(bc, vmul(R, -0.10*sc)), vadd(vmul(U, 0.02*sc), pc_))
        cv.poly([p1, p2, p3, p4], tuple(int(v*0.75) for v in bcol), n)
        cv.line3d(vadd(c1, vmul(F, -0.02*sc)), vadd(c2, vmul(F, -0.02*sc)), 0.028*sc, tuple(int(v*0.7) for v in bcol))
        # alças
        for sgn in (-1, 1):
            cv.line3d(vadd(vadd(shC, vmul(R, sgn*0.13*sc)), vmul(U, -0.02*sc)), vadd(vadd(hipC, vmul(R, sgn*0.15*sc)), vmul(U, 0.18*sc)), 0.026*sc, tuple(int(v*0.8) for v in bcol))
    if acc.get("phone"):
        hp = handR
        up2 = vnorm(vcross(R, F))
        ctop = vadd(hp, vadd(vmul(up2, 0.09*sc), vmul(F, 0.03*sc)))
        # celular: retângulo escuro com tela acesa voltado p/ rosto (aprox. plano R×up2)
        q = [vadd(vadd(hp, vmul(R, -0.04*sc)), vmul(up2, -0.05*sc)),
             vadd(vadd(hp, vmul(R, 0.04*sc)), vmul(up2, -0.05*sc)),
             vadd(vadd(hp, vmul(R, 0.04*sc)), vmul(up2, 0.10*sc)),
             vadd(vadd(hp, vmul(R, -0.04*sc)), vmul(up2, 0.10*sc))]
        scr = [vadd(p, vmul(F, -0.012*sc)) for p in q]
        cv.poly(q, (24, 24, 30), vmul(F, -1))
        cv.poly(scr, (150, 200, 235), vmul(F, -1))
    return {"head": headC, "handR": handR, "handL": handL, "hip": hipC}

def _draw_face(cv, headC, face_dir, U, R, hr, expr):
    right2 = vnorm(vcross(U, face_dir)) if abs(vdot(U, face_dir)) < 0.95 else R
    up2 = vnorm(vcross(face_dir, right2))
    fc = vadd(headC, vmul(face_dir, hr*0.92))
    dark = (38, 30, 26)
    for sgn in (-1, 1):
        eye = vadd(vadd(fc, vmul(right2, sgn*hr*0.38)), vmul(up2, hr*0.10))
        brow_a = vadd(vadd(eye, vmul(up2, hr*0.34)), vmul(right2, -sgn*hr*0.20))
        brow_b = vadd(vadd(eye, vmul(up2, hr*0.30)), vmul(right2, sgn*hr*0.22))
        if expr == "surpreso":
            cv.circle_billboard(eye, hr*0.21, (255, 255, 255))
            cv.circle_billboard(vadd(eye, vmul(face_dir, hr*0.1)), hr*0.10, dark)
            cv.line3d(brow_a, brow_b, hr*0.09, dark)
        elif expr == "assustado":
            cv.circle_billboard(eye, hr*0.24, (255, 255, 255))
            cv.circle_billboard(vadd(eye, vmul(face_dir, hr*0.1)), hr*0.11, dark)
            cv.line3d(vadd(brow_a, vmul(up2, hr*0.14)), vadd(brow_b, vmul(up2, hr*0.14)), hr*0.09, dark)
        elif expr == "concentrado":
            cv.line3d(vadd(eye, vmul(right2, -hr*0.18)), vadd(eye, vmul(right2, hr*0.18)), hr*0.09, dark)
            cv.line3d(brow_a, vadd(brow_b, vmul(up2, -hr*0.16)), hr*0.09, dark)
        else:
            cv.circle_billboard(eye, hr*0.11, dark)
            cv.line3d(brow_a, brow_b, hr*0.07, dark)
    mouth_c = vadd(fc, vmul(up2, -hr*0.42))
    if expr == "surpreso":
        cv.circle_billboard(mouth_c, hr*0.20, dark)
    elif expr == "assustado":
        pts = []
        for i in range(5):
            off = (i-2)*hr*0.16
            pts.append(vadd(mouth_c, vadd(vmul(right2, off), vmul(up2, (0.06 if i % 2 else -0.06)*hr))))
        draw_tube(cv, pts, hr*0.08, dark)
    elif expr == "concentrado":
        cv.line3d(vadd(mouth_c, vmul(right2, -hr*0.22)), vadd(mouth_c, vmul(right2, hr*0.22)), hr*0.08, dark)
    else:
        a = vadd(mouth_c, vmul(right2, -hr*0.20)); b = vadd(mouth_c, vmul(right2, hr*0.20))
        mid = vadd(mouth_c, vmul(up2, hr*0.05))
        draw_tube(cv, [a, mid, b], hr*0.07, dark)

# ---------------- personagens ----------------
def vitor_cfg(t, pos, walk=True):
    vz = pos[2]
    phase = vz*2.55 + 0.7 if walk else None
    expr = "neutro"
    if t > 4.1: expr = "surpreso"
    head = (0.0, 0.0)
    if t > 4.2: head = (0.0, 0.75)  # olhando p/ cima (cena zenital)
    return {
        "pos": pos, "yaw": 0.0, "walk_phase": phase,
        "pose": {"armR": (0.65, 0.10, 1.85), "head": head, "lean": 0.09},
        "colors": {"shirt": (255, 205, 40), "sleeve": (255, 205, 40), "pants": (36, 82, 178),
                   "skin": (244, 205, 164), "hair": (46, 34, 26), "shoes": (238, 238, 240)},
        "accessories": {"backpack": (196, 48, 44), "headphones": True, "phone": True, "hair": True},
        "expression": expr,
    }

def tech_cfg(pos, pose, expr):
    return {
        "pos": pos, "yaw": math.pi/2, "walk_phase": None, "pose": pose,
        "colors": {"shirt": (36, 84, 168), "sleeve": (36, 84, 168), "pants": (36, 84, 168),
                   "skin": (240, 198, 158), "shoes": (52, 44, 36), "glove": (206, 170, 110)},
        "accessories": {"helmet": (248, 196, 32), "harness": True},
        "expression": expr,
    }

def pedestrian_cfg(pos, phase, yaw):
    return {
        "pos": pos, "yaw": yaw, "walk_phase": phase, "pose": {"lean": 0.06},
        "colors": {"shirt": (40, 150, 140), "sleeve": (40, 150, 140), "pants": (52, 54, 64),
                   "skin": (232, 190, 150), "hair": (30, 24, 20), "shoes": (60, 60, 66)},
        "accessories": {"hair": True}, "expression": "neutro",
    }

# ---------------- posições / câmeras ----------------
VX = 1.6
def vitor_pos(t):
    return (VX, 0.0, -6.8 + 1.5*t)

def key_interp(t, keys):
    """keys: lista (tempo, valor_vetor). Interpola com smoothstep entre chaves."""
    if t <= keys[0][0]: return keys[0][1]
    if t >= keys[-1][0]: return keys[-1][1]
    for i in range(len(keys)-1):
        t0, v0 = keys[i]; t1, v1 = keys[i+1]
        if t0 <= t <= t1:
            u = smooth((t-t0)/max(1e-6, t1-t0))
            return vmix(v0, v1, u)
    return keys[-1][1]

def shake_offset(t, frame):
    """Camera shake determinístico nos estalos (12.65/13.9/15.15/15.6)."""
    amp = 0.0
    for c, a in ((12.65, 0.055), (13.9, 0.075), (15.15, 0.11), (15.6, 0.06)):
        dt = t - c
        if 0 <= dt < 0.55:
            amp = max(amp, a * math.exp(-dt*7))
    if amp <= 0: return (0.0, 0.0, 0.0)
    return (math.sin(frame*12.9898)*amp, math.cos(frame*7.233)*amp*0.8, math.sin(frame*3.7)*amp*0.5)

# unidade de AC: posição/rotação por cena
UNIT_Z = -3.0
def unit_state(t):
    """Retorna (centro, rotz_rad, modo)."""
    xw = FACADE_X - 0.45
    if t < 2.15:
        return (xw, 28.55, UNIT_Z), 0.0, "mounted"
    if t < 3.3:  # whip: afrouxa/inclina (prévia do gancho)
        u = (t-2.15)/1.15
        return (xw-0.05*u, 28.55-0.45*u*u, UNIT_Z), math.radians(13*u), "loose"
    if t < 5.5:  # zenital: queda em câmera lenta sobre o Vitor
        u = (t-3.3)/2.2
        y = lerp(28.1, 6.5, u*u*0.85 + u*0.15)
        return (lerp(4.0, 3.3, u), y, UNIT_Z), math.radians(-58*u*u), "zenith_fall"
    if t < 15.5:  # montada de novo em manutenção (montagem explicativa)
        if t < 12.5:
            return (xw, 28.55, UNIT_Z), 0.0, "mounted"
        u = (t-12.5)/3.0  # close do suporte: inclina/escorrega
        return (xw-0.18*smooth(u), 28.55-0.30*u*u, UNIT_Z), math.radians(17*smooth(u)), "slipping"
    if t < 17.5:  # cena 6: despenca do suporte
        u = (t-15.5)/2.0
        y = lerp(28.3, 16.5, u*u)
        return (lerp(3.95, 3.75, u), y, UNIT_Z), math.radians(38*u), "drop"
    # cena 7: tracking
    u = (t-17.5)/2.5
    y = lerp(16.5, 6.8, u*u*0.9+u*0.1)
    return (lerp(3.75, 3.45, u), y, UNIT_Z), math.radians(38+125*u), "tracking"

SPEED_KEYS = [(17.5, 26), (18.1, 33), (18.6, 35), (19.2, 48), (20.0, 62)]
def speed_at(t):
    if t <= SPEED_KEYS[0][0]: return SPEED_KEYS[0][1]
    for i in range(len(SPEED_KEYS)-1):
        t0, v0 = SPEED_KEYS[i]; t1, v1 = SPEED_KEYS[i+1]
        if t0 <= t <= t1: return lerp(v0, v1, (t-t0)/(t1-t0))
    return SPEED_KEYS[-1][1]

def scene_camera(t, frame, W, H):
    vz = vitor_pos(t)[2]
    shake = shake_offset(t, frame)
    if t < 2.15:
        pos = key_interp(t, [(0, (-0.3, 1.65, 6.8)), (2.15, (0.5, 1.58, 4.6))])
        tgt = (VX-0.85, 1.30, vz+0.4)
        return Cam(vadd(pos, shake), tgt, W, H, 71)
    if t < 3.3:
        u = (t-2.15)/1.15
        e = ease_in_out(u)
        pos = vmix((1.1, 1.7, vz+3.4), (2.2, 22.0, UNIT_Z+2.5), e)
        tgt = vmix((VX, 1.7, vz), (4.0, 28.4, UNIT_Z), e)
        return Cam(vadd(pos, shake), tgt, W, H, 68)
    if t < 5.5:
        pos = (VX+1.1, 30.5, vz+5.5)
        tgt = (VX+1.5, 0.0, vz-1.7)
        return Cam(pos, tgt, W, H, 66, up_hint=(0, 0, -1))
    if t < 8.5:
        bob = math.sin(t*7.3)*0.025
        pos = (VX-3.5, 1.55+bob, vz+1.3)
        tgt = (VX+0.4, 1.32, vz-0.3)
        return Cam(vadd(pos, shake), tgt, W, H, 66)
    if t < 12.5:
        pos = key_interp(t, [(8.5, (0.2, 1.7, 3.6)), (10.5, (0.4, 12.0, 3.0)), (12.5, (1.0, 25.5, 1.8))])
        tgt = key_interp(t, [(8.5, (FACADE_X, 16.0, UNIT_Z)), (10.5, (FACADE_X, 25.0, UNIT_Z)), (12.5, (3.8, 29.8, UNIT_Z))])
        return Cam(vadd(pos, shake), tgt, W, H, 66)
    if t < 15.5:
        pos = (2.0, 28.95, -0.85)
        tgt = (FACADE_X-0.1, 28.3, UNIT_Z)
        return Cam(vadd(pos, shake), tgt, W, H, 62)
    if t < 17.5:
        pos = key_interp(t, [(15.5, (1.3, 21.0, 2.0)), (17.5, (1.0, 19.5, 2.6))])
        tgt = key_interp(t, [(15.5, (3.85, 27.5, UNIT_Z)), (17.5, (3.85, 23.0, UNIT_Z))])
        return Cam(vadd(pos, shake), tgt, W, H, 66)
    # tracking da queda
    (ux, uy, uz), _, _ = unit_state(t)
    pos = (ux-2.7, uy+0.8, uz+3.6)
    tgt = (ux+0.2, uy-0.3, uz)
    return Cam(vadd(pos, shake), tgt, W, H, 70)

# ---------------- overlays 2D (pós-3D) ----------------
def draw_whip_streaks(img, t):
    if not (2.15 <= t < 3.3): return img
    u = (t-2.15)/1.15
    env = math.sin(u*math.pi)
    if env <= 0.02: return img
    W, H = img.size
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rng = np.random.default_rng(5)
    for i in range(26):
        x = rng.random()*W; wdt = (3+rng.random()*14)*(W/540)
        a = int(70*env*(0.4+rng.random()*0.6))
        d.rectangle([x, 0, x+wdt, H], fill=(255, 226, 180, a))
    ov = ov.filter(ImageFilter.GaussianBlur(2))
    img.alpha_composite(ov)
    return img

def draw_captions(img, t, words, seg_bounds):
    # segmento atual
    seg = None
    for i, (a, b) in enumerate(seg_bounds):
        if a <= t < b: seg = i+1; break
    if seg is None: return img
    sw = [w for w in words if w["seg"] == seg]
    active = None
    for i, w in enumerate(sw):
        if w["start"] <= t < w["end"]: active = i; break
    if active is None:
        # entre palavras: mantém última chunk visível por 0.45s após o fim do segmento de fala
        past = [i for i, w in enumerate(sw) if w["end"] <= t]
        if not past or t - sw[past[-1]]["end"] > 0.5: return img
        active = past[-1]
    W, H = img.size
    scale = H/1920.0
    font = ImageFont.truetype(FONT_BOLD, max(20, int(64*scale)))
    per = 4
    chunk_start = (active//per)*per
    chunk = sw[chunk_start:chunk_start+per]
    # duas linhas máx: quebra em 2+2 quando 4 palavras
    lines = [chunk[:2], chunk[2:]] if len(chunk) > 2 else [chunk]
    if len(chunk) == 3: lines = [chunk[:2], chunk[2:]]
    line_h = int(78*scale)
    block_h = line_h*len(lines)
    base_y = int(H*0.815)  # acima da zona de UI do TikTok
    d = ImageDraw.Draw(img)
    for li, line in enumerate(lines):
        # largura total
        widths = []
        for w in line:
            bb = d.textbbox((0, 0), w["word"].upper(), font=font)
            widths.append(bb[2]-bb[0])
        gap = int(18*scale)
        total_w = sum(widths) + gap*(len(line)-1)
        x = (W-total_w)/2
        y = base_y - block_h + li*line_h
        for wi, w in enumerate(line):
            gi = chunk_start + sum(len(l) for l in lines[:li]) + wi
            is_act = (gi == active)
            pop = 1.0
            if is_act:
                age = max(0.0, t - w["start"])
                pop = 1 + 0.22*math.exp(-age*5.5)
            fnt = font if not is_act else ImageFont.truetype(FONT_BOLD, max(20, int(64*scale*pop)))
            txt = w["word"].upper()
            bb = d.textbbox((0, 0), txt, font=fnt)
            tw = bb[2]-bb[0]
            x_adj = x - (tw-widths[wi])/2 if is_act else x
            y_adj = y - int((fnt.size-64*scale)*0.35)
            col = (255, 168, 28) if is_act else (255, 255, 255)
            # contorno
            ow = max(2, int(7*scale))
            for dx in (-ow, 0, ow):
                for dy in (-ow, 0, ow):
                    if dx == 0 and dy == 0: continue
                    d.text((x_adj+dx, y_adj+dy), txt, font=fnt, fill=(12, 10, 8))
            d.text((x_adj, y_adj), txt, font=fnt, fill=col)
            x += (tw if is_act else widths[wi]) + gap
    return img

def draw_speedometer(img, t):
    if t < 17.5: return img
    W, H = img.size
    scale = H/1920.0
    sp = speed_at(t)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    pw, ph = int(560*scale), int(150*scale)
    x0, y0 = (W-pw)//2, int(105*scale)
    d.rounded_rectangle([x0, y0, x0+pw, y0+ph], radius=int(36*scale), fill=(14, 12, 18, 196), outline=(255, 168, 28, 255), width=max(2, int(4*scale)))
    font_n = ImageFont.truetype(FONT_BOLD, int(84*scale))
    font_s = ImageFont.truetype(FONT_BOLD, int(40*scale))
    font_t = ImageFont.truetype(FONT_BOLD, int(30*scale))
    txt = f"{int(round(sp))}"
    bb = d.textbbox((0, 0), txt, font=font_n)
    tw = bb[2]-bb[0]
    cx = x0 + pw//2 - int(70*scale)
    d.text((cx-tw//2, y0+int(18*scale)-bb[1]), txt, font=font_n, fill=(255, 176, 32))
    d.text((cx+tw//2+int(10*scale), y0+int(66*scale)), "km/h", font=font_s, fill=(255, 255, 255))
    d.text((x0+int(26*scale), y0+int(108*scale)), "QUEDA LIVRE DO APARELHO", font=font_t, fill=(220, 220, 225))
    # agulha / medidor lateral
    ccx, ccy = x0+pw-int(105*scale), y0+ph//2
    R = int(52*scale)
    d.arc([ccx-R, ccy-R, ccx+R, ccy+R], start=120, end=420, fill=(255, 255, 255, 200), width=max(2, int(5*scale)))
    ang = math.radians(120 + 300*clamp(sp/70.0, 0, 1))
    ex, ey = ccx+math.cos(ang)*R*0.82, ccy+math.sin(ang)*R*0.82
    d.line([(ccx, ccy), (ex, ey)], fill=(255, 90, 60), width=max(2, int(6*scale)))
    d.ellipse([ccx-7*scale, ccy-7*scale, ccx+7*scale, ccy+7*scale], fill=(255, 255, 255))
    img.alpha_composite(ov)
    # linhas de vento ao redor da unidade (screen-space, laterais)
    d2 = ImageDraw.Draw(img)
    rng = np.random.default_rng(int(t*24))
    for i in range(14):
        x = rng.random()*W; y = rng.random()*H
        ln = (40+rng.random()*110)*(W/540)
        d2.line([(x, y), (x, y-ln)], fill=(255, 240, 220), width=max(1, int(3*scale)))
    return img

# ---------------- composição por cena ----------------
WORDS = None
def load_words():
    global WORDS
    with open(os.path.join(ROOT, "audio/words.json"), encoding="utf-8") as f:
        WORDS = json.load(f)
    return WORDS

def render_frame(t, frame_idx, W, H):
    cam = scene_camera(t, frame_idx, W, H)
    cv = Canvas(cam)
    # céu + sol (screen-space, antes do 3D)
    img = sky_image(W, H)
    sun_far = vadd(cam.pos, vmul(SUN_DIR, 120))
    ps = cam.project(sun_far)
    if ps is not None and -300 < ps[0] < W+300 and -300 < ps[1] < H+300:
        spr = sun_sprite().resize((int(W*0.85), int(W*0.85)), Image.LANCZOS)
        img.alpha_composite(spr, (int(ps[0]-spr.width/2), int(ps[1]-spr.height/2)))
    vz = vitor_pos(t)[2]
    opts = {}
    build_city(cv, t, cam, opts)
    # ônibus (visível sobretudo na cena 1)
    bus_z = -10.5 + 2.2*t if t < 5.5 else (3.0 + 1.8*(t-5.5))
    if -30 < bus_z < 25:
        build_bus(cv, bus_z)
    # banca (cena 3 em destaque; presente no mundo sempre)
    build_banca(cv)
    # carros simples estacionados na rua (profundidade)
    for (cx_, cz_, cc) in ((-8.6, -20, (140, 60, 52)), (-8.8, -27, (70, 100, 150))):
        box(cv, cx_, 0.85, cz_, 1.75, 1.05, 4.2, cc)
        box(cv, cx_, 1.55, cz_-0.2, 1.6, 0.6, 2.2, tuple(int(v*0.8) for v in cc))
    # unidade de AC + suporte + balancim
    (uc, urotz, mode) = unit_state(t)
    recoil = 0.0
    if t >= 15.5:
        recoil = smooth(clamp((t-15.5)/0.7, 0, 1))
    crack = 0.0
    if t >= 12.5:
        crack = clamp((t-12.5)/2.6, 0, 1)
    chunk_dt = None
    if t >= 13.9:
        chunk_dt = t-13.9
    if mode in ("mounted", "slipping", "loose"):
        tilt_br = abs(urotz)
        if mode == "mounted" and t < 12.5:
            # balancim presente nas cenas 2a(em quadro no topo)/4 — desenha sempre que montado
            build_bracket(cv, tilt=0.0, crack=0.0)
        else:
            build_bracket(cv, tilt=tilt_br, crack=crack, chunk_t=(t-13.9 if t >= 13.9 else None))
    bal_pos = build_balancim(cv, recoil=recoil)
    # cabos da unidade (montada: até a parede; caindo: arrastando)
    if mode in ("mounted", "slipping", "loose"):
        cpts = [(uc[0]+0.1, uc[1]-0.3, uc[2]+0.3), (FACADE_X-0.35, uc[1]-0.62, uc[2]+0.45), (FACADE_X-0.12, uc[1]-0.1, uc[2]+0.42), (FACADE_X-0.05, uc[1]+0.72, uc[2]+0.4)]
        build_ac_unit(cv, uc, rotz=urotz, cable_pts=cpts)
    else:
        # cabo chicoteando no ar
        wob = math.sin(t*17)*0.14
        cpts = [(uc[0]+0.05, uc[1]-0.3, uc[2]+0.3), (uc[0]+0.30+wob, uc[1]-0.62, uc[2]+0.48),
                (uc[0]+0.10-wob*0.7, uc[1]-0.98, uc[2]+0.30), (uc[0]+0.28, uc[1]-1.32, uc[2]+0.42)]
        urotx = 0.0
        if mode == "tracking":
            urotx = math.radians(38) * math.sin(clamp((t-17.5)/2.5, 0, 1) * math.pi)
        elif mode == "zenith_fall":
            urotx = math.radians(16) * clamp((t-3.3)/2.2, 0, 1)
        usc = 1.35 if mode == "zenith_fall" else (1.15 if mode in ("tracking", "drop") else 1.0)
        build_ac_unit(cv, uc, rotz=urotz, rotx=urotx, cable_pts=cpts, sc=usc)
        # sombra crescente no chão (zenital)
        if mode == "zenith_fall":
            sr_ = lerp(0.45, 1.5, clamp((28.1-uc[1])/22, 0, 1))
            cv.ellipse_ground((uc[0], 0.04, uc[2]), sr_, sr_*0.8, (74, 72, 70))
    # transeunte ao fundo
    ped_z = 5.0 - 1.35*t
    ped_x = 3.05
    if -25 < ped_z < 10:
        pp = pedestrian_cfg((ped_x, 0, ped_z), ped_z*2.4, math.pi)
        build_stickman3D(cv, pp)
        cv.ellipse_ground((ped_x, 0.03, ped_z), 0.42, 0.42, (92, 90, 88))
    # técnicos no balancim (cenas 4 e 6; também visíveis na 2a distante)
    show_techs = (t >= 8.5) or (2.15 <= t < 3.3)
    if show_techs:
        bx, by, bz = bal_pos
        startled = smooth(clamp((t-15.5)/0.8, 0, 1)) if t >= 15.5 else 0.0
        work_arm = (1.05, 0.18, 0.55)
        up_armL = (2.35, 0.55, 0.25); up_armR = (2.55, 0.5, 0.2)
        aL = vmix3(work_arm, up_armL, startled); aR = vmix3(work_arm, up_armR, startled)
        exprT = "concentrado" if startled < 0.3 else "assustado"
        headT = (0.0, 0.12) if startled < 0.3 else (-0.85, 0.30)
        leanT = 0.22 - 0.25*startled
        for (tz_off, ph) in ((-0.72, 0.0), (0.78, 1.4)):
            sway_t = math.sin(t*1.7+ph)*0.03
            cfgT = tech_cfg((bx, by, bz+tz_off),
                            {"armL": aL, "armR": aR, "head": headT, "lean": leanT, "long_sleeve": True},
                            exprT)
            build_stickman3D(cv, cfgT)
    # Vitor (não aparece nos closes altos das cenas 5-7 exceto zenital)
    show_vitor = t < 15.5
    if show_vitor:
        vp = vitor_pos(t)
        cfgV = vitor_cfg(t, vp)
        if t >= 5.5 and t < 8.5:
            # plano médio: olhar rápido p/ cima no fim (premonição)
            if t > 7.6:
                cfgV["pose"]["head"] = (0.0, 0.55); cfgV["expression"] = "surpreso"
        build_stickman3D(cv, cfgV)
        cv.ellipse_ground((vp[0], 0.03, vp[2]), 0.45, 0.45, (88, 86, 84))
    cv.render(img)
    # pós: whip streaks, vinheta, velocímetro, legendas
    img = draw_whip_streaks(img, t)
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    arr *= vignette(W, H)[:, :, None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    img = draw_speedometer(img, t)
    if WORDS:
        img = draw_captions(img, t, WORDS["words"], [(s["start"], s["end"]) for s in WORDS["segments"]])
    return img.convert("RGB")

def vmix3(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["preview", "final"], default="preview")
    ap.add_argument("--still", type=str, default="")
    ap.add_argument("--w", type=int, default=0)
    ap.add_argument("--h", type=int, default=0)
    args = ap.parse_args()
    load_words()
    if args.still:
        W = args.w or 540; H = args.h or 960
        os.makedirs(os.path.join(ROOT, "renders/stills"), exist_ok=True)
        for ts in args.still.split(","):
            t = float(ts)
            fr = int(t*FPS)
            img = render_frame(t, fr, W, H)
            out = os.path.join(ROOT, f"renders/stills/t{t:05.2f}.png")
            img.save(out)
            print("still:", out)
        return
    if args.mode == "preview":
        W, H = 540, 960
        out = os.path.join(ROOT, "renders/preview.mp4")
    else:
        W, H = 1080, 1920
        out = os.path.join(ROOT, "web/video_final.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    n = int(DUR*FPS)
    cmd = [FF, "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if args.mode == "final":
        cmd += ["-i", os.path.join(ROOT, "audio/mix.wav"), "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high", "-preset", "medium",
                "-crf", "17", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    else:
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20"]
    cmd += [out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(n):
            t = f/FPS
            img = render_frame(t, f, W, H)
            proc.stdin.write(img.tobytes())
            if f % 48 == 0:
                print(f"frame {f}/{n} t={t:.1f}s", flush=True)
    finally:
        proc.stdin.close()
    proc.wait()
    print("OK ->", out, "rc=", proc.returncode)

if __name__ == "__main__":
    main()
