"""Mototaxi na chuva — 90s vertical storytelling video (skill: tiktok-3d-sem-desistir).

Everything animated is a pure function of t. Segments follow the technical
storyboard (decupagem): hard cuts per segment, rainy night street set,
flat-shaded low-poly characters/props, segment-controlled camera.
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import geometry as G
import renderer as R
import scene as S
from scene import Node, mesh, placed, scaled, shifted

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

SEGMENTS = [0, 5, 14, 23, 31, 38, 48, 58, 68, 77, 85, 90]
SCRIPT_LINES = [
    "Se você pega um mototáxi na chuva, aceita qualquer capacete.",
    "O ônibus atrasou. A bateria tá em dois por cento. Você só quer chegar.",
    "Encaixa o capacete. Viseira riscada, espuma molhada, o mundo vira um túnel.",
    "A moto sai costurando. Você se segura na cintura. Ninguém fala nada.",
    "Aí o intercomunicador estala. E ele começa a falar excremento.",
    "Ele grita: “Minha avó morreu.” Você manda: “Graças a Deus.”",
    "Ele trava. “Ela me criou.” “Acontece.” Agora já foi. Corrigir vira briga.",
    "Curva escura: “Vou te furar ali no mato.” Resposta automática: “Por favor, obrigado.”",
    "Ele encosta, puxa uma pá. Você desce e ajuda a cavar pra não criar climão.",
    "Ele chora: “Ninguém me ouviu assim.” Leva pro velório. Você fala de capacete no caixão.",
    "A igreja grita: “Graças a Deus!” Cinco estrelas. Se você pega um mototáxi…",
]
NARRATION_STARTS = [0.0, 14.0, 23.0, 31.0, 38.0, 48.0, 58.0, 68.0, 77.0, 85.0]


def seg_of(t):
    for i in range(len(SEGMENTS) - 1):
        if SEGMENTS[i] <= t < SEGMENTS[i + 1]:
            return i
    return len(SEGMENTS) - 2


def seg_local(t):
    i = seg_of(t)
    return t - SEGMENTS[i], SEGMENTS[i + 1] - SEGMENTS[i]


# ------------------------------------------------------------------ textures --
def make_phone_texture():
    w, h = 256, 512
    img = Image.new("RGB", (w, h), (16, 20, 30))
    d = ImageDraw.Draw(img)
    for y in range(h):
        c = int(16 + 26 * (1 - y / h))
        d.line([(0, y), (w, y)], fill=(c - 4, c, c + 12))
    f_big = ImageFont.truetype(FONT, 92)
    f_sm = ImageFont.truetype(FONT, 30)
    d.text((w / 2, 128), "2%", font=f_big, fill=(255, 70, 60), anchor="mm")
    # battery outline with red sliver
    x0, y0, x1, y1 = 58, 250, 198, 300
    d.rectangle([x0, y0, x1, y1], outline=(255, 90, 80), width=6)
    d.rectangle([x1, y0 + 14, x1 + 14, y1 - 14], fill=(255, 90, 80))
    d.rectangle([x0 + 8, y0 + 8, x0 + 8 + int((x1 - x0 - 16) * 0.02), y1 - 8], fill=(255, 50, 45))
    d.text((w / 2, 356), "bateria fraca", font=f_sm, fill=(255, 120, 110), anchor="mm")
    d.text((w / 2, 452), "desligando…", font=f_sm, fill=(170, 180, 200), anchor="mm")
    arr = np.asarray(img).astype(np.float32) / 255.0
    arr = arr[::-1, :].copy()  # box +Z face UVs: v flipped, u mirrored -> flip v only via texture rows
    return R.Texture(R.srgb_to_linear(arr * 255))


def make_scratch_overlay(w=1080, h=1920):
    """RGBA vignette+tunnel overlay with visor scratches (alpha key 'A'*scale)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    cx, cy = w * 0.5, h * 0.46
    dist = np.sqrt(((xx - cx) / (w * 0.52)) ** 2 + ((yy - cy) / (h * 0.52)) ** 2)
    a = np.clip((dist - 0.55) * 1.9, 0, 1) ** 1.6 * 0.96
    srng = np.random.default_rng(9)
    for _ in range(46):
        x0s, y0s = srng.uniform(0, w), srng.uniform(0, h)
        ang = srng.uniform(0, np.pi); ln = max(4, int(srng.uniform(30, 240) * w / 1080))
        xs = (x0s + np.arange(ln) * np.cos(ang)).astype(int)
        ys = (y0s + np.arange(ln) * np.sin(ang)).astype(int)
        ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
        a[ys[ok], xs[ok]] = np.minimum(1.0, a[ys[ok], xs[ok]] + 0.5)
    img = np.zeros((h, w, 4), np.float32)
    img[..., 3] = np.clip(a, 0, 1)
    tex = R.Texture(img)
    return tex


# ------------------------------------------------------------------ materials --
def build_materials():
    glow_tex = S.make_glow_texture()
    phone_tex = make_phone_texture()
    M = {}

    def FM(name, **kw):
        kw.setdefault('flat', True)
        M[name] = R.Material(**kw)

    # big ground surfaces: per-pixel (smooth shadow contact)
    M['asphalt'] = R.Material(color=(44, 52, 68), roughness=1.0)
    M['sidewalk'] = R.Material(color=(76, 84, 102), roughness=0.95)
    M['dirt_ground'] = R.Material(color=(58, 42, 28), roughness=1.0)
    M['floor_wood'] = R.Material(color=(54, 40, 28), roughness=1.0)
    # flat world
    FM('b1', color=(56, 64, 86), roughness=0.95)
    FM('b2', color=(72, 56, 60), roughness=0.95)
    FM('b3', color=(46, 60, 72), roughness=0.95)
    FM('b4', color=(64, 52, 42), roughness=0.95)
    FM('win_warm', color=(60, 44, 26), emissive=(255, 186, 104), emissive_intensity=1.25, roughness=0.6)
    FM('win_cool', color=(30, 40, 54), emissive=(150, 198, 255), emissive_intensity=0.9, roughness=0.6)
    FM('win_dark', color=(22, 28, 40), roughness=0.7)
    FM('lamp_post', color=(38, 42, 50), roughness=0.5, metalness=0.4)
    FM('lamp_bulb', color=(255, 196, 110), emissive=(255, 176, 84), emissive_intensity=2.2, roughness=0.4)
    FM('marking', color=(214, 196, 130), emissive=(190, 170, 105), emissive_intensity=0.25, roughness=0.9)
    FM('puddle', color=(26, 38, 58), roughness=0.55, metalness=0.05)
    FM('car_red', color=(146, 40, 44), roughness=0.42, metalness=0.2)
    FM('car_blue', color=(42, 80, 136), roughness=0.42, metalness=0.2)
    FM('car_grey', color=(118, 126, 138), roughness=0.5, metalness=0.25)
    FM('car_white', color=(196, 200, 206), roughness=0.45, metalness=0.15)
    FM('car_green', color=(36, 96, 84), roughness=0.45, metalness=0.2)
    FM('glass', color=(16, 24, 36), roughness=0.2, metalness=0.3)
    FM('tire', color=(14, 14, 18), roughness=0.95)
    FM('headlight', color=(255, 242, 205), emissive=(255, 236, 190), emissive_intensity=2.4, roughness=0.3)
    FM('taillight', color=(160, 30, 36), emissive=(240, 40, 48), emissive_intensity=1.8, roughness=0.3)
    FM('moto_body', color=(186, 44, 52), roughness=0.35, metalness=0.25)
    FM('moto_black', color=(20, 22, 28), roughness=0.7)
    FM('chrome', color=(176, 186, 198), roughness=0.28, metalness=0.8)
    FM('seat', color=(28, 24, 26), roughness=0.9)
    FM('beam', color=(255, 230, 170), alpha=0.07, transparent=True, additive=True, double_sided=True, roughness=1.0)
    FM('rain', color=(190, 214, 240), alpha=0.40, transparent=True, additive=True, double_sided=True, roughness=1.0)
    FM('windline', color=(200, 220, 245), alpha=0.22, transparent=True, additive=True, double_sided=True, roughness=1.0)
    FM('skin', color=(232, 184, 150), roughness=0.65)
    FM('skin2', color=(158, 108, 78), roughness=0.65)
    FM('skin3', color=(120, 80, 58), roughness=0.65)
    FM('hair', color=(48, 34, 22), roughness=0.95)
    FM('jacket_driver', color=(242, 138, 38), roughness=0.7)
    FM('vest', color=(206, 230, 110), emissive=(170, 210, 90), emissive_intensity=0.35, roughness=0.6)
    FM('shirt_pass', color=(64, 104, 172), roughness=0.8)
    FM('pants', color=(42, 46, 60), roughness=0.9)
    FM('shoe', color=(26, 26, 32), roughness=0.8)
    FM('helmet_white', color=(238, 238, 242), roughness=0.42, metalness=0.1)
    FM('helmet_red', color=(196, 48, 58), roughness=0.42, metalness=0.1)
    FM('visor_dark', color=(18, 26, 36), roughness=0.22, metalness=0.25)
    FM('intercom', color=(28, 28, 34), roughness=0.5)
    FM('intercom_dot', color=(90, 230, 255), emissive=(90, 230, 255), emissive_intensity=2.0, roughness=0.4)
    FM('phone_body', color=(22, 24, 30), roughness=0.35, metalness=0.3)
    M['phone_screen'] = R.Material(color=(255, 255, 255), map=phone_tex, emissive=(255, 255, 255),
                                   emissive_intensity=1.25, emissive_map=phone_tex, roughness=0.4)
    FM('dirt_road', color=(88, 66, 44), roughness=1.0)
    FM('tree_dark', color=(24, 42, 32), roughness=1.0)
    FM('tree_dark2', color=(30, 52, 36), roughness=1.0)
    FM('trunk', color=(66, 48, 34), roughness=1.0)
    FM('mud', color=(82, 58, 38), roughness=1.0)
    FM('shovel_wood', color=(140, 100, 60), roughness=0.9)
    FM('shovel_metal', color=(150, 156, 166), roughness=0.4, metalness=0.6)
    FM('chapel_wall', color=(78, 64, 52), roughness=1.0)
    FM('coffin', color=(70, 46, 32), roughness=0.8)
    FM('coffin_lid', color=(86, 56, 38), roughness=0.8)
    FM('candle', color=(232, 218, 188), roughness=0.6)
    FM('mourner', color=(38, 34, 40), roughness=1.0)
    FM('mourner2', color=(52, 46, 50), roughness=1.0)
    FM('stage_teal', color=(16, 50, 56), roughness=1.0)
    FM('stage_purple', color=(42, 28, 60), roughness=1.0)
    FM('divider', color=(90, 230, 255), emissive=(90, 230, 255), emissive_intensity=1.5, roughness=0.4)
    FM('tear', color=(140, 200, 255), emissive=(90, 160, 255), emissive_intensity=0.5, roughness=0.3)
    FM('eye_white', color=(245, 245, 245), roughness=0.35)
    FM('pupil', color=(14, 14, 18), roughness=0.4)
    FM('mouth_dark', color=(52, 26, 30), roughness=0.7)
    FM('church_wall', color=(44, 38, 50), roughness=1.0)
    FM('church_win', color=(120, 84, 44), emissive=(255, 202, 130), emissive_intensity=0.75, roughness=0.7)
    FM('ring_cyan', color=(90, 220, 255), emissive=(90, 220, 255), emissive_intensity=1.6,
       transparent=True, alpha=0.7, additive=True, double_sided=True, roughness=1.0)
    # glow sprites (textured, not flat path)
    M['glow_warm'] = R.Material(color=(255, 196, 110), map=glow_tex, alpha_map=glow_tex, alpha=0.55,
                                emissive=(255, 180, 90), emissive_intensity=1.3, transparent=True,
                                additive=True, double_sided=True, roughness=1.0)
    M['glow_cool'] = R.Material(color=(170, 210, 255), map=glow_tex, alpha_map=glow_tex, alpha=0.5,
                                emissive=(140, 190, 255), emissive_intensity=1.1, transparent=True,
                                additive=True, double_sided=True, roughness=1.0)
    M['glow_cyan'] = R.Material(color=(120, 230, 255), map=glow_tex, alpha_map=glow_tex, alpha=0.6,
                                emissive=(80, 210, 255), emissive_intensity=1.5, transparent=True,
                                additive=True, double_sided=True, roughness=1.0)
    M['flame'] = R.Material(color=(255, 196, 110), map=glow_tex, alpha_map=glow_tex, alpha=0.85,
                            emissive=(255, 170, 70), emissive_intensity=2.2, transparent=True,
                            additive=True, double_sided=True, roughness=1.0)
    M['headlight_glow'] = R.Material(color=(255, 238, 190), map=glow_tex, alpha_map=glow_tex, alpha=0.5,
                                    emissive=(255, 230, 170), emissive_intensity=1.6, transparent=True,
                                    additive=True, double_sided=True, roughness=1.0)
    return M


# ------------------------------------------------------------------ builders --
def make_person(M, skin='skin', shirt='shirt_pass', pants='pants', helmet=None, hair=True, stripe=None):
    """Stylized low-poly person facing +Z, feet at root y=0. Returns node dict."""
    N = {}
    root = Node(scale=(0.92, 0.92, 0.92))
    hips = root.add(Node(pos=(0, 0.98, 0)))
    N['root'] = root; N['hips'] = hips
    torso_g = G.merge([placed(G.cylinder(0.30, 0.235, 0.66, 10), (0, 0.30, 0), (0, 0, 0), (1.08, 1, 0.78)),
                       shifted(scaled(G.sphere(0.30, 12, 9), (1.08, 0.62, 0.78)), (0, 0.60, 0))])
    hips.add(Node(mesh(torso_g, M[shirt])))
    neck = hips.add(Node(pos=(0, 0.70, 0)))
    head = neck.add(Node(pos=(0, 0.05, 0)))
    N['head'] = head; N['neck'] = neck
    head_g = shifted(scaled(G.sphere(0.21, 14, 11), (0.95, 1.05, 1.0)), (0, 0.16, 0))
    if helmet:
        # helmet replaces visible head mostly; skin sphere still inside for chin
        head.add(Node(mesh(head_g, M[skin])))
        helm_g = shifted(scaled(G.sphere(0.245, 14, 11), (1.0, 1.02, 1.08)), (0, 0.20, -0.015))
        head.add(Node(mesh(helm_g, M[helmet])))
        visor_g = shifted(scaled(G.sphere(0.205, 14, 10), (0.94, 0.62, 0.62)), (0, 0.165, 0.165))
        head.add(Node(mesh(visor_g, M['visor_dark'])))
        ic_g = shifted(G.box(0.07, 0.10, 0.05), (0.235, 0.20, 0.03))
        head.add(Node(mesh(ic_g, M['intercom'])))
        dot_g = shifted(G.sphere(0.022, 8, 6), (0.275, 0.225, 0.03))
        head.add(Node(mesh(dot_g, M['intercom_dot'])))
        if stripe:
            st_g = shifted(G.box(0.09, 0.03, 0.38), (0, 0.432, -0.01))
            head.add(Node(mesh(st_g, M[stripe])))
    else:
        head.add(Node(mesh(head_g, M[skin])))
        if hair:
            hair_g = shifted(scaled(G.sphere(0.215, 12, 9), (1.0, 0.82, 1.02)), (0, 0.225, -0.015))
            head.add(Node(mesh(hair_g, M['hair'])))
        for sgn in (+1, -1):
            eye_w = shifted(G.sphere(0.032, 8, 6), (sgn * 0.075, 0.185, 0.185))
            head.add(Node(mesh(eye_w, M['eye_white'])))
            pup = shifted(G.sphere(0.016, 8, 6), (sgn * 0.075, 0.185, 0.21))
            head.add(Node(mesh(pup, M['pupil'])))
            brow_g = shifted(G.box(0.075, 0.018, 0.02), (sgn * 0.08, 0.245, 0.19))
            head.add(Node(mesh(brow_g, M['hair'])))
        mouth_g = shifted(scaled(G.sphere(0.032, 10, 8), (1.25, 0.75, 0.5)), (0, 0.075, 0.195))
        mnode = head.add(Node(mesh(mouth_g, M['mouth_dark'])))
        N['mouth'] = mnode
        for sgn in (+1, -1):
            cheek_g = shifted(scaled(G.sphere(0.04, 8, 6), (1.1, 0.6, 0.35)), (sgn * 0.125, 0.115, 0.16))
            head.add(Node(mesh(cheek_g, M['skin'])))

    def make_arm(side):
        sh = hips.add(Node(pos=(side * 0.31, 0.60, 0)))
        up_g = shifted(G.cylinder(0.055, 0.062, 0.32, 9), (0, -0.16, 0))
        sh.add(Node(mesh(up_g, M[shirt])))
        sh.add(Node(mesh(G.sphere(0.075, 10, 8), M[shirt])))
        el = sh.add(Node(pos=(0, -0.32, 0)))
        fo_g = shifted(G.cylinder(0.045, 0.052, 0.30, 9), (0, -0.15, 0))
        el.add(Node(mesh(fo_g, M[shirt])))
        hand_g = shifted(G.sphere(0.062, 10, 8), (0, -0.33, 0))
        el.add(Node(mesh(hand_g, M[skin])))
        return sh, el

    N['shR'], N['elR'] = make_arm(+1)
    N['shL'], N['elL'] = make_arm(-1)

    def make_leg(side):
        hip = hips.add(Node(pos=(side * 0.14, -0.03, 0)))
        th_g = shifted(G.cylinder(0.072, 0.082, 0.44, 9), (0, -0.22, 0))
        hip.add(Node(mesh(th_g, M[pants])))
        knee = hip.add(Node(pos=(0, -0.44, 0)))
        sn_g = shifted(G.cylinder(0.055, 0.065, 0.42, 9), (0, -0.21, 0))
        knee.add(Node(mesh(sn_g, M[pants])))
        foot_g = shifted(G.box(0.10, 0.07, 0.25), (0, -0.44, 0.05))
        knee.add(Node(mesh(foot_g, M['shoe'])))
        return hip, knee

    N['hipR'], N['kneeR'] = make_leg(+1)
    N['hipL'], N['kneeL'] = make_leg(-1)
    return N


def make_wheel(M, r=0.27):
    node = Node()
    tire_g = placed(G.torus(r, 0.055, 18, 8), (0, 0, 0), (0, np.pi / 2, 0))
    node.add(Node(mesh(tire_g, M['tire'])))
    hub_g = placed(G.cylinder(0.07, 0.07, 0.09, 10), (0, 0, 0), (0, 0, np.pi / 2))
    node.add(Node(mesh(hub_g, M['chrome'])))
    for k in range(3):
        sp_g = placed(G.box(0.035, r * 1.9, 0.035), (0, 0, 0), (k * np.pi / 3, 0, 0))
        node.add(Node(mesh(sp_g, M['chrome'])))
    return node


def make_moto(M):
    """Motorcycle facing +Z local. Returns (rig Node, wheels dict)."""
    rig = Node()
    W = {}
    tank_g = shifted(scaled(G.sphere(0.5, 14, 10), (0.42, 0.34, 0.62)), (0, 0.80, 0.16))
    rig.add(Node(mesh(tank_g, M['moto_body'])))
    seat_g = shifted(G.box(0.30, 0.11, 0.58), (0, 0.84, -0.30))
    rig.add(Node(mesh(seat_g, M['seat'])))
    frame_g = shifted(G.box(0.22, 0.34, 1.15), (0, 0.52, -0.02))
    rig.add(Node(mesh(frame_g, M['moto_black'])))
    eng_g = shifted(G.box(0.36, 0.34, 0.42), (0, 0.36, 0.06))
    rig.add(Node(mesh(eng_g, M['chrome'])))
    exhaust_g = placed(G.cylinder(0.045, 0.055, 0.85, 10), (0.17, 0.30, -0.25), (np.pi / 2 - 0.12, 0, 0))
    rig.add(Node(mesh(exhaust_g, M['chrome'])))
    fork_g = placed(G.cylinder(0.032, 0.038, 0.95, 8), (0, 0.72, 0.64), (0.42, 0, 0))
    rig.add(Node(mesh(fork_g, M['chrome'])))
    bar_g = placed(G.cylinder(0.028, 0.028, 0.62, 8), (0, 1.04, 0.44), (0, 0, np.pi / 2))
    rig.add(Node(mesh(bar_g, M['chrome'])))
    for sgn in (+1, -1):
        mir_g = placed(G.cylinder(0.02, 0.02, 0.30, 6), (sgn * 0.30, 1.16, 0.44), (0, 0, sgn * 0.5))
        rig.add(Node(mesh(mir_g, M['chrome'])))
        mir2_g = shifted(scaled(G.sphere(0.055, 8, 6), (1.3, 0.9, 0.35)), (sgn * 0.37, 1.28, 0.42))
        rig.add(Node(mesh(mir2_g, M['glass'])))
        grip_g = placed(G.cylinder(0.04, 0.04, 0.14, 8), (sgn * 0.28, 1.04, 0.44), (0, 0, np.pi / 2))
        rig.add(Node(mesh(grip_g, M['moto_black'])))
    fw = make_wheel(M, 0.27); fw.pos = [0, 0.27, 0.76]; rig.add(fw); W['front'] = fw
    rw = make_wheel(M, 0.28); rw.pos = [0, 0.28, -0.72]; rig.add(rw); W['rear'] = rw
    fender_g = placed(G.torus(0.335, 0.045, 14, 6, arc=np.pi * 0.75), (0, 0.27, 0.76), (0, np.pi / 2, 0))
    fender_g = placed(fender_g, (0, 0, 0), (0, 0, 0.35))
    rig.add(Node(mesh(fender_g, M['moto_body'])))
    light_g = shifted(G.sphere(0.095, 12, 9), (0, 0.94, 0.56))
    rig.add(Node(mesh(light_g, M['headlight'])))
    tail_g = shifted(G.box(0.13, 0.09, 0.05), (0, 0.76, -0.62))
    rig.add(Node(mesh(tail_g, M['taillight'])))
    # headlight beam cone (transparent additive, points +Z slightly down)
    beam_g = placed(G.cylinder(0.5, 0.06, 2.4, 12, capped=False), (0, 0.78, 1.65), (np.pi / 2 + 0.10, 0, 0))
    beam = Node(mesh(beam_g, M['beam'], cast=False))
    rig.add(beam)
    return rig, W


def make_car(M, body_mat):
    car = Node()
    body_g = shifted(G.box(1.72, 0.55, 4.3), (0, 0.58, 0))
    car.add(Node(mesh(body_g, M[body_mat])))
    cabin_g = shifted(G.box(1.56, 0.52, 2.1), (0, 1.08, -0.25))
    car.add(Node(mesh(cabin_g, M['glass'])))
    for sx in (+1, -1):
        for sz in (+1, -1):
            wg = placed(G.cylinder(0.32, 0.32, 0.22, 12), (sx * 0.80, 0.32, sz * 1.45), (0, 0, np.pi / 2))
            car.add(Node(mesh(wg, M['tire'])))
        hl_g = shifted(G.sphere(0.11, 8, 6), (sx * 0.58, 0.62, 2.16))
        car.add(Node(mesh(hl_g, M['headlight'])))
        tl_g = shifted(G.box(0.30, 0.12, 0.05), (sx * 0.58, 0.66, -2.16))
        car.add(Node(mesh(tl_g, M['taillight'])))
    return car


def seated_pose(P, lean=0.12):
    P['hips'].pos = [0, 0.62, -0.05]
    P['hips'].rot = [lean, 0, 0]
    for hip in ('hipR', 'hipL'):
        P[hip].rot = [-1.35, 0, 0.08 if hip == 'hipR' else -0.08]
    for knee in ('kneeR', 'kneeL'):
        P[knee].rot = [1.30, 0, 0]
    P['shR'].rot = [-0.95, 0, 0.30]
    P['elR'].rot = [-0.85, 0, 0]
    P['shL'].rot = [-0.95, 0, -0.30]
    P['elL'].rot = [-0.85, 0, 0]
    P['neck'].rot = [0.18, 0, 0]


def make_bystander(M, skin, shirt, arms_up=False):
    root = Node()
    head_g = shifted(scaled(G.sphere(0.21, 12, 9), (0.95, 1.05, 1.0)), (0, 1.58, 0))
    root.add(Node(mesh(head_g, M[skin])))
    hair_g = shifted(scaled(G.sphere(0.215, 10, 8), (1.0, 0.8, 1.02)), (0, 1.66, -0.015))
    root.add(Node(mesh(hair_g, M['hair'])))
    sh_g = shifted(G.box(0.46, 0.62, 0.26), (0, 1.18, 0))
    root.add(Node(mesh(sh_g, M[shirt])))
    arms = []
    if arms_up:
        for sgn in (+1, -1):
            sh = root.add(Node(pos=(sgn * 0.28, 1.42, 0)))
            arm_g = shifted(G.cylinder(0.05, 0.055, 0.52, 8), (0, 0.26, 0))
            sh.add(Node(mesh(arm_g, M[shirt])))
            fist_g = shifted(G.sphere(0.065, 8, 6), (0, 0.55, 0))
            sh.add(Node(mesh(fist_g, M[skin])))
            arms.append(sh)
    return root, arms




# ------------------------------------------------------------------ static --
def _mesh_list_from_node(node, mat4):
    out = []
    node.evaluate(mat4, out)
    return out


def build_static_groups(M):
    groups = {}
    anchors = {}
    rng = np.random.default_rng(42)

    # ---------- street set (segments 1-5, 7) ----------
    street = []
    ground = placed(G.plane(80, 100, 1), (0, 0, -20), (-np.pi / 2, 0, 0))
    street.append((mesh(ground, M['asphalt'], cast=False), None))
    for sgn in (+1, -1):
        sw = placed(G.box(2.6, 0.14, 100), (sgn * 6.5, 0.07, -20))
        street.append((mesh(sw, M['sidewalk'], cast=False), None))
        line = placed(G.box(0.14, 0.02, 100), (sgn * 3.4, 0.012, -20))
        street.append((mesh(line, M['marking'], cast=False), None))
    dash_parts = []
    for z in np.arange(8, -48, -3.2):
        dash_parts.append(placed(G.box(0.16, 0.02, 1.7), (0, 0.012, z)))
    street.append((mesh(G.merge(dash_parts), M['marking'], cast=False), None))
    pud_parts = []
    for _ in range(14):
        x = rng.uniform(-5.2, 5.2); z = rng.uniform(-30, 4)
        g = G.disc(0.8, seg=10, rings=1)
        pud_parts.append(placed(g, (x, 0.016, z), (0, rng.uniform(0, 3), 0),
                                (rng.uniform(0.45, 1.05), 1, rng.uniform(0.35, 0.75))))
    street.append((mesh(G.merge(pud_parts), M['puddle'], cast=False), None))

    # buildings + windows
    b_mats = ['b1', 'b2', 'b3', 'b4']
    win_warm, win_cool, win_dark = [], [], []
    lamp_tips = []
    for side in (+1, -1):
        z = 6.0
        bi = 0
        while z > -46:
            wdt = rng.uniform(4.4, 6.2); hgt = rng.uniform(4.0, 9.5); dep = rng.uniform(3.6, 5.0)
            bx = side * (8.6 + dep / 2 + rng.uniform(0, 0.8))
            bz = z - wdt / 2
            bg = placed(G.box(dep, hgt, wdt), (bx, hgt / 2, bz))
            street.append((mesh(bg, M[b_mats[(bi + (side > 0)) % 4]], cast=False), None))
            face_x = bx - side * dep / 2 - side * 0.03
            rows = int(hgt // 1.5)
            cols = int(wdt // 1.1)
            for r_i in range(rows):
                for c_i in range(cols):
                    if rng.random() < 0.42:
                        continue
                    wy = 1.1 + r_i * 1.5
                    wz = bz - wdt / 2 + 0.65 + c_i * 1.1
                    wg = placed(G.plane(0.72, 1.0, 1), (face_x, wy, wz), (0, -side * np.pi / 2, 0))
                    pick = rng.random()
                    (win_warm if pick < 0.45 else win_cool if pick < 0.75 else win_dark).append(wg)
            z -= wdt + rng.uniform(0.3, 1.2)
            bi += 1
    for parts, mk in ((win_warm, 'win_warm'), (win_cool, 'win_cool'), (win_dark, 'win_dark')):
        if parts:
            street.append((mesh(G.merge(parts), M[mk], cast=False), None))
    # street lamps
    for side in (+1, -1):
        for lz in (3.0, -6.0, -15.0, -24.0, -33.0, -42.0):
            lx = side * 5.5
            pole = placed(G.cylinder(0.055, 0.085, 4.7, 8), (lx, 2.35, lz))
            street.append((mesh(pole, M['lamp_post']), None))
            arm = placed(G.cylinder(0.04, 0.04, 1.5, 8), (lx - side * 0.7, 4.68, lz), (0, 0, np.pi / 2))
            street.append((mesh(arm, M['lamp_post']), None))
            bulb = placed(G.sphere(0.12, 10, 8), (lx - side * 1.4, 4.60, lz))
            street.append((mesh(bulb, M['lamp_bulb'], cast=False), None))
            lamp_tips.append(np.array([lx - side * 1.4, 4.60, lz]))
    anchors['lamp_tips'] = lamp_tips
    # parked cars
    car_specs = [(-4.7, 2.0, 'car_red', np.pi), (-4.7, -12.0, 'car_blue', np.pi),
                 (4.7, -18.0, 'car_grey', 0), (4.7, 4.0, 'car_white', 0),
                 (-4.7, -27.0, 'car_green', np.pi), (4.7, -33.0, 'car_red', 0)]
    for (cx, cz, cm, cyaw) in car_specs:
        car = make_car(M, cm)
        street += _mesh_list_from_node(car, R.compose((cx, 0, cz), (0, cyaw, 0)))
    groups['street'] = street
    anchors['bokeh'] = [(rng.uniform(-5, 5), rng.uniform(1.2, 4.2), rng.uniform(-20, -8)) for _ in range(22)]

    # ---------- dirt road + clearing (segments 8, 9) ----------
    dirt = []
    dground = placed(G.plane(90, 90, 1), (0, 0, -6), (-np.pi / 2, 0, 0))
    dirt.append((mesh(dground, M['dirt_ground'], cast=False), None))
    # curved ribbon road (quadratic bezier)
    P0 = np.array([2.5, 0, 14.0]); P1 = np.array([2.5, 0, -4.0]); P2 = np.array([-7.0, 0, -18.0])
    verts, uvs = [], []
    tris = []
    NSEG = 18
    for i in range(NSEG + 1):
        u = i / NSEG
        p = (1 - u) ** 2 * P0 + 2 * (1 - u) * u * P1 + u ** 2 * P2
        tang = (2 * (1 - u) * (P1 - P0) + 2 * u * (P2 - P1))
        tang = tang / np.linalg.norm(tang)
        side_v = np.array([-tang[2], 0, tang[0]])
        L = p - side_v * 1.8; Rv = p + side_v * 1.8
        verts.append((L[0], 0.02, L[2])); verts.append((Rv[0], 0.02, Rv[2]))
        uvs.append((0, u)); uvs.append((1, u))
        if i < NSEG:
            a = i * 2; b = a + 1; c = a + 2; d2 = a + 3
            tris.append((a, b, c)); tris.append((b, d2, c))
    verts = np.array(verts, np.float32)
    ribbon = G.flat_shade(verts, np.zeros_like(verts), np.array(uvs, np.float32), np.array(tris, np.int32))
    dirt.append((mesh(ribbon, M['dirt_road'], cast=False), None))
    # dark trees along the curve
    tree_parts_dark, tree_parts_dark2, trunk_parts = [], [], []
    trng = np.random.default_rng(7)
    for i in range(18):
        u = trng.random()
        p = (1 - u) ** 2 * P0 + 2 * (1 - u) * u * P1 + u ** 2 * P2
        off = trng.uniform(3.2, 8.0) * (1 if trng.random() < 0.5 else -1)
        tang = (2 * (1 - u) * (P1 - P0) + 2 * u * (P2 - P1)); tang = tang / np.linalg.norm(tang)
        side_v = np.array([-tang[2], 0, tang[0]])
        base = p + side_v * off + np.array([trng.uniform(-1, 1), 0, trng.uniform(-1, 1)])
        s = trng.uniform(0.8, 1.35)
        trunk_parts.append(placed(G.cylinder(0.09 * s, 0.14 * s, 1.6 * s, 7),
                                  (base[0], 0.8 * s, base[2]), (trng.uniform(-.08, .08), 0, trng.uniform(-.08, .08))))
        layers = tree_parts_dark if i % 2 else tree_parts_dark2
        for k in range(3):
            cg = G.flat_shade(*G.cone((1.15 - k * 0.28) * s, 1.5 * s, 8))
            layers.append(placed(cg, (base[0], (1.5 + k * 0.85) * s, base[2]), (0, trng.uniform(0, 3), 0)))
    dirt.append((mesh(G.merge(trunk_parts), M['trunk'], cast=False), None))
    dirt.append((mesh(G.merge(tree_parts_dark), M['tree_dark'], cast=False), None))
    dirt.append((mesh(G.merge(tree_parts_dark2), M['tree_dark2'], cast=False), None))
    rock_parts = []
    for _ in range(9):
        x = trng.uniform(-7, 6); z = trng.uniform(-14, 2)
        if abs(x) < 2.2 and z > -3:
            continue
        s = trng.uniform(0.18, 0.5)
        rock_parts.append(placed(G.flat_shade(*G.sphere(s, 7, 5)), (x, s * 0.4, z),
                                 (trng.uniform(0, 3), trng.uniform(0, 3), 0), (1, 0.7, 1)))
    if rock_parts:
        dirt.append((mesh(G.merge(rock_parts), M['mud'], cast=False), None))
    groups['dirt'] = dirt

    # ---------- chapel (segment 10) ----------
    chapel = []
    floor = placed(G.plane(17, 13, 1), (0, 0, -1), (-np.pi / 2, 0, 0))
    chapel.append((mesh(floor, M['floor_wood'], cast=False), None))
    back = placed(G.box(17, 4.8, 0.4), (0, 2.4, -5.4))
    chapel.append((mesh(back, M['chapel_wall'], cast=False), None))
    for sgn in (+1, -1):
        wall = placed(G.box(0.4, 4.8, 13), (sgn * 7.6, 2.4, -1))
        chapel.append((mesh(wall, M['chapel_wall'], cast=False), None))
    ceil = placed(G.box(17, 0.3, 13), (0, 4.8, -1))
    chapel.append((mesh(ceil, M['mourner'], cast=False), None))
    altar = placed(G.box(5.2, 0.25, 3.6), (0, 0.125, -2.4))
    chapel.append((mesh(altar, M['coffin'], cast=False), None))
    for sgn in (+1, -1):
        win = placed(G.plane(0.95, 2.7, 1), (sgn * 1.3, 2.5, -5.18))
        chapel.append((mesh(win, M['church_win'], cast=False), None))
        barv = placed(G.box(0.08, 2.7, 0.05), (sgn * 1.3, 2.5, -5.14))
        barh = placed(G.box(0.95, 0.08, 0.05), (sgn * 1.3, 2.5, -5.14))
        chapel.append((mesh(barv, M['mourner'], cast=False), None))
        chapel.append((mesh(barh, M['mourner'], cast=False), None))
    coffin_base = placed(G.box(0.78, 0.34, 2.15), (0, 0.44, -1.2))
    chapel.append((mesh(coffin_base, M['coffin']), None))
    satin = placed(G.box(0.66, 0.07, 1.95), (0, 0.63, -1.2))
    chapel.append((mesh(satin, M['candle'], cast=False), None))
    lid = placed(G.box(0.82, 0.09, 2.2), (0.10, 0.70, -1.25), (0, 0.10, 0))
    chapel.append((mesh(lid, M['coffin_lid']), None))
    cross_v = placed(G.box(0.05, 0.34, 0.03), (0, 0.78, -0.55))
    cross_h = placed(G.box(0.22, 0.05, 0.03), (0, 0.82, -0.55))
    chapel.append((mesh(cross_v, M['lamp_bulb'], cast=False), None))
    chapel.append((mesh(cross_h, M['lamp_bulb'], cast=False), None))
    # helmet resting on the coffin
    helm = Node(pos=(0, 0.66, -1.62))
    helm_g = shifted(scaled(G.sphere(0.245, 14, 11), (1.0, 1.02, 1.08)), (0, 0.20, -0.015))
    helm.add(Node(mesh(helm_g, M['helmet_red'])))
    vis_g = shifted(scaled(G.sphere(0.205, 14, 10), (0.94, 0.62, 0.62)), (0, 0.165, 0.165))
    helm.add(Node(mesh(vis_g, M['visor_dark'])))
    stripe_g = shifted(G.box(0.09, 0.03, 0.42), (0, 0.435, 0.0), )
    helm.add(Node(mesh(stripe_g, M['helmet_white'])))
    chapel += _mesh_list_from_node(helm, R.mat_identity())
    # candelabra + flame anchors
    flames = []
    for sgn in (+1, -1):
        cx = sgn * 0.85
        pole = placed(G.cylinder(0.035, 0.05, 1.15, 8), (cx, 0.57, -1.2))
        chapel.append((mesh(pole, M['lamp_post']), None))
        bar = placed(G.cylinder(0.025, 0.025, 0.66, 8), (cx, 1.16, -1.2), (0, 0, np.pi / 2))
        chapel.append((mesh(bar, M['lamp_post']), None))
        for off in (-0.28, 0.0, 0.28):
            cy = 1.30 if off == 0 else 1.22
            cand = placed(G.cylinder(0.028, 0.032, 0.20, 8), (cx + off, cy - 0.10, -1.2))
            chapel.append((mesh(cand, M['candle'], cast=False), None))
            flames.append(np.array([cx + off, cy + 0.06, -1.2]))
    anchors['flames'] = flames
    groups['chapel'] = chapel

    # ---------- split-screen stage (segment 6) ----------
    stage6 = []
    fl6 = placed(G.plane(11, 7, 1), (0, 0, 0.4), (-np.pi / 2, 0, 0))
    stage6.append((mesh(fl6, M['mourner'], cast=False), None))
    bL = placed(G.plane(2.4, 3.2, 1), (-0.58, 1.6, -1.3))
    bR = placed(G.plane(2.4, 3.2, 1), (0.58, 1.6, -1.3))
    stage6.append((mesh(bL, M['stage_teal'], cast=False), None))
    stage6.append((mesh(bR, M['stage_purple'], cast=False), None))
    div = placed(G.box(0.06, 3.2, 0.06), (0, 1.6, -0.5))
    stage6.append((mesh(div, M['divider'], cast=False), None))
    for sgn in (+1, -1):
        stool = placed(G.box(0.62, 0.46, 0.62), (sgn * 0.55, 0.23, -0.05))
        stage6.append((mesh(stool, M['seat'], cast=False), None))
    groups['stage6'] = stage6

    # ---------- church crowd stage (segment 11) ----------
    stage11 = []
    fl11 = placed(G.plane(15, 10, 1), (0, 0, -0.8), (-np.pi / 2, 0, 0))
    stage11.append((mesh(fl11, M['floor_wood'], cast=False), None))
    bw = placed(G.box(15, 5.2, 0.4), (0, 2.6, -3.6))
    stage11.append((mesh(bw, M['church_wall'], cast=False), None))
    for sgn in (+1, -1):
        win = placed(G.plane(0.95, 2.7, 1), (sgn * 1.55, 2.4, -3.38))
        stage11.append((mesh(win, M['church_win'], cast=False), None))
        barv = placed(G.box(0.08, 2.7, 0.05), (sgn * 1.55, 2.4, -3.34))
        barh = placed(G.box(0.95, 0.08, 0.05), (sgn * 1.55, 2.4, -3.34))
        stage11.append((mesh(barv, M['mourner'], cast=False), None))
        stage11.append((mesh(barh, M['mourner'], cast=False), None))
    groups['stage11'] = stage11

    # ---------- characters & rig ----------
    rig, wheels = make_moto(M)
    rig_driver = make_person(M, skin='skin2', shirt='jacket_driver', helmet='helmet_white', stripe='vest')
    seated_pose(rig_driver)
    rig_driver['root'].pos = [0, 0.30, 0.06]
    vest_g = shifted(G.box(0.36, 0.08, 0.03), (0, 0.48, 0.235))
    rig_driver['hips'].add(Node(mesh(vest_g, M['vest'])))
    rig.add(rig_driver['root'])
    rig_pass = make_person(M, skin='skin', shirt='shirt_pass')
    seated_pose(rig_pass)
    rig_pass['root'].pos = [0, 0.32, -0.54]
    # passenger arms reach forward to hold the driver's waist
    rig_pass['shR'].rot = [-0.62, 0, 0.42]; rig_pass['elR'].rot = [-0.55, 0, 0]
    rig_pass['shL'].rot = [-0.62, 0, -0.42]; rig_pass['elL'].rot = [-0.55, 0, 0]
    rig.add(rig_pass['root'])
    groups['rig'] = rig; groups['wheels'] = wheels
    groups['rig_driver'] = rig_driver; groups['rig_pass'] = rig_pass

    stand_driver = make_person(M, skin='skin2', shirt='jacket_driver', helmet='helmet_white', stripe='vest')
    stand_driver['root'].pos = [1.18, 0, 0.28]
    stand_driver['root'].rot = [0, np.pi - 0.55, 0]
    stand_driver['shR'].rot = [-1.25, 0, 0.35]; stand_driver['elR'].rot = [-0.25, 0, 0]
    stand_driver['shL'].rot = [0.15, 0, -0.18]; stand_driver['elL'].rot = [-0.35, 0, 0]
    stand_driver['neck'].rot = [0.1, -0.3, 0]
    groups['stand_driver'] = stand_driver

    offer_helm = Node(pos=(0.62, 1.28, 0.72))
    mism = shifted(scaled(G.sphere(0.245, 14, 11), (1.0, 1.02, 1.08)), (0, 0.10, 0))
    offer_helm.add(Node(mesh(mism, M['helmet_white'])))
    mvis = shifted(scaled(G.sphere(0.205, 14, 10), (0.94, 0.62, 0.62)), (0, 0.075, 0.165))
    offer_helm.add(Node(mesh(mvis, M['visor_dark'])))
    mstripe = shifted(G.box(0.09, 0.03, 0.42), (0, 0.335, 0.0))
    offer_helm.add(Node(mesh(mstripe, M['helmet_red'])))
    groups['offer_helm'] = offer_helm

    phone = Node(pos=(-0.30, 0.98, 2.02))
    phone.rot = [-0.32, 0.08, 0.06]
    pbody = shifted(G.box(0.175, 0.35, 0.032), (0, 0, 0))
    phone.add(Node(mesh(pbody, M['phone_body'])))
    pscreen = shifted(G.box(0.155, 0.325, 0.006), (0, 0, 0.018))
    phone.add(Node(mesh(pscreen, M['phone_screen'], cast=False)))
    hand = shifted(G.sphere(0.075, 10, 8), (0.02, -0.20, -0.01))
    phone.add(Node(mesh(hand, M['skin'])))
    fore = placed(G.cylinder(0.048, 0.06, 0.85, 9), (-0.16, -0.55, -0.06), (0.25, 0, 0.55))
    phone.add(Node(mesh(fore, M['skin'])))
    sleeve = placed(G.cylinder(0.062, 0.07, 0.30, 9), (-0.30, -0.78, -0.10), (0.25, 0, 0.55))
    phone.add(Node(mesh(sleeve, M['shirt_pass'])))
    groups['phone'] = phone

    thumb = Node(pos=(0.24, 1.22, 1.45))
    thumb.rot = [0.15, 0.20, -0.08]
    tfore = placed(G.cylinder(0.055, 0.070, 0.62, 9), (0.05, -0.34, -0.02), (0.12, 0, -0.18))
    thumb.add(Node(mesh(tfore, M['skin'])))
    tsleeve = placed(G.cylinder(0.075, 0.085, 0.24, 9), (0.10, -0.60, -0.05), (0.12, 0, -0.18))
    thumb.add(Node(mesh(tsleeve, M['shirt_pass'])))
    fist = shifted(G.box(0.175, 0.20, 0.145), (0, 0.02, 0))
    thumb.add(Node(mesh(fist, M['skin'])))
    for fi in range(4):
        fg = shifted(G.sphere(0.034, 8, 6), (-0.060 + fi * 0.040, 0.105, 0.045))
        thumb.add(Node(mesh(fg, M['skin'])))
    tdig = placed(G.cylinder(0.030, 0.036, 0.17, 8), (-0.085, 0.16, 0.01), (0.10, 0, 0.18))
    thumb.add(Node(mesh(tdig, M['skin'])))
    ttip = shifted(G.sphere(0.034, 8, 6), (-0.100, 0.245, 0.02))
    thumb.add(Node(mesh(ttip, M['skin'])))
    groups['thumb_hand'] = thumb

    bust_driver = make_person(M, skin='skin2', shirt='jacket_driver', helmet='helmet_white', stripe='vest')
    bust_driver['root'].pos = [-0.52, 0.0, -0.05]
    seated_pose(bust_driver)
    bust_driver['hips'].pos = [0, 0.52, -0.03]
    groups['bust_driver'] = bust_driver

    bust_pass = make_person(M, skin='skin', shirt='shirt_pass', helmet=None, hair=True)
    bust_pass['root'].pos = [0.52, 0.0, -0.02]
    seated_pose(bust_pass)
    bust_pass['hips'].pos = [0, 0.52, -0.03]
    bust_pass['shR'].rot = [-0.3, 0, 0.5]; bust_pass['elR'].rot = [-1.5, 0, 0]
    bust_pass['shL'].rot = [-0.3, 0, -0.5]; bust_pass['elL'].rot = [-1.5, 0, 0]
    groups['bust_pass'] = bust_pass

    def make_shovel():
        sh = Node()
        stick = placed(G.cylinder(0.022, 0.026, 1.15, 8), (0, -0.42, 0), (0.5, 0, 0))
        sh.add(Node(mesh(stick, M['shovel_wood'])))
        blade = placed(G.box(0.20, 0.30, 0.03), (0, -0.96, 0.26), (0.5, 0, 0))
        sh.add(Node(mesh(blade, M['shovel_metal'])))
        grip = shifted(G.cylinder(0.024, 0.024, 0.18, 8), (0, 0.16, 0.0), )
        grip = placed(grip, (0, 0, 0), (0, 0, np.pi / 2))
        sh.add(Node(mesh(grip, M['shovel_wood'])))
        return sh

    dig_driver = make_person(M, skin='skin2', shirt='jacket_driver', helmet='helmet_white', stripe='vest')
    dig_driver['root'].pos = [0.45, 0, 0.35]
    dig_driver['root'].rot = [0, np.pi + 0.65, 0]
    dig_driver['shR'].rot = [-0.9, 0, 0.25]; dig_driver['elR'].rot = [-0.5, 0, 0]
    dig_driver['shL'].rot = [-0.75, 0, -0.2]; dig_driver['elL'].rot = [-0.7, 0, 0]
    dig_driver['hips'].rot = [0.38, 0, 0]
    sh1 = make_shovel(); sh1.pos = [0, -0.33, 0]; sh1.rot = [0.4, 0, 0]
    dig_driver['elR'].add(sh1)
    groups['dig_driver'] = dig_driver

    dig_pass = make_person(M, skin='skin', shirt='shirt_pass', helmet=None)
    dig_pass['root'].pos = [0.78, 0, 0.55]
    dig_pass['root'].rot = [0, np.pi + 0.85, 0]
    dig_pass['shR'].rot = [-0.85, 0, 0.25]; dig_pass['elR'].rot = [-0.45, 0, 0]
    dig_pass['shL'].rot = [-0.7, 0, -0.2]; dig_pass['elL'].rot = [-0.65, 0, 0]
    dig_pass['hips'].rot = [0.34, 0, 0]
    sh2 = make_shovel(); sh2.pos = [0, -0.33, 0]; sh2.rot = [0.4, 0, 0]
    dig_pass['elR'].add(sh2)
    groups['dig_pass'] = dig_pass

    mound = Node(pos=(-0.45, 0, -0.35))
    mound_g = G.flat_shade(*G.cone(0.85, 0.5, 12))
    mound.add(Node(mesh(placed(mound_g, (0, 0.25, 0)), M['mud'])))
    mound.scale = [1, 0.25, 1]
    groups['mound'] = mound

    chapel_driver = make_person(M, skin='skin2', shirt='jacket_driver', helmet=None)
    chapel_driver['root'].pos = [-0.60, 0, -0.80]
    chapel_driver['root'].rot = [0, 0.75, 0]
    chapel_driver['hips'].pos = [0, 0.50, 0]
    chapel_driver['hipR'].rot = [-0.25, 0, 0.1]; chapel_driver['hipL'].rot = [-0.25, 0, -0.1]
    chapel_driver['kneeR'].rot = [2.25, 0, 0]; chapel_driver['kneeL'].rot = [2.25, 0, 0]
    chapel_driver['hips'].rot = [0.42, 0, 0]
    chapel_driver['neck'].rot = [0.55, 0, 0]
    chapel_driver['shR'].rot = [-0.35, 0, 0.15]; chapel_driver['elR'].rot = [-0.5, 0, 0]
    chapel_driver['shL'].rot = [-0.35, 0, -0.15]; chapel_driver['elL'].rot = [-0.5, 0, 0]
    groups['chapel_driver'] = chapel_driver

    chapel_pass = make_person(M, skin='skin', shirt='shirt_pass', helmet=None)
    chapel_pass['root'].pos = [0.60, 0, -0.65]
    chapel_pass['root'].rot = [0, -0.7, 0]
    chapel_pass['shR'].rot = [-0.55, 0, 0.35]; chapel_pass['elR'].rot = [-1.35, 0, 0]
    chapel_pass['shL'].rot = [-0.55, 0, -0.35]; chapel_pass['elL'].rot = [-1.35, 0, 0]
    chapel_pass['neck'].rot = [0.28, 0, 0]
    groups['chapel_pass'] = chapel_pass

    mourners = []
    for i, (mx, mz, ms) in enumerate([(-1.15, -3.3, 0.92), (-0.7, -3.5, 0.88), (-0.25, -3.6, 0.95),
                                      (0.25, -3.55, 0.9), (0.7, -3.4, 0.93), (1.15, -3.25, 0.87)]):
        mr, _arms = make_bystander(M, ['skin', 'skin2', 'skin3'][i % 3], 'mourner' if i % 2 else 'mourner2')
        mr.pos = [mx, 0, mz]
        mr.scale = [ms, ms, ms]
        mr.rot = [0.30, 0.05 * (i - 2), 0]
        mourners.append(mr)
    groups['mourners'] = mourners

    crowd_pass = make_person(M, skin='skin', shirt='shirt_pass', helmet=None)
    crowd_pass['root'].pos = [0, 0.05, 0.55]
    crowd_pass['shR'].rot = [-0.15, 0, 0.65]; crowd_pass['elR'].rot = [-1.3, 0, 0]
    crowd_pass['shL'].rot = [-0.15, 0, -0.65]; crowd_pass['elL'].rot = [-1.3, 0, 0]
    crowd_pass['neck'].rot = [-0.12, 0, 0]
    if 'mouth' in crowd_pass:
        crowd_pass['mouth'].scale = [0.55, 1.25, 0.8]
    groups['crowd_pass'] = crowd_pass

    crowd = []
    crng = np.random.default_rng(11)
    for i in range(8):
        ang = -0.75 + i * 0.215
        rad = crng.uniform(1.7, 2.4)
        cx, cz = np.sin(ang) * rad * 0.62, 0.55 - np.cos(ang) * rad * 0.85
        cr, arms = make_bystander(M, ['skin', 'skin2', 'skin3'][i % 3],
                                  ['shirt_pass', 'jacket_driver', 'mourner2'][i % 3], arms_up=True)
        cr.pos = [cx, 0, cz]
        cr.rot = [0, np.arctan2(-cx, 0.55 - cz), 0]
        crowd.append((cr, arms, crng.uniform(0, 6.28)))
    groups['crowd'] = crowd

    # traffic cars (animated nodes)
    traffic = []
    for i, cm in enumerate(['car_blue', 'car_grey', 'car_white']):
        car = make_car(M, cm)
        traffic.append((car, cm, i))
    groups['traffic'] = traffic
    bg_car = make_car(M, 'car_red')
    groups['bg_car'] = bg_car
    anchors['car_specs'] = car_specs

    # intercom anchor probe (rig at origin facing -Z world via rotY pi is applied in pose;
    # probe with identity then transform manually in pose code)
    ic_probe = []
    dot_meshes = [(m, mm) for m, mm in _mesh_list_from_node(rig, R.mat_identity()) if m.material is M['intercom_dot']]
    if dot_meshes:
        m0, mm0 = dot_meshes[0]
        vh = np.concatenate([m0._v64, np.ones((len(m0._v64), 1))], axis=1)
        anchors['intercom_local'] = (vh @ mm0.T)[:, :3].mean(axis=0)
    return groups, anchors




# ------------------------------------------------------------------ dynamic --
_RNG_RAIN = None
_RING_GEOM = None


def _rain_seeds():
    global _RNG_RAIN
    if _RNG_RAIN is None:
        r = np.random.default_rng(777)
        _RNG_RAIN = (r.uniform(-7.5, 7.5, 230), r.uniform(0, 6.0, 230),
                     r.uniform(-8, 8, 230), r.uniform(0.75, 1.25, 230), r.uniform(0.25, 0.5, 230))
    return _RNG_RAIN


def _collect(node, parent_mat, opaque, trans):
    tmp = []
    node.evaluate(parent_mat, tmp)
    for m, mm in tmp:
        (trans if m.material.transparent else opaque).append((m, mm))


def _sprites(items, M):
    """items: (center, w, h, matkey, right, up). Returns transparent list."""
    by_mat = {}
    for (c, w, h, mk, right, up) in items:
        by_mat.setdefault(mk, []).append(S.billboard_quad(c, right, up, w, h))
    out = []
    for mk, quads in by_mat.items():
        geoms = []
        for q in quads:
            geoms.append(q)
        merged = (np.concatenate([g[0] for g in geoms]), np.concatenate([g[1] for g in geoms]),
                  np.concatenate([g[2] for g in geoms]),
                  np.concatenate([g[3] + sum(len(x[0]) for x in geoms[:i]) for i, g in enumerate(geoms)]))
        out.append((mesh(merged, M[mk], cast=False), None))
    return out


def _ensure_pass_helmet(groups, M):
    if 'pass_helmet' in groups:
        return groups['pass_helmet']
    head = groups['rig_pass']['head']
    node = Node(pos=(0, 0, 0))
    helm_g = shifted(scaled(G.sphere(0.245, 14, 11), (1.0, 1.02, 1.08)), (0, 0.20, -0.015))
    node.add(Node(mesh(helm_g, M['helmet_white'])))
    vis_g = shifted(scaled(G.sphere(0.205, 14, 10), (0.94, 0.62, 0.62)), (0, 0.165, 0.165))
    node.add(Node(mesh(vis_g, M['visor_dark'])))
    st_g = shifted(G.box(0.09, 0.03, 0.38), (0, 0.432, -0.01))
    node.add(Node(mesh(st_g, M['helmet_red'])))
    head.add(node)
    groups['pass_helmet'] = node
    return node


def rig_world_matrix(groups):
    rig = groups['rig']
    return R.compose(rig.pos, rig.rot, rig.scale)


def pose_scene(groups, M, anchors, t):
    tt = 0.0 if t >= 89.2 else t
    seg = seg_of(tt)
    lt, _dur = seg_local(tt)
    rig = groups['rig']
    wheels = groups['wheels']
    rd = groups['rig_driver']; rp = groups['rig_pass']
    pass_helm = _ensure_pass_helmet(groups, M)

    # passenger helmet on from segment 3 (14s) onwards (when rig visible)
    pass_helm.pos = [0, 0, 0] if seg >= 2 else [0, -50, 0]

    # defaults: everything visible at origin; segment poses override
    spin = 0.0
    if seg == 0:
        rig.pos = [1.3, 0, -0.35]; rig.rot = [0, np.pi - 0.45, 0]
        rd['root'].pos = [0, -50, 0]  # driver standing beside (stand_driver)
        rp['root'].pos = [0, -50, 0]  # passenger is the camera
        sd = groups['stand_driver']
        sd['root'].pos = [1.5, 0, 0.15]; sd['root'].rot = [0, -0.5, 0]
        sd['shR'].rot = [-1.35, 0, 0.18]; sd['elR'].rot = [-0.30, 0, 0]
        sd['neck'].rot = [0.08, -0.25, 0]
        u = S.ease_out_cubic(min(lt / 3.0, 1.0))
        helm = groups['offer_helm']
        helm.pos = [1.28 - 0.73 * u, 1.30 + 0.02 * u + 0.03 * np.sin(lt * 6), 0.62 + 1.53 * u]
        helm.rot = [0.12 * np.sin(lt * 6), 0.15 + 0.40 * u, 0.08 * np.sin(lt * 5)]
    elif seg == 1:
        rig.pos = [1.35, 0, -0.5]; rig.rot = [0, np.pi - 0.35, 0]
        rd['root'].pos = [0, 0.30, 0.06]; rp['root'].pos = [0, -50, 0]
        groups['stand_driver']['root'].pos = [0, -50, 0]
        # phone screen flicker / die
        if lt < 4.5:
            pulse = 1.30
        elif lt < 6.5:
            pulse = 1.30 if np.sin(lt * 31) > -0.2 else 0.25
        elif lt < 8.0:
            pulse = 1.30 * max(0.05, 1 - (lt - 6.5) / 1.5)
        else:
            pulse = 0.05
        M['phone_screen'].emissive_pulse = pulse
        # background car passes with headlights
        car = groups['bg_car']
        u = S.ease_in_out_cubic(min(lt / 8.5, 1.0))
        car.pos = [-2.3, 0, -26 + 33 * u]
        car.rot = [0, 0, 0]
    elif seg == 2:
        rig.pos = [0, 0.012 * np.sin(tt * 7), 0]; rig.rot = [0, np.pi, 0.01 * np.sin(tt * 5)]
        rd['root'].pos = [0, 0.30, 0.06]; rp['root'].pos = [0, 0.32, -0.54]
        groups['stand_driver']['root'].pos = [0, -50, 0]
        rp['neck'].rot = [0.22 + 0.03 * np.sin(tt * 6), 0.12 * np.sin(tt * 0.9), 0]
    elif seg == 3:
        rz = -lt * 3.4
        rig.pos = [0.18 * np.sin(lt * 1.1), 0.02 * np.sin(lt * 9), rz]
        rig.rot = [0, np.pi + 0.06 * np.sin(lt * 1.4), 0.10 * np.sin(lt * 1.7)]
        rd['root'].pos = [0, 0.30, 0.06]; rp['root'].pos = [0, 0.32, -0.54]
        spin = -lt * 10.0
        for car, _cm, i in groups['traffic']:
            zz = rz - 8 - ((i * 17.0 + lt * 7.5) % 48)
            car.pos = [-2.3, 0, zz]; car.rot = [0, 0, 0]
        if groups['traffic']:
            groups['traffic'][2][0].pos = [2.3, 0, rz - 16 - ((lt * 2.5) % 30)]
            groups['traffic'][2][0].rot = [0, np.pi, 0]
    elif seg == 4:
        rig.pos = [0, 0.012 * np.sin(tt * 7), 0]; rig.rot = [0, np.pi, 0]
        rd['root'].pos = [0, 0.30, 0.06]; rp['root'].pos = [0, 0.32, -0.54]
        rd['neck'].rot = [0.15, 0.22 + 0.05 * np.sin(tt * 0.8), 0.04 * np.sin(tt * 2.1)]
        car0 = groups['traffic'][0][0]
        car0.pos = [-2.3, 0, -6 - ((lt * 6.0) % 34)]; car0.rot = [0, 0, 0]
        groups['traffic'][1][0].pos = [0, -50, 0]
        groups['traffic'][2][0].pos = [0, -50, 0]
        groups['bg_car'].pos = [0, -50, 0]
    elif seg == 5:
        bd = groups['bust_driver']; bp = groups['bust_pass']
        bd['neck'].rot = [0.30 + 0.05 * np.sin(tt * 9), 0.08 * np.sin(tt * 7), 0.05 * np.sin(tt * 11)]
        bd['hips'].rot = [0, 0, 0.025 * np.sin(tt * 10)]
        bp['neck'].rot = [0.05, -0.18, 0.06 * np.sin(tt * 1.3)]
        if 'mouth' in bp:
            bp['mouth'].scale = [1.5, 0.45, 0.8]
    elif seg == 6:
        rig.pos = [0.55, 0, -0.9]; rig.rot = [0, np.pi + 0.30, 0]
        rd['root'].pos = [0, 0.30, 0.06]; rp['root'].pos = [0, 0.32, -0.54]
        rd['neck'].rot = [0.12, 0.05 * np.sin(tt * 23), 0.035 * np.sin(tt * 27)]
        rd['hips'].rot = [0.12, 0, 0.006 * np.sin(tt * 31)]
        th = groups['thumb_hand']
        th.pos = [0.30, 1.20 + 0.015 * np.sin(tt * 3.0), 1.05]
        th.rot = [0.35, -0.15, -0.05 + 0.04 * np.sin(tt * 2.2)]
        th.scale = [0.8, 0.8, 0.8]
    elif seg == 7:
        rig.pos = [1.55, 0, 0.85]; rig.rot = [0, np.pi + 0.55, 0.26 + 0.03 * np.sin(lt * 2.0)]
        rd['root'].pos = [0, 0.30, 0.06]; rp['root'].pos = [0, 0.32, -0.54]
        spin = -lt * 2.5
    elif seg == 8:
        rig.pos = [2.2, 0, -0.9]; rig.rot = [0, np.pi + 2.15, 0]
        rd['root'].pos = [0, 0.30, 0.06]; rp['root'].pos = [0, 0.32, -0.54]
        sw = np.sin(2 * np.pi * 0.85 * lt)
        dd = groups['dig_driver']
        dd['shR'].rot = [-0.9 + 0.55 * sw, 0, 0.25]; dd['elR'].rot = [-0.5 + 0.30 * np.sin(2 * np.pi * 0.85 * lt - 0.6), 0, 0]
        dd['shL'].rot = [-0.75 + 0.30 * sw, 0, -0.2]
        dd['hips'].rot = [0.38 + 0.13 * np.sin(2 * np.pi * 0.85 * lt - 0.3), 0, 0]
        sw2 = np.sin(2 * np.pi * 0.85 * lt + 1.3)
        dp = groups['dig_pass']
        dp['shR'].rot = [-0.85 + 0.45 * sw2, 0, 0.25]; dp['elR'].rot = [-0.45 + 0.25 * np.sin(2 * np.pi * 0.85 * lt + 0.7), 0, 0]
        dp['hips'].rot = [0.34 + 0.11 * np.sin(2 * np.pi * 0.85 * lt + 1.0), 0, 0]
        g = S.smootherstep(lt / 8.5)
        groups['mound'].scale = [0.7 + 0.5 * g, 0.25 + 0.85 * g, 0.7 + 0.5 * g]
    elif seg == 9:
        cd = groups['chapel_driver']
        cd['neck'].rot = [0.55 + 0.06 * np.sin(tt * 0.8), 0, 0.03 * np.sin(tt * 1.7)]
        for i, mr in enumerate(groups['mourners']):
            mr.rot = [0.30 + 0.025 * np.sin(tt * 0.9 + i * 1.3), mr.rot[1], 0]
    elif seg == 10:
        cp = groups['crowd_pass']
        cp['neck'].rot = [-0.12, 0.05 * np.sin(tt * 7), 0.03 * np.sin(tt * 5)]
        for cr, arms, ph in groups['crowd']:
            for ai, arm in enumerate(arms):
                arm.rot = [0.10 * np.sin(tt * 9 + ph + ai), 0, 0.14 * np.sin(tt * 12 + ph + ai * 1.7)]
    wheels['front'].rot = [spin, 0, 0]
    wheels['rear'].rot = [spin, 0, 0]
    return seg, lt


def camera_pose(t):
    tt = 0.0 if t >= 89.2 else t
    seg = seg_of(tt)
    lt, dur = seg_local(tt)
    sway = np.array([0.035 * np.sin(tt * 1.7), 0.022 * np.sin(tt * 2.3 + 1.0), 0.02 * np.sin(tt * 1.1)])
    if seg == 0:
        eye = np.array([-0.05, 1.64, 3.95 - 0.5 * (lt / dur)]) + sway
        tgt = np.array([0.62, 1.28, 0.8])
    elif seg == 1:
        eye = np.array([-0.20, 1.42, 2.78]) + sway * 0.8
        tgt = np.array([-0.30, 1.04, 2.05])
    elif seg == 2:
        eye = np.array([0.85, 2.35, 2.3]) + sway * 0.7
        tgt = np.array([0.0, 1.35, -1.2])
    elif seg == 3:
        rz = -lt * 3.4
        eye = np.array([0.85, 2.25, rz + 2.9]) + sway
        tgt = np.array([-0.15, 1.3, rz - 3.2])
    elif seg == 4:
        eye = np.array([-1.32, 1.66, 0.80]) + sway * 0.6
        tgt = np.array([0.05, 1.55, -0.02])
    elif seg == 5:
        eye = np.array([0.0, 1.52, 4.2]) + sway * 0.5
        tgt = np.array([0.0, 1.34, -0.1])
    elif seg == 6:
        eye = np.array([0.05, 1.55, 2.6]) + sway * 0.7
        tgt = np.array([0.15, 1.24, 0.2])
    elif seg == 7:
        eye = np.array([4.1, 1.65, 2.5]) + sway * 0.5
        tgt = np.array([1.35, 0.95, 0.3])
    elif seg == 8:
        eye = np.array([0.1, 1.66, 3.35]) + sway * 0.6
        tgt = np.array([0.25, 0.82, -0.15])
    elif seg == 9:
        u = S.ease_in_out_cubic(min(lt / dur, 1.0))
        eye = np.array([0.0, 1.70 - 0.10 * u, 3.55 - 1.0 * u]) + sway * 0.4
        tgt = np.array([0.0, 0.98, -1.15])
    else:
        if lt < 2.5:
            u = S.ease_in_quad(lt / 2.5)
            ez = 3.5 - 0.6 * u
        else:
            ez = 2.9
        eye = np.array([0.0, 1.64, ez]) + sway * 0.5
        tgt = np.array([0.0, 1.42, 0.3])
    return eye, tgt


def lighting_for_segment(seg, t):
    """Returns (key_i, fill_i, rim_i) intensities for the 3 lights."""
    if seg == 9:   # chapel
        fl = 1.0 + 0.10 * np.sin(t * 11) + 0.05 * np.sin(t * 23)
        return (1.85 * fl, 0.55, 0.9)
    if seg == 5:   # split-screen studio
        return (2.4, 0.9, 1.4)
    if seg == 7:   # dirt road moonlight
        return (1.45, 0.5, 1.1)
    if seg == 8:   # clearing
        return (1.5, 0.5, 1.0)
    if seg == 10:  # church interior
        return (1.8, 0.5, 1.0)
    return (2.0, 0.7, 1.05)  # rainy street


def _rain_mesh(cx, cz, t, cam_right):
    bx, by, bz, spd, ln = _rain_seeds()
    right_h = np.array([cam_right[0], 0, cam_right[2]], float)
    n = np.linalg.norm(right_h)
    right_h = right_h / n if n > 1e-9 else np.array([1., 0, 0])
    wind = np.array([-0.16, 0, -0.05])
    verts, norms, uvs, tris = [], [], [], []
    for i in range(len(bx)):
        y = 5.6 - ((by[i] + t * 7.0 * spd[i]) % 5.6)
        c = np.array([bx[i] + cx + wind[0] * (5.6 - y), y, bz[i] + cz + wind[2] * (5.6 - y)])
        L = ln[i]
        top = c + np.array([0, L / 2, 0]) + wind * L * 0.9
        bot = c - np.array([0, L / 2, 0])
        hw = 0.006
        quad = [bot - right_h * hw, bot + right_h * hw, top + right_h * hw * 0.4, top - right_h * hw * 0.4]
        base = len(verts)
        verts.extend(quad)
        norms.extend([(0, 0, 1)] * 4)
        uvs.extend([(0, 0), (1, 0), (1, 1), (0, 1)])
        tris.append((base, base + 1, base + 2)); tris.append((base, base + 2, base + 3))
    return (np.array(verts, np.float32), np.array(norms, np.float32),
            np.array(uvs, np.float32), np.array(tris, np.int32))


def build_frame(t, groups, anchors, M, cam_right, cam_up, cam_fwd):
    tt = 0.0 if t >= 89.2 else t
    seg, lt = pose_scene(groups, M, anchors, tt)
    opaque, trans = [], []
    I = R.mat_identity()

    def collect(node, mat=I):
        _collect(node, mat, opaque, trans)

    if seg in (0, 1, 2, 3, 4, 6):
        opaque += groups['street']
    if seg in (7, 8):
        opaque += groups['dirt']
    if seg == 5:
        opaque += groups['stage6']
        collect(groups['bust_driver']['root'])
        collect(groups['bust_pass']['root'])
    if seg == 9:
        opaque += groups['chapel']
        collect(groups['chapel_driver']['root'])
        collect(groups['chapel_pass']['root'])
        for mr in groups['mourners']:
            collect(mr)
    if seg == 10:
        opaque += groups['stage11']
        collect(groups['crowd_pass']['root'])
        for cr, _arms, _ph in groups['crowd']:
            collect(cr)

    rig_visible = seg in (0, 1, 2, 3, 4, 6, 7, 8)
    if rig_visible:
        collect(groups['rig'])
    if seg == 0:
        collect(groups['stand_driver']['root'])
        collect(groups['offer_helm'])
    if seg == 1:
        collect(groups['phone'])
        collect(groups['bg_car'])
    if seg == 6:
        collect(groups['thumb_hand'])
    if seg == 8:
        collect(groups['dig_driver']['root'])
        collect(groups['dig_pass']['root'])
        collect(groups['mound'])
    if seg in (3, 4):
        for car, _cm, _i in groups['traffic']:
            # only cars the pose placed near the action
            if car.pos[1] > -40:
                collect(car)

    # ---- dynamic transparent sprites ----
    sprite_items = []
    def add_sprites(items):
        sprite_items.extend(items)

    if seg in (0, 1, 2, 3, 4, 6):
        for tip in anchors['lamp_tips']:
            if abs(tip[2] - cam_fwd[2] * 0) < 60:
                add_sprites([(tip, 1.7, 1.7, 'glow_warm', cam_right, cam_up)])
    if seg == 1:
        for i, bp in enumerate(anchors['bokeh']):
            c = np.array(bp) + np.array([0.3 * np.sin(t * 0.5 + i), 0.15 * np.sin(t * 0.7 + i * 2), 0])
            s = 0.55 + (i % 4) * 0.28
            add_sprites([(c, s, s, 'glow_warm' if i % 3 else 'glow_cool', cam_right, cam_up)])
        car = groups['bg_car']
        add_sprites([((car.pos[0], 0.75, car.pos[2] + 2.3), 2.6, 1.5, 'headlight_glow', cam_right, cam_up)])
    if seg == 6:
        for i, bp in enumerate(anchors['bokeh'][:12]):
            c = np.array(bp) + np.array([0, 0.1 * np.sin(t + i), 0])
            s = 0.5 + (i % 3) * 0.3
            add_sprites([(c, s, s, 'glow_cool' if i % 2 else 'glow_warm', cam_right, cam_up)])
    if seg == 9:
        for i, fp in enumerate(anchors['flames']):
            s = 0.17 + 0.045 * np.sin(t * 13 + i * 2.7) + 0.025 * np.sin(t * 29 + i)
            add_sprites([(fp + np.array([0, 0.05, 0]), s * 0.75, s * 1.7, 'flame', cam_right, cam_up)])
            add_sprites([(fp, 0.55, 0.55, 'glow_warm', cam_right, cam_up)])
    if seg == 10:
        for gx in (-1.55, 1.55):
            add_sprites([((gx, 2.4, -3.1), 2.2, 3.2, 'glow_warm', cam_right, cam_up)])
    if rig_visible and seg in (3, 7, 8):
        Mrig = rig_world_matrix(groups)
        hp = (Mrig @ np.array([0, 0.94, 0.62, 1.0]))[:3]
        add_sprites([(hp, 1.5, 1.1, 'headlight_glow', cam_right, cam_up)])
    trans += _sprites(sprite_items, M)

    # rain
    if seg in (0, 1, 2, 3, 4, 6, 7, 8):
        if seg == 3:
            cx, cz = groups['rig'].pos[0], groups['rig'].pos[2]
        elif seg in (7, 8):
            cx, cz = 0.8, -0.5
        else:
            cx, cz = 0.0, -1.0
        trans.append((mesh(_rain_mesh(cx, cz, tt, cam_right), M['rain'], cast=False), None))

    # speed wind lines while riding (segment 4)
    if seg == 3:
        Mrig = rig_world_matrix(groups)
        r = np.random.default_rng(55)
        verts_l, norms_l, uvs_l, tris_l = [], [], [], []
        off = 0
        for i in range(22):
            sx = r.uniform(0.7, 1.9) * (1 if i % 2 else -1)
            sy = r.uniform(0.7, 2.3)
            ph = r.uniform(0, 1)
            zl = 13 - ((ph + lt * 0.55) % 1.0) * 20
            c = np.array([sx, sy, zl])
            quad = [c + np.array([-0.012, 0, -0.7]), c + np.array([0.012, 0, -0.7]),
                    c + np.array([0.012, 0, 0.7]), c + np.array([-0.012, 0, 0.7])]
            verts_l.extend(quad); norms_l.extend([(0, 1, 0)] * 4); uvs_l.extend([(0, 0), (1, 0), (1, 1), (0, 1)])
            tris_l.append((off, off + 1, off + 2)); tris_l.append((off, off + 2, off + 3)); off += 4
        g = (np.array(verts_l, np.float32), np.array(norms_l, np.float32),
             np.array(uvs_l, np.float32), np.array(tris_l, np.int32))
        trans.append((mesh(g, M['windline'], cast=False), Mrig))

    # intercom rings (segment 5)
    if seg == 4:
        global _RING_GEOM
        if _RING_GEOM is None:
            _RING_GEOM = G.torus(0.30, 0.018, 22, 6)
        Mrig = rig_world_matrix(groups)
        ic = anchors.get('intercom_local')
        if ic is not None:
            icw = (Mrig @ np.concatenate([ic, [1.0]]))[:3]
            for i in range(3):
                f = (lt * 0.55 + i / 3.0) % 1.0
                mm = M['ring_cyan'].clone(alpha=(1 - f) * 0.75)
                sc = 0.6 + f * 2.4
                mat4 = R.compose(icw + np.array([-0.07 * f, 0.03 * f, 0.02 * f]),
                                 (0, -np.pi / 2 + 0.35, 0), (sc, sc, sc))
                trans.append((mesh(_RING_GEOM, mm, cast=False), mat4))

    # tears (segment 6, driver) and sweat (passenger)
    if seg == 5:
        drop_g = scaled(G.flat_shade(*G.sphere(0.030, 8, 6)), (0.7, 1.7, 0.7))
        parts = []
        for i in range(4):
            f = (tt * 0.55 + i * 0.27) % 1.0
            c = np.array([-0.58 + (i % 2) * 0.12, 1.40 - 0.82 * f, 0.20])
            sc = (1 - f * 0.35)
            parts.append(placed(drop_g, c, (0.2, 0, 0), (sc, sc, sc)))
        for i in range(2):
            f = (tt * 0.35 + i * 0.5) % 1.0
            c = np.array([0.46 + i * 0.12, 1.42 - 0.70 * f, 0.20])
            sc = 0.8 * (1 - f * 0.3)
            parts.append(placed(drop_g, c, (0.15, 0, 0), (sc, sc, sc)))
        opaque.append((mesh(G.merge(parts), M['tear'], cast=False), None))

    # thrown dirt clods (segment 9)
    if seg == 8:
        clod_g = G.flat_shade(*G.sphere(0.055, 7, 5))
        r = np.random.default_rng(31)
        parts = []
        for i in range(14):
            tau = (lt * 0.9 + i * 0.173) % 1.0
            vx, vz = r.uniform(-0.9, 0.5), r.uniform(-0.8, 0.3)
            c = np.array([-0.45 + vx * tau * 0.8 + r.uniform(-0.05, 0.05),
                          0.38 + 1.15 * tau - 2.3 * tau * tau,
                          -0.35 + vz * tau * 0.8])
            if c[1] < 0.05:
                continue
            sc = 1 - tau * 0.4
            parts.append(placed(clod_g, c, (tau * 6 + i, tau * 4, 0), (sc, sc * 0.8, sc)))
        if parts:
            opaque.append((mesh(G.merge(parts), M['mud'], cast=False), None))
        # headlight pool on the digging spot
        pool = placed(G.disc(0.85, seg=14, rings=2), (-0.45, 0.03, -0.35))
        pool_mm = M['headlight_glow']
        trans.append((mesh(pool, pool_mm, cast=False), R.compose((0, 0, 0), (-np.pi / 2 + np.pi / 2, 0, 0))))

    # dust motes in the headlight beam (segment 8)
    if seg == 7:
        Mrig = rig_world_matrix(groups)
        r = np.random.default_rng(63)
        items = []
        for i in range(30):
            lp = np.array([r.uniform(-0.8, 0.8), r.uniform(0.2, 1.3), r.uniform(0.8, 3.4)])
            lp[0] += 0.15 * np.sin(tt * 1.7 + i * 1.9)
            lp[1] += 0.08 * np.sin(tt * 2.3 + i)
            wp = (Mrig @ np.concatenate([lp, [1.0]]))[:3]
            s = r.uniform(0.05, 0.14)
            items.append((wp, s, s, 'glow_warm', cam_right, cam_up))
        trans += _sprites(items, M)

    return opaque, trans


def tunnel_alpha(t):
    """Envelope for the visor-tunnel overlay (segment 3)."""
    if t < 14 or t > 23:
        return 0.0
    lt = t - 14
    a = S.smootherstep(lt / 1.6)
    b = 1 - S.smootherstep((lt - 7.2) / 1.6)
    return max(0.0, min(a, b))


# ------------------------------------------------------------- segment looks --
# seg -> fog(rgb255), fog_density, sky(top,mid,bot), sun(rgb255), exposure,
#        key(rgb,dir), fill(rgb,dir,wrap), rim(rgb,dir)
_LOOKS = {
    'street': dict(fog=(52, 64, 84), fogd=0.030,
                   sky=((18, 24, 42), (40, 54, 78), (70, 84, 104)), sun=(96, 126, 168),
                   expo=1.06,
                   key=((255, 214, 170), (-0.52, 0.72, 0.46)),
                   fill=((165, 190, 255), (0.62, 0.30, 0.72), 0.35),
                   rim=((255, 196, 150), (0.35, 0.55, -0.76))),
    'dirt': dict(fog=(24, 32, 46), fogd=0.042,
                 sky=((10, 14, 24), (20, 28, 42), (34, 44, 60)), sun=(70, 92, 130),
                 expo=1.0,
                 key=((196, 214, 242), (-0.25, 0.85, 0.30)),
                 fill=((138, 158, 196), (0.5, 0.25, 0.6), 0.3),
                 rim=((210, 228, 250), (0.3, 0.5, -0.8))),
    'clearing': dict(fog=(28, 36, 50), fogd=0.034,
                     sky=((12, 17, 28), (24, 32, 48), (40, 50, 68)), sun=(80, 104, 142),
                     expo=0.95,
                     key=((210, 216, 200), (-0.4, 0.8, 0.4)),
                     fill=((130, 160, 200), (0.55, 0.3, 0.65), 0.3),
                     rim=((255, 190, 120), (0.2, 0.45, -0.85))),
    'stage6': dict(fog=(30, 26, 44), fogd=0.0,
                   sky=((36, 30, 52), (52, 44, 72), (66, 56, 88)), sun=(90, 80, 110),
                   expo=1.12,
                   key=((255, 240, 220), (-0.5, 0.7, 0.5)),
                   fill=((170, 200, 255), (0.6, 0.3, 0.7), 0.4),
                   rim=((255, 150, 200), (0.35, 0.55, -0.75))),
    'chapel': dict(fog=(40, 30, 22), fogd=0.0,
                   sky=((24, 18, 14), (34, 26, 18), (44, 34, 24)), sun=(60, 44, 26),
                   expo=1.12,
                   key=((255, 196, 128), (0.25, 0.55, 0.8)),
                   fill=((255, 170, 110), (0.6, 0.2, 0.6), 0.5),
                   rim=((255, 160, 90), (0.0, 0.5, -0.85))),
    'church': dict(fog=(60, 48, 38), fogd=0.004,
                   sky=((30, 26, 38), (44, 38, 52), (58, 48, 64)), sun=(90, 74, 54),
                   expo=1.08,
                   key=((255, 214, 160), (-0.45, 0.75, 0.45)),
                   fill=((190, 170, 200), (0.6, 0.3, 0.7), 0.4),
                   rim=((255, 180, 120), (0.35, 0.55, -0.75))),
}
_SEG_LOOK = {0: 'street', 1: 'street', 2: 'street', 3: 'street', 4: 'street',
             5: 'stage6', 6: 'street', 7: 'dirt', 8: 'clearing', 9: 'chapel', 10: 'church'}


class MotoEngine:
    def __init__(self, width, height):
        self.M = build_materials()
        self.groups, self.anchors = build_static_groups(self.M)
        self.renderer = R.Renderer(
            width, height, fov_deg=42.0, near=0.08, far=160.0,
            fog_color=(52, 64, 84), fog_density=0.03,
            sky_top=(18, 24, 42), sky_mid=(40, 54, 78), sky_bot=(70, 84, 104),
            sun_dir=(-0.4, 0.55, 0.35), sun_color=(96, 126, 168),
            exposure=1.06, gamma=1.0 / 2.2, shadow_size=1024, shadow_half=9.0, vignette=0.18)
        self.renderer.lights = [
            R.Light((-0.52, 0.72, 0.46), (255, 214, 170), 2.6, shadow=True),
            R.Light((0.62, 0.30, 0.72), (165, 190, 255), 0.8, wrap=0.35),
            R.Light((0.35, 0.55, -0.76), (255, 170, 110), 2.0, is_rim=True),
        ]
        self._seg = -1
        self._look = None
        self.scratch = make_scratch_overlay(width, height).arr[..., 3].astype(np.float32)

    def _apply_look(self, seg):
        look = _LOOKS[_SEG_LOOK[seg]]
        r = self.renderer
        r.fog_color = R.srgb_to_linear(np.array(look['fog'], float))
        r.fog_density = look['fogd']
        r.sky_top = R.srgb_to_linear(np.array(look['sky'][0], float))
        r.sky_mid = R.srgb_to_linear(np.array(look['sky'][1], float))
        r.sky_bot = R.srgb_to_linear(np.array(look['sky'][2], float))
        r.sun_color = R.srgb_to_linear(np.array(look['sun'], float))
        r.exposure = look['expo']
        (krgb, kdir), (frgb, fdir, fwrap), (rrgb, rdir) = look['key'], look['fill'], look['rim']
        r.lights[0].dir = np.asarray(kdir, float) / np.linalg.norm(kdir)
        r.lights[1].dir = np.asarray(fdir, float) / np.linalg.norm(fdir)
        r.lights[1].wrap = fwrap
        r.lights[2].dir = np.asarray(rdir, float) / np.linalg.norm(rdir)
        self._look_rgbs = (krgb, frgb, rrgb)
        self._seg = seg

    def render_frame(self, idx):
        t = min(idx / 30.0, 89.97)
        seg = seg_of(t)
        if seg != self._seg:
            self._apply_look(seg)
        ki, fi, ri = lighting_for_segment(seg, t)
        for light, rgb, inten in zip(self.renderer.lights, self._look_rgbs, (ki, fi, ri)):
            light.color = R.srgb_to_linear(np.array(rgb, float)) * float(inten)
        eye, tgt = camera_pose(t)
        self.renderer.set_camera(eye, tgt)
        opaque, trans = build_frame(t, self.groups, self.anchors, self.M,
                                    self.renderer.right, self.renderer.upv, self.renderer.fwd)
        casters = [(m, mm) for (m, mm) in opaque if getattr(m, 'cast_shadow', True)]
        img = self.renderer.render(opaque, trans, casters)
        pil = Image.fromarray(img)
        a = tunnel_alpha(t)
        if a > 0.01:
            arr = np.asarray(pil).astype(np.float32)
            al = (self.scratch * a)[..., None]
            arr = arr * (1 - 0.94 * al) + np.array([26.0, 34.0, 48.0], np.float32) * al * 0.7
            pil = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        return pil


_ENGINE = None


def _init_worker(w, h):
    global _ENGINE
    _ENGINE = MotoEngine(w, h)


def _render_one(args):
    idx, out_dir = args
    pil = _ENGINE.render_frame(idx)
    fname = f"f{idx:04d}.png" if out_dir.endswith('frames') or 'frame' in out_dir else f"t{idx / 30.0:.2f}.png"
    pil.save(os.path.join(out_dir, fname))
    return idx


def encode_final(frames_dir, audio_wav, out_mp4):
    import subprocess
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    cmd = [ffmpeg, '-y', '-framerate', '30', '-i', os.path.join(frames_dir, 'f%04d.png'),
           '-i', audio_wav, '-map', '0:v', '-map', '1:a',
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium',
           '-r', '30', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart',
           '-shortest', out_mp4]
    print(' '.join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    print(f"ENCODED {out_mp4} {os.path.getsize(out_mp4)} bytes", flush=True)


def main():
    import argparse, time
    ap = argparse.ArgumentParser()
    ap.add_argument('--scale', type=float, default=1.0)
    ap.add_argument('--start', type=int, default=0)
    ap.add_argument('--end', type=int, default=2700)
    ap.add_argument('--frames', type=str, default=None)
    ap.add_argument('--out-dir', type=str, default='/tmp/mframes')
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--stills', action='store_true', help='one still per segment mid')
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    w = int(1080 * args.scale); h = int(1920 * args.scale)
    if args.stills:
        idxs = []
        for i in range(11):
            mid = (SEGMENTS[i] + SEGMENTS[i + 1]) / 2
            idxs.append(int(mid * 30))
    elif args.frames:
        idxs = [int(x) for x in args.frames.split(',') if x.strip() != '']
    else:
        idxs = list(range(args.start, args.end))
    t0 = time.time()
    if args.workers > 1 and len(idxs) > 4:
        from multiprocessing import Pool
        with Pool(args.workers, initializer=_init_worker, initargs=(w, h)) as pool:
            done = 0
            for _ in pool.imap_unordered(_render_one, [(i, args.out_dir) for i in idxs], chunksize=2):
                done += 1
                if done % 30 == 0 or done == len(idxs):
                    el = time.time() - t0
                    print(f"[{done}/{len(idxs)}] {el:.1f}s eta {el / done * (len(idxs) - done):.0f}s", flush=True)
    else:
        _init_worker(w, h)
        for k, i in enumerate(idxs):
            _render_one((i, args.out_dir))
            if (k + 1) % 10 == 0 or k == 0:
                el = time.time() - t0
                print(f"[{k+1}/{len(idxs)}] frame {i} {el:.1f}s ({el/(k+1):.2f}s/frame)", flush=True)
    print(f"DONE {len(idxs)} frames in {time.time()-t0:.1f}s -> {args.out_dir}")


if __name__ == '__main__':
    main()




