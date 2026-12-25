"""Renderer 3D procedural (Metodo D): projecao perspectiva CPU, stickmans articulados,
iluminacao de 3 pontos simulada, cenario em camadas. Sem dependencias alem de PIL/numpy."""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops

W, H, FPS = 1080, 1920, 30
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def font(sz, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, sz)

def clamp(v, a, b): return max(a, min(b, v))
def lerp(a, b, t): return a + (b - a) * t
def smooth(a, b, x):
    t = clamp((x - a) / (b - a) if b > a else 1.0, 0.0, 1.0)
    return t * t * (3 - 2 * t)
def shade(c, f):
    return tuple(int(clamp(v * f, 0, 255)) for v in c)
def mix(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))

class Cam:
    """Camera perspectiva: pos (x,y,z), alvo, fov vertical em graus."""
    def __init__(self, pos, look, fov=42):
        self.pos = np.array(pos, float); self.look = np.array(look, float); self.fov = fov
        f = self.look - self.pos; f = f / np.linalg.norm(f); self.fwd = f
        # camera em -Z olhando p/ +Z: right = up x fwd => +X do mundo = direita da tela
        r = np.cross(np.array([0, 1, 0.0]), f); r = r / (np.linalg.norm(r) + 1e-9); self.right = r
        self.up = np.cross(f, r)
        self.focal = (H / 2) / math.tan(math.radians(fov / 2))
    def project(self, p):
        d = np.array(p, float) - self.pos
        z = float(np.dot(d, self.fwd))
        if z < 0.1: z = 0.1
        x = float(np.dot(d, self.right)); y = float(np.dot(d, self.up))
        return (W / 2 + self.focal * x / z, H / 2 - self.focal * y / z, z)
    def px_per_m(self, p):
        pr = self.project(p); return self.focal / pr[2], pr

# ---------- sprites pre-renderizados ----------
def _glow_sprite(sz=256, inner=(255, 220, 140)):
    yy, xx = np.mgrid[0:sz, 0:sz]
    d = np.sqrt((xx - sz/2)**2 + (yy - sz/2)**2) / (sz/2)
    a = np.clip(1 - d, 0, 1) ** 2 * 0.55
    arr = np.zeros((sz, sz, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = inner; arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")
GLOW = _glow_sprite()

def _vignette():
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W/2) / (W*0.72))**2 + ((yy - H/2) / (H*0.72))**2)
    a = np.clip(d - 0.55, 0, 1) * 0.55
    arr = np.zeros((H, W, 4), np.uint8); arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")
VIGNETTE = _vignette()

def _gradient(top, mid, bot):
    grad = np.zeros((H, W, 3), np.uint8)
    for y in range(H):
        tt = y / H
        c = mix(top, mid, tt*2) if tt < 0.5 else mix(mid, bot, (tt-.5)*2)
        grad[y, :, :] = c
    return Image.fromarray(grad, "RGB")
GRADIENTS = {
    "hall": _gradient((34, 24, 54), (74, 44, 62), (96, 58, 44)),
    "walls": _gradient((58, 38, 92), (196, 96, 84), (255, 176, 96)),
    "close": _gradient((30, 22, 50), (66, 38, 56), (88, 50, 42)),
}
GRADIENTS["pit"] = GRADIENTS["hall"]

def _jar_sprite():
    """Jarro de bronze abaloado (400x560), recortado ao bbox do corpo."""
    iw, ih = 400, 560
    prof = [(0.52, 0.00), (0.78, 0.07), (0.98, 0.20), (1.00, 0.34), (0.90, 0.50),
            (0.74, 0.64), (0.58, 0.76), (0.56, 0.85), (0.68, 0.93), (0.72, 1.00)]
    base = np.array([172, 120, 64], float)
    arr = np.zeros((ih, iw, 4), np.uint8)
    xs = np.linspace(-1, 1, iw)
    col_light = np.clip(0.42 + 0.62 * np.clip(0.62 - xs * 0.95, 0, 1.35), 0.28, 1.28)
    for row in range(ih):
        v = 1 - row / ih
        r = np.interp(v, [pp[1] for pp in prof], [pp[0] for pp in prof])
        ridge = 0.93 + 0.07 * math.sin(v * 26) ** 2
        for col in np.where(np.abs(xs) <= r)[0]:
            arr[row, col, :3] = np.clip(base * col_light[col] * ridge, 0, 255).astype(np.uint8)
            arr[row, col, 3] = 255
    img = Image.fromarray(arr, "RGBA")
    dr = ImageDraw.Draw(img)
    dr.ellipse([iw*0.27, 2, iw*0.73, ih*0.09], fill=(36, 24, 14, 255), outline=(224, 174, 82, 255), width=6)
    for yy, fr in ((0.62, (0.34, 0.44, 0.50, 0.56, 0.66)), (0.42, (0.30, 0.50, 0.70)), (0.24, (0.38, 0.50, 0.62))):
        for fx in fr:
            xx = iw * fx
            dr.ellipse([xx-7, ih*yy-7, xx+7, ih*yy+7], fill=(236, 194, 94, 255))
    bbox = img.getbbox()
    return img.crop(bbox) if bbox else img
JAR_SPRITE = _jar_sprite()

# ---------- primitivas ----------
def poly3(dr, cam, pts, color):
    sp = [cam.project(p)[:2] for p in pts]
    dr.polygon(sp, fill=color)

LIGHTS = [np.array([-0.55, 0.75, -0.35]), np.array([0.7, 0.25, -0.3]), np.array([0.1, 0.35, 0.9])]
WEIGHTS = [0.62, 0.30, 0.38]
def face_light(n):
    n = n / (np.linalg.norm(n) + 1e-9)
    v = 0.34
    for L, w in zip(LIGHTS, WEIGHTS):
        v += w * max(0.0, float(np.dot(n, L)))
    return clamp(v, 0.30, 1.25)

def box3(dr, cam, center, size, color, yaw_deg=0.0):
    """Caixa 3D com faces sombreadas por 3 pontos de luz, painter por profundidade."""
    cx, cy, cz = center; sx, sy, sz = [s/2 for s in size]
    yaw = math.radians(yaw_deg); cy_, sy_ = math.cos(yaw), math.sin(yaw)
    def rot(x, y, z):
        return (cx + x*cy_ + z*sy_, cy + y, cz - x*sy_ + z*cy_)
    corners = {}
    for i, (x, y, z) in enumerate([( -sx,-sy,-sz),(sx,-sy,-sz),(sx,sy,-sz),(-sx,sy,-sz),
                                    (-sx,-sy,sz),(sx,-sy,sz),(sx,sy,sz),(-sx,sy,sz)]):
        corners[i] = rot(x, y, z)
    faces = [(0,1,2,3,(0,0,-1)), (5,4,7,6,(0,0,1)), (4,0,3,7,(-1,0,0)), (1,5,6,2,(1,0,0)),
             (3,2,6,7,(0,1,0)), (4,5,1,0,(0,-1,0))]
    rendered = []
    for f in faces:
        pts = [corners[i] for i in f[:4]]
        n = np.array(f[4], float)
        nr = np.array([n[0]*cy_ + n[2]*sy_, n[1], -n[0]*sy_ + n[2]*cy_])
        zc = np.mean([cam.project(p)[2] for p in pts])
        rendered.append((zc, pts, shade(color, face_light(nr))))
    rendered.sort(key=lambda t: -t[0])
    for _, pts, col in rendered:
        poly3(dr, cam, pts, col)

def line3(dr, cam, p1, p2, width_m, color):
    s1 = cam.project(p1); s2 = cam.project(p2)
    z = (s1[2] + s2[2]) / 2
    wpx = max(2, int(cam.focal * width_m / z))
    dr.line([s1[:2], s2[:2]], fill=color, width=wpx)
    r = wpx / 2
    dr.ellipse([s1[0]-r, s1[1]-r, s1[0]+r, s1[1]+r], fill=color)
    dr.ellipse([s2[0]-r, s2[1]-r, s2[0]+r, s2[1]+r], fill=color)

def sphere_px(dr, c_px, r_px, base, hi=None):
    hi = hi or shade(base, 1.35)
    x, y = c_px
    dr.ellipse([x-r_px, y-r_px, x+r_px, y+r_px], fill=shade(base, 0.72))          # rim
    dr.ellipse([x-r_px*0.92, y-r_px*0.94, x+r_px*0.92, y+r_px*0.92], fill=base)   # corpo
    dr.ellipse([x-r_px*0.62, y-r_px*0.78, x+r_px*0.18, y-r_px*0.10], fill=hi)     # brilho-chave
    dr.ellipse([x-r_px*0.30, y-r_px*0.52, x-r_px*0.05, y-r_px*0.30], fill=(255,255,255))  # specular

def paste_sprite(img, sprite, center_px, radius_px, rotate=0):
    d = max(8, int(radius_px * 2))
    sp = sprite.resize((d, d), Image.LANCZOS)
    if rotate: sp = sp.rotate(rotate, resample=Image.BICUBIC, expand=False)
    img.alpha_composite(sp, (int(center_px[0] - d/2), int(center_px[1] - d/2)))

# ---------- jarro + dragoes ----------
def draw_jar(img, dr, cam, base_pos, height_m, radius_m, dragon_count=13, t=0.0, tilt_deg=0.0):
    bx, by, bz = base_pos
    ppm, pc = cam.px_per_m((bx, by + height_m/2, bz))
    h_px = height_m * ppm; w_px = 2 * radius_m * ppm * 1.12
    cx, cy = pc[0], pc[1]
    jar = JAR_SPRITE.resize((int(w_px), int(h_px)), Image.LANCZOS)
    if tilt_deg: jar = jar.rotate(tilt_deg, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(jar, (int(cx - jar.width/2), int(cy - jar.height/2 + h_px*0.18)))
    # sombra de contacto apenas quando o jarro esta apoiado
    if by <= 0.65:
        sp = cam.project((bx, by, bz)); r = radius_m * ppm * 0.95
        dr.ellipse([sp[0]-r, sp[1]-r*0.20, sp[0]+r, sp[1]+r*0.20], fill=(24, 18, 26))
    # dragoes dourados ao redor da boca (cabecas na borda do labio, focinho p/ centro)
    top_y = by + height_m * 0.99
    gold, gold_d = (236, 190, 80), (180, 138, 44)
    fwd_h = np.array([cam.fwd[0], 0, cam.fwd[2]]); fwd_h = fwd_h / (np.linalg.norm(fwd_h) + 1e-9)
    right_h = np.array([cam.right[0], 0, cam.right[2]]); right_h = right_h / (np.linalg.norm(right_h) + 1e-9)
    mouth_c = cam.project((bx, top_y - 0.10, bz))
    centre_px = cam.project((bx, by + height_m/2, bz))[:2]
    def _tilt_pt(pt):
        if not tilt_deg: return pt
        A = math.radians(tilt_deg)
        dx, dy = pt[0]-centre_px[0], pt[1]-centre_px[1]
        return (centre_px[0] + dx*math.cos(A) + dy*math.sin(A), centre_px[1] - dx*math.sin(A) + dy*math.cos(A))
    mouth_c = (*_tilt_pt(mouth_c[:2]), mouth_c[2])
    for i2 in range(dragon_count):
        a = math.pi * (0.06 + 0.88 * (i2 / max(1, dragon_count - 1)))
        off = np.cos(a) * right_h * radius_m * 0.92 + math.sin(a) * (-fwd_h) * radius_m * 0.92
        hp = (bx + float(off[0]), top_y + 0.05 * math.sin(t * 2 + i2 * 1.7), bz + float(off[2]))
        neck_low = (bx + float(off[0]) * 1.02, top_y - radius_m * 0.38, bz + float(off[2]) * 1.02)
        nl_px = _tilt_pt(cam.project(neck_low)[:2]); hp_px = _tilt_pt(cam.project(hp)[:2])
        dr.line([nl_px, hp_px], fill=gold, width=max(3, int(cam.focal * 0.06 / cam.project(hp)[2])))
        sp2 = (*hp_px, cam.project(hp)[2]); r2 = max(5, cam.focal * 0.125 / sp2[2])
        sphere_px(dr, sp2[:2], r2, gold, hi=(255, 230, 150))
        snout = (sp2[0] + (mouth_c[0] - sp2[0]) * 0.22, sp2[1] + (mouth_c[1] - sp2[1]) * 0.22 + r2 * 0.5)
        dr.polygon([(sp2[0]-r2*0.8, sp2[1]-r2*0.2), (sp2[0]+r2*0.8, sp2[1]-r2*0.2), snout], fill=gold_d)
        dr.line([sp2[:2], (sp2[0]-r2*0.9, sp2[1]-r2*1.15)], fill=gold_d, width=3)
        dr.line([sp2[:2], (sp2[0]+r2*0.9, sp2[1]-r2*1.15)], fill=gold_d, width=3)
        ep = (sp2[0] + (mouth_c[0]-sp2[0]) * 0.08, sp2[1] - r2 * 0.25)
        dr.ellipse([ep[0]-2.5, ep[1]-2.5, ep[0]+2.5, ep[1]+2.5], fill=(60, 36, 20))

def draw_ball(img, dr, cam, pos, r_m=0.16, glow=0.0):
    ppm, pc = cam.px_per_m(pos)
    if glow > 0:
        paste_sprite(img, GLOW, pc[:2], r_m * ppm * 3.2 * glow)
    sphere_px(dr, pc[:2], r_m * ppm, (240, 196, 84), hi=(255, 238, 170))

# ---------- stickman ----------
def _rot2(x, y, deg):
    a = math.radians(deg); return (x*math.cos(a) - y*math.sin(a), x*math.sin(a) + y*math.cos(a))

def char_points(c):
    """Retorna dict de juntas 3D. Pe ancorado: pescoço/tornozelo y>=0.07, pes no chao y=0.03."""
    x, z = c["pos"]; yaw = math.radians(c.get("yaw", 0))
    F = np.array([math.sin(yaw), 0, -math.cos(yaw)]); R = np.array([math.cos(yaw), 0, math.sin(yaw)])
    s = c.get("scale", 1.0); bob = c.get("bob", 0.0); bend = c.get("bend", 0.0)
    base = np.array([x, 0, z], float)
    def P(r, y, f):
        return tuple(base + R * (r * s) + np.array([0, y * s, 0.0]) + F * (f * s))
    hip_y, sh_y = 0.98 + bob, 1.42 + bob
    hip_l, hip_r = P(-0.14, hip_y, 0), P(0.14, hip_y, 0)
    sh_l = P(-0.27, sh_y, bend * 0.30); sh_r = P(0.27, sh_y, bend * 0.30)
    foot_l = P(c.get("foot_l_r", -0.16), 0.07, c.get("foot_l_f", 0.0))
    foot_r = P(c.get("foot_r_r", 0.17), 0.07, c.get("foot_r_f", 0.0))
    def knee(hip, foot):
        mid = tuple((np.array(hip) + np.array(foot)) / 2 + F * 0.10 * s + np.array([0, 0.02, 0]))
        return mid
    hl = c.get("hand_l", (-0.42, 0.85, 0.05)); hr = c.get("hand_r", (0.42, 0.85, 0.05))
    hand_l = P(*hl); hand_r = P(*hr)
    def elbow(sh, hand, side):
        mid = (np.array(sh) + np.array(hand)) / 2
        e = mid + R * (0.16 * s * side) + np.array([0, -0.10 * s, 0]) + F * (-0.12 * s)
        return tuple(e)
    head_c = P(0, 1.70 + bob, bend * 0.34)
    return dict(hip_l=hip_l, hip_r=hip_r, sh_l=sh_l, sh_r=sh_r,
                knee_l=knee(hip_l, foot_l), knee_r=knee(hip_r, foot_r),
                foot_l=foot_l, foot_r=foot_r, hand_l=hand_l, hand_r=hand_r,
                elbow_l=elbow(sh_l, hand_l, -1), elbow_r=elbow(sh_r, hand_r, 1),
                head=head_c, hem_l=P(-0.35, 0.55 + bob, 0.02), hem_r=P(0.35, 0.55 + bob, 0.02), base=base, s=s)

def draw_face(dr, hc_px, r_px, expr, tilt_deg=0):
    x, y = hc_px; r = r_px
    def O(dx, dy): rx, ry = _rot2(dx * r, dy * r, tilt_deg); return (x + rx, y + ry)
    ink = (42, 36, 44)
    ex, ey = 0.36, -0.02
    if expr == "riso":
        for sgn in (-1, 1):
            p1, p2, p3 = O(sgn*ex - .13, ey), O(sgn*ex, ey - .14), O(sgn*ex + .13, ey)
            dr.arc([p1[0], p3[1]-r*.16, p3[0], p3[1]+r*.16], 180, 360, fill=ink, width=max(3, int(r*.07)))
        p = O(0, .28)
        dr.pieslice([p[0]-r*.34, p[1]-r*.10, p[0]+r*.34, p[1]+r*.42], 0, 180, fill=(90, 40, 44))
        dr.arc([p[0]-r*.34, p[1]-r*.22, p[0]+r*.34, p[1]+r*.30], 0, 180, fill=ink, width=max(3, int(r*.07)))
    elif expr == "surpreso":
        for sgn in (-1, 1):
            p = O(sgn*ex, ey)
            dr.ellipse([p[0]-r*.13, p[1]-r*.16, p[0]+r*.13, p[1]+r*.16], outline=ink, width=max(3, int(r*.06)))
            dr.ellipse([p[0]-r*.04, p[1]-r*.05, p[0]+r*.04, p[1]+r*.05], fill=ink)
        p = O(0, .38); dr.ellipse([p[0]-r*.16, p[1]-r*.20, p[0]+r*.16, p[1]+r*.20], outline=ink, width=max(3, int(r*.06)))
    elif expr == "medo":
        for sgn in (-1, 1):
            p = O(sgn*ex, ey)
            dr.ellipse([p[0]-r*.11, p[1]-r*.14, p[0]+r*.11, p[1]+r*.14], fill=(255,255,255), outline=ink, width=3)
            dr.ellipse([p[0]-r*.035, p[1]-r*.04, p[0]+r*.035, p[1]+r*.04], fill=ink)
        p = O(0, .40); dr.ellipse([p[0]-r*.10, p[1]-r*.13, p[0]+r*.10, p[1]+r*.13], fill=ink)
    elif expr == "tenso":
        for sgn in (-1, 1):
            p1, p2, p3 = O(sgn*ex-.13, ey+.02), O(sgn*ex, ey-.10), O(sgn*ex+.13, ey+.02)
            dr.line([p1, p2, p3], fill=ink, width=max(3, int(r*.07)))
        pts = [O(-.28 + i*.14, .38 + (0.05 if i % 2 else -0.03)) for i in range(5)]
        dr.line(pts, fill=ink, width=max(3, int(r*.06)))
    else:  # serio
        for sgn in (-1, 1):
            p1, p2 = O(sgn*ex-.13, ey), O(sgn*ex+.13, ey)
            dr.line([p1, p2], fill=ink, width=max(3, int(r*.08)))
        p1, p2 = O(-.18, .40), O(.18, .40); dr.line([p1, p2], fill=ink, width=max(3, int(r*.06)))
    # sobrancelhas conforme expressao
    brow = {"riso": .10, "surpreso": -.14, "medo": -.10, "tenso": .16, "serio": .12}.get(expr, .1)
    for sgn in (-1, 1):
        p1, p2 = O(sgn*ex-.16, ey-.30+brow), O(sgn*ex+.16, ey-.30-brow*.4)
        dr.line([p1, p2], fill=ink, width=max(2, int(r*.05)))

def draw_hat(dr, hc_px, r_px, role, tilt_deg=0):
    x, y = hc_px; r = r_px
    def O(dx, dy): rx, ry = _rot2(dx * r, dy * r, tilt_deg); return (x + rx, y + ry)
    if role == "imperador":
        # chapeu plano imperial com aba dourada e joia central
        bl, br = O(-.88, -.55), O(.88, -.55); tl, tr = O(-.62, -1.18), O(.62, -1.18)
        dr.polygon([bl, tl, tr, br], fill=(70, 44, 140))
        dr.line([O(-.88, -.58), O(.88, -.58)], fill=(240, 196, 84), width=max(3, int(r*.13)))
        dr.line([tl, tr], fill=(240, 196, 84), width=max(3, int(r*.08)))
        p = O(0, -.88); dr.ellipse([p[0]-r*.14, p[1]-r*.14, p[0]+r*.14, p[1]+r*.14], fill=(240,196,84))
    elif role == "guarda":
        tl, tm, tr = O(-.85, -.45), O(0, -1.05), O(.85, -.45)
        dr.pieslice([tl[0], tm[1], tr[0], tl[1]+r*.55], 180, 360, fill=(168, 176, 190))
        dr.line([tl, tr], fill=(240,196,84), width=max(3, int(r*.09)))
        p = O(0, -1.18); dr.line([O(0,-.95), p], fill=(200, 60, 70), width=max(3, int(r*.10)))
    else:
        tl, tr = O(-.55, -.78), O(.55, -.78)
        dr.rectangle([tl[0], tl[1]-r*.28, tr[0], tr[1]], fill=(40, 36, 48))
        p = O(0, -1.12); dr.ellipse([p[0]-r*.12, p[1]-r*.12, p[0]+r*.12, p[1]+r*.12], fill=(240,196,84))

def draw_character(img, dr, cam, c):
    J = char_points(c); s = J["s"]; robe = c.get("robe", (126, 58, 242)); robe_d = shade(robe, 0.72)
    x, z = c["pos"]
    # sombra de contacto no chao (ancoragem)
    sp = cam.project((x, 0.015, z)); ppm = cam.focal / sp[2]
    rw = 0.55 * s * ppm
    dr.ellipse([sp[0]-rw, sp[1]-rw*0.16, sp[0]+rw, sp[1]+rw*0.16], fill=(22, 16, 24))
    # pernas (pele escura sob a robe + sapatos)
    for hip, knee, foot in ((J["hip_l"], J["knee_l"], J["foot_l"]), (J["hip_r"], J["knee_r"], J["foot_r"])):
        line3(dr, cam, hip, knee, 0.13 * s, robe_d)
        line3(dr, cam, knee, foot, 0.11 * s, (238, 232, 220))
        fp = cam.project(foot)
        dr.ellipse([fp[0]-0.10*s*ppm, fp[1]-0.05*s*ppm, fp[0]+0.14*s*ppm, fp[1]+0.05*s*ppm], fill=(52, 40, 48))
    # robe: saia trapezoidal + torso
    poly3(dr, cam, [J["hem_l"], J["hem_r"], J["hip_r"], J["hip_l"]], robe_d)
    poly3(dr, cam, [J["hip_l"], J["hip_r"], J["sh_r"], J["sh_l"]], robe)
    # faixa X dourada (referencia visual do imperador)
    line3(dr, cam, J["sh_l"], J["hip_r"], 0.07 * s, (240, 196, 84))
    line3(dr, cam, J["sh_r"], J["hip_l"], 0.07 * s, (240, 196, 84))
    # cintura
    line3(dr, cam, J["hip_l"], J["hip_r"], 0.09 * s, (240, 196, 84))
    # bracos: manga robe ate o pulso + mao
    for sh, el, hand in ((J["sh_l"], J["elbow_l"], J["hand_l"]), (J["sh_r"], J["elbow_r"], J["hand_r"])):
        line3(dr, cam, sh, el, 0.15 * s, robe)
        line3(dr, cam, el, hand, 0.12 * s, robe_d)
        hp = cam.project(hand); hr = max(4, 0.085 * s * cam.focal / hp[2])
        sphere_px(dr, hp[:2], hr, (246, 242, 234))
    # cabeca branca expressiva
    hc = cam.project(J["head"]); ppm_h = cam.focal / hc[2]
    r_px = 0.215 * s * ppm_h
    sphere_px(dr, hc[:2], r_px, (246, 244, 238), hi=(255, 255, 255))
    tilt = c.get("tilt", 0.0)
    draw_face(dr, hc[:2], r_px, c.get("expr", "serio"), tilt)
    draw_hat(dr, hc[:2], r_px, c.get("role", "corte"), tilt)

# ---------- cenarios ----------
def draw_floor(dr, cam, variant="hall", t=0.0):
    tones = [(122, 102, 92), (104, 86, 80)]
    if variant == "walls": tones = [(128, 112, 96), (108, 92, 82)]
    nx, nz = 10, 9
    x0, x1, z0, z1 = -8, 8, -3.5, 9.5
    for iz in range(nz):
        za, zb = z0 + (z1-z0)*iz/nz, z0 + (z1-z0)*(iz+1)/nz
        for ix in range(nx):
            xa, xb = x0 + (x1-x0)*ix/nx, x0 + (x1-x0)*(ix+1)/nx
            col = tones[(ix + iz) % 2]
            poly3(dr, cam, [(xa, 0, za), (xb, 0, za), (xb, 0, zb), (xa, 0, zb)], col)
    if variant in ("hall", "pit", "close"):
        # tapete central vermelho com borda dourada
        poly3(dr, cam, [(-1.25, 0.015, -3), (1.25, 0.015, -3), (1.25, 0.015, 8.6), (-1.25, 0.015, 8.6)], (146, 44, 52))
        for sx in (-1.02, 1.02):
            line3(dr, cam, (sx, 0.03, -3), (sx, 0.03, 8.6), 0.05, (220, 170, 80))

def arch_pts(cx, base_y, w, h, z):
    spring = base_y + h - w/2
    pts = [(cx - w/2, base_y, z), (cx + w/2, base_y, z), (cx + w/2, spring, z)]
    for k in range(1, 9):
        a = math.pi * (k / 9)
        pts.append((cx + math.cos(a) * w/2, spring + math.sin(a) * w/2, z))
    pts.append((cx - w/2, spring, z))
    return pts

def window_glow(dr, cam, cx, base_y, w, h, z):
    poly3(dr, cam, arch_pts(cx, base_y, w * 1.22, h * 1.10, z), (84, 62, 56))
    poly3(dr, cam, arch_pts(cx, base_y, w, h, z), (255, 196, 104))
    line3(dr, cam, (cx, base_y, z), (cx, base_y + h * 0.95, z), 0.05, (70, 50, 44))
    line3(dr, cam, (cx - w/2, base_y + h * 0.4, z), (cx + w/2, base_y + h * 0.4, z), 0.05, (70, 50, 44))

def draw_hall(dr, cam, t):
    # parede do fundo + janelas
    box3(dr, cam, (0, 3.1, 8.4), (15, 6.4, 0.5), (146, 122, 106))
    for wx in (-4.6, -1.8, 1.8, 4.6):
        window_glow(dr, cam, wx, 1.7, 1.15, 2.5, 8.1)
    # cortinados vermelhos
    for sx in (-3.2, 3.2):
        box3(dr, cam, (sx, 3.0, 7.9), (1.05, 4.6, 0.35), (158, 40, 52))
        box3(dr, cam, (sx, 5.35, 7.9), (1.3, 0.28, 0.4), (220, 170, 80))
    # trono ao fundo
    box3(dr, cam, (0, 1.05, 7.3), (1.6, 2.1, 0.6), (150, 44, 56))
    box3(dr, cam, (0, 0.5, 6.7), (1.4, 0.85, 1.0), (70, 44, 140))
    box3(dr, cam, (0, 2.25, 7.35), (1.85, 0.34, 0.7), (226, 176, 84))
    tp = cam.project((0, 2.25, 7.0))
    dr.polygon([(tp[0], tp[1]-16), (tp[0]+11, tp[1]), (tp[0], tp[1]+16), (tp[0]-11, tp[1])], fill=(240, 200, 90))
    # colunas (duas profundidades = camada de palco)
    for (cx, cz) in ((-4.6, 4.2), (4.6, 4.2), (-2.6, 6.4), (2.6, 6.4)):
        box3(dr, cam, (cx, 2.9, cz), (0.72, 5.8, 0.72), (172, 150, 132))
        box3(dr, cam, (cx, 5.45, cz), (0.88, 0.34, 0.88), (220, 170, 80))
        box3(dr, cam, (cx, 0.35, cz), (1.0, 0.7, 1.0), (150, 128, 112))
    # estandartes roxos laterais
    for sx in (-5.6, 5.6):
        box3(dr, cam, (sx, 3.2, 6.0), (0.95, 3.2, 0.18), (110, 56, 190))
        bp = cam.project((sx, 3.2, 5.85))
        dr.polygon([(bp[0], bp[1]-34), (bp[0]+22, bp[1]), (bp[0], bp[1]+34), (bp[0]-22, bp[1])], outline=(240,196,84))

def draw_chandelier(img, dr, cam, pos, t):
    x, y, z = pos
    line3(dr, cam, (x, y + 2.2, z), (x, y + 0.25, z), 0.05, (60, 48, 52))
    ppm, pc = cam.px_per_m((x, y, z)); rr = 0.85 * ppm
    dr.ellipse([pc[0]-rr, pc[1]-rr*0.30, pc[0]+rr, pc[1]+rr*0.30], outline=(220,170,80), width=5)
    for i in range(8):
        a = i / 8 * math.pi * 2
        p = (x + math.cos(a) * 0.85, y + 0.14, z + math.sin(a) * 0.85)
        sp = cam.project(p)
        paste_sprite(img, GLOW, sp[:2], 0.16 * ppm)
        dr.rectangle([sp[0]-4, sp[1]-16, sp[0]+4, sp[1]+2], fill=(246, 238, 220))   # vela
        dr.ellipse([sp[0]-5, sp[1]-27, sp[0]+5, sp[1]-14], fill=(255, 214, 120))     # chama
    for dx in (-0.35, 0.0, 0.35):  # cristais pendurados
        cp2 = cam.project((x + dx, y - 0.42, z))
        dr.polygon([(cp2[0]-9, cp2[1]-12), (cp2[0]+9, cp2[1]-12), (cp2[0], cp2[1]+16)], fill=(196, 220, 255))

def draw_walls(dr, cam, t):
    # muralha com ameias + torres (z=8) e torres distantes
    box3(dr, cam, (0, 1.9, 8.2), (16, 3.9, 0.8), (138, 118, 104))
    for i in range(13):
        box3(dr, cam, (-7.2 + i * 1.2, 4.15, 8.2), (0.62, 0.55, 0.8), (150, 128, 112))
    for sx in (-6.4, 6.4):
        box3(dr, cam, (sx, 2.9, 8.2), (2.0, 5.9, 1.2), (150, 128, 112))
        box3(dr, cam, (sx, 6.0, 8.2), (2.4, 0.5, 1.4), (110, 88, 96))
    # portao escuro central
    poly3(dr, cam, [(-1.5, 0, 7.7), (1.5, 0, 7.7), (1.5, 2.6, 7.7), (0, 3.3, 7.7), (-1.5, 2.6, 7.7)], (52, 40, 52))
    for gx in (-1.0, -0.5, 0, 0.5, 1.0):
        line3(dr, cam, (gx, 0.1, 7.65), (gx, 2.7, 7.65), 0.05, (120, 104, 96))
    # sol poente atras da muralha (circulo screen-space na projecao)
    sp = cam.project((3.2, 5.4, 16)); rr = cam.focal * 0.7 / sp[2]
    dr.ellipse([sp[0]-rr, sp[1]-rr, sp[0]+rr, sp[1]+rr], fill=(255, 196, 110))
    # bandeiras vermelhas nas torres
    for sx in (-6.4, 6.4):
        line3(dr, cam, (sx, 6.2, 8.2), (sx, 7.1, 8.2), 0.05, (60, 48, 52))
        p1 = cam.project((sx, 7.05, 8.2)); p2 = cam.project((sx + 0.8, 6.85, 8.2))
        dr.polygon([p1[:2], p2[:2], (p1[0], p1[1] + 26)], fill=(190, 52, 62))

def draw_pit(img, dr, cam, t, cx=0.85):
    poly3(dr, cam, [(cx-1.7, 0.02, 2.1), (cx+1.7, 0.02, 2.1), (cx+1.7, 0.02, 4.3), (cx-1.7, 0.02, 4.3)], (26, 18, 20))
    flick = 0.82 + 0.18 * math.sin(t * 9.0) * math.sin(t * 5.3)
    poly3(dr, cam, [(cx-1.45, 0.04, 2.35), (cx+1.45, 0.04, 2.35), (cx+1.45, 0.04, 4.05), (cx-1.45, 0.04, 4.05)],
          tuple(int(v * flick) for v in (232, 104, 34)))
    for i, fx in enumerate((cx-1.3, cx-0.65, cx, cx+0.65, cx+1.3)):
        hgt = 0.55 + 0.22 * math.sin(t * 7 + i * 1.7)
        for zz in (2.5, 3.9):
            b1 = cam.project((fx - 0.16, 0.05, zz)); b2 = cam.project((fx + 0.16, 0.05, zz))
            tp = cam.project((fx + 0.05 * math.sin(t * 6 + i), hgt, zz))
            dr.polygon([b1[:2], b2[:2], tp[:2]], fill=(250, 150, 52))
            dr.polygon([((b1[0]+b2[0])/2 - 6, b1[1]), ((b1[0]+b2[0])/2 + 6, b2[1]), tp[:2]], fill=(255, 214, 120))
    paste_sprite(img, GLOW, cam.project((cx, 0.4, 3.2))[:2], 320)

def draw_foreground(dr, cam):
    box3(dr, cam, (-5.4, 3.2, -2.2), (1.6, 7.5, 1.6), (40, 32, 48))
    box3(dr, cam, (5.4, 3.2, -2.2), (1.6, 7.5, 1.6), (40, 32, 48))

def draw_dust(dr, cam, t, seed=7):
    rng = np.random.default_rng(seed)
    for i in range(42):
        x, y, z = rng.uniform(-4.5, 4.5), rng.uniform(0.4, 5.2), rng.uniform(-1, 7)
        x += 0.15 * math.sin(t * 0.7 + i); y += 0.10 * math.sin(t * 0.5 + i * 1.3)
        sp = cam.project((x, y, z))
        if 0 < sp[0] < W and 0 < sp[1] < H:
            dr.ellipse([sp[0]-2, sp[1]-2, sp[0]+2, sp[1]+2], fill=(232, 214, 180))

CAPTIONS = [
    "Ele pôs a bola na boca do 13º dragão.",
    "O vaso valia mais que o palácio inteiro, dizem.",
    "Se caísse, oito dragões jogavam o vaso no fogo.",
    "O exército podia correr. Não salvava nada.",
    "Mas aos onze minutos... a bola caiu. E nada aconteceu.",
    "Silêncio. A corte inteira riu, riu, riu.",
    "Então jogaram o vaso para fora das muralhas.",
    "E ele pôs a bola na boca do dragão outra vez.",
]
KEYWORDS = ["13º", "fogo.", "onze minutos", "nada aconteceu.", "riu, riu, riu.", "outra vez."]

def wrap_text(dr, text, fnt, max_w):
    words = text.split(); lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if dr.textlength(trial, font=fnt) <= max_w: cur = trial
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def draw_captions(img, dr, t_global, caption_idx, flash=0.0):
    # faixa segura: centro x=470 (largura util 1080-140), topo>=150, base<=1600
    text = CAPTIONS[int(caption_idx) % len(CAPTIONS)]
    fnt = font(46); big = False
    pad_x, pad_y = 34, 22
    lines = wrap_text(dr, text, fnt, 640)
    lh = 58
    bw = 720; bx = 110; bh = len(lines) * lh + pad_y * 2
    by = 1420 - bh // 2
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle([bx, by, bx + bw, by + bh], radius=26, fill=(16, 12, 22, 168))
    img.alpha_composite(overlay)
    dr = ImageDraw.Draw(img)
    y = by + pad_y
    for ln in lines:
        tw = dr.textlength(ln, font=fnt)
        x = bx + (bw - tw) / 2
        dr.text((x + 3, y + 3), ln, font=fnt, fill=(20, 14, 8))
        dr.text((x, y), ln, font=fnt, fill=(255, 248, 230))
        y += lh
    # titulo pequeno (abaixo do topo 150px)
    f2 = font(30)
    dr.text((112, 172), "O VASO DO IMPERADOR", font=f2, fill=(255, 232, 170), stroke_width=2, stroke_fill=(30, 20, 30))
    # barra de progresso (acima da base de 320px -> y<1600)
    frac = clamp(t_global / 24.0, 0, 1)
    dr.rounded_rectangle([110, 1568, 830, 1584], radius=8, fill=(24, 18, 30))
    dr.rounded_rectangle([110, 1568, 110 + 720 * frac, 1584], radius=8, fill=(240, 196, 84))

def render_state(state, t_local, t_global):
    cam = Cam(state["camera_pos"], state["camera_look"], state.get("fov", 42))
    variant = state.get("variant", "hall")
    img = GRADIENTS[variant].copy().convert("RGBA")
    dr = ImageDraw.Draw(img)
    # fundo
    if variant == "walls":
        draw_walls(dr, cam, t_local)
    else:
        draw_hall(dr, cam, t_local)
    draw_floor(dr, cam, variant, t_local)
    if variant == "pit":
        draw_pit(img, dr, cam, t_local); dr = ImageDraw.Draw(img)
    if variant != "walls":
        for cp in state.get("chandeliers", [(-1.7, 3.45, 4.2), (1.7, 3.45, 4.2)]):
            draw_chandelier(img, dr, cam, cp, t_local); dr = ImageDraw.Draw(img)
    draw_dust(dr, cam, t_local)
    # caixas genericas declaradas pela cena (pedestais, suportes)
    for b in state.get("boxes", []):
        box3(dr, cam, b["center"], b["size"], b["color"], b.get("yaw", 0))
    if state.get("chains"):
        for (p1, p2) in state["chains"]:
            line3(dr, cam, p1, p2, 0.045, (74, 60, 66))
    # props atras dos personagens ja desenhados pelas proprias funcoes (jarro tem sombra propria)
    if "jar" in state and state["jar"]:
        j = state["jar"]
        draw_jar(img, dr, cam, j["base"], j.get("height", 2.4), j.get("radius", 0.65),
                 j.get("dragons", 13), t_local, j.get("tilt", 0.0))
        dr = ImageDraw.Draw(img)
    if "ball" in state and state["ball"]:
        b = state["ball"]; draw_ball(img, dr, cam, b["pos"], b.get("r", 0.16), b.get("glow", 0.0)); dr = ImageDraw.Draw(img)
    # personagens ordenados por profundidade (fundo primeiro)
    chars = sorted(state.get("characters", []), key=lambda c: cam.project((c["pos"][0], 1, c["pos"][1]))[2], reverse=True)
    for c in chars:
        draw_character(img, dr, cam, c)
    if state.get("foreground", True):
        draw_foreground(dr, cam)
    # extras de cena (raios, flash, texto-gancho)
    if state.get("flash", 0.0) > 0:
        ov = Image.new("RGBA", (W, H), (255, 246, 220, int(255 * clamp(state["flash"], 0, 1))))
        img.alpha_composite(ov)
    img.alpha_composite(VIGNETTE)
    dr = ImageDraw.Draw(img)
    if state.get("hook_text"):
        fnt = font(92); txt = state["hook_text"]
        tw = dr.textlength(txt, font=fnt); x = (W - 140 - tw) / 2 + 0
        dr.text((x + 3, 293), txt, font=fnt, fill=(24, 16, 10))
        dr.text((x, 290), txt, font=fnt, fill=(255, 214, 92))
    draw_captions(img, dr, t_global, state.get("caption_idx", int(t_global // 3)))
    return img.convert("RGB")
