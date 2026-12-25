"""film.py — montagem do filme: 12 planos, 684 quadros (22,8 s @30fps).
Uso:
  python film.py draft            -> 1 quadro de cada plano (folha de contato)
  python film.py shots S01 S02    -> todos os quadros dos planos indicados
  python film.py all              -> tudo, retomando de onde parou
"""
import bpy, bmesh, math, os, sys, time, json, random
from mathutils import Vector, Matrix

sys.path.insert(0, "/home/user/SAfa/build")
import lib_rig as LR
import lib_sets as LS

ROOT = "/home/user/SAfa"
FRAMES = f"{ROOT}/frames"
V = Vector
cos, sin, rad = math.cos, math.sin, math.radians
RES_X, RES_Y = 540, 960

# ---------------------------------------------------------------- utilidades
def wz(root, yaw, local):
    """converte alvo local (x direita, -y frente, z cima) para mundo."""
    lx, ly, lz = local
    c, s = cos(rad(yaw)), sin(rad(yaw))
    return (root[0] + c * lx + s * ly, root[1] - s * lx + c * ly, lz)


def make_pose(kind, root, yaw, **kw):
    """Pose base por variante; alvos em coordenadas locais do personagem."""
    p = dict(root=(root[0], root[1], 0.0), yaw=yaw)
    hips = kw.get('hips', 0.950)
    p['hips'] = (kw.get('hips_dx', 0.0), kw.get('hips_dy', 0.0), hips)
    p['hips_pitch'] = kw.get('hips_pitch', 0.0)
    p['hips_roll'] = kw.get('hips_roll', 0.0)
    p['hips_yaw'] = kw.get('hips_yaw', 0.0)
    p['spine_pitch'] = kw.get('spine_pitch', 0.0)
    p['chest_pitch'] = kw.get('chest_pitch', 0.0)
    p['chest_yaw'] = kw.get('chest_yaw', 0.0)
    p['head_pitch'] = kw.get('head_pitch', 0.0)
    p['head_yaw'] = kw.get('head_yaw', 0.0)
    p['head_roll'] = kw.get('head_roll', 0.0)
    p['brow'] = kw.get('brow', 0.0)
    p['mouth'] = kw.get('mouth', 0.0)
    p['eye'] = kw.get('eye', 1.0)
    p['look_x'] = kw.get('look_x', 0.0)
    p['look_z'] = kw.get('look_z', 0.0)
    p['tail'] = kw.get('tail', 0.0)
    p['curl_L'] = kw.get('curl_L', 0.2)
    p['curl_R'] = kw.get('curl_R', 0.2)
    p['hand_roll_L'] = kw.get('hand_roll_L', 0.0)
    p['hand_roll_R'] = kw.get('hand_roll_R', 0.0)
    p['hand_pitch_L'] = kw.get('hand_pitch_L', 0.0)
    p['hand_pitch_R'] = kw.get('hand_pitch_R', 0.0)
    p['elbow_pole_L'] = kw.get('elbow_pole_L', (-0.50, 0.80, -0.30))
    p['elbow_pole_R'] = kw.get('elbow_pole_R', (0.50, 0.80, -0.30))
    p['knee_pole_L'] = kw.get('knee_pole_L', (0.0, -1.0, 0.10))
    p['knee_pole_R'] = kw.get('knee_pole_R', (0.0, -1.0, 0.10))
    feet = kw.get('feet', ((-0.115, 0.02, 0.10), (0.115, 0.02, 0.10)))
    hands = kw.get('hands', ((-0.26, 0.0, hips - 0.01), (0.26, 0.0, hips - 0.01)))
    p['foot_L'] = wz(root, yaw, feet[0])
    p['foot_R'] = wz(root, yaw, feet[1])
    p['foot_yaw_L'] = kw.get('foot_yaw', (0.0, 0.0))[0]
    p['foot_yaw_R'] = kw.get('foot_yaw', (0.0, 0.0))[1]
    p['foot_pitch_L'] = kw.get('foot_pitch', (0.0, 0.0))[0]
    p['foot_pitch_R'] = kw.get('foot_pitch', (0.0, 0.0))[1]
    p['hand_L'] = wz(root, yaw, hands[0])
    p['hand_R'] = wz(root, yaw, hands[1])
    return p


def guard(root, yaw, sway=0.0, crouch=0.0, spread=1.0, hands_extra=0.0, **kw):
    """Base de luta: pés escalonados, mãos em guarda, tronco girado."""
    base = dict(
        hips=0.915 - crouch, hips_pitch=4, hips_yaw=-8, spine_pitch=6, chest_yaw=12,
        head_pitch=-3, head_yaw=-8, hips_dy=0.0,
        feet=((-0.115 * spread, -0.205 + sway * 0.5, 0.10), (0.125 * spread, 0.155 + sway * 0.5, 0.10)),
        foot_yaw=(20, -26),
        hands=((-0.165 - hands_extra, -0.255, 1.145 + crouch * 0.2),
               (0.075 + hands_extra, -0.195, 1.215 + crouch * 0.2)),
        curl_L=0.95, curl_R=0.92, brow=0.42, mouth=0.03, eye=0.92, look_z=0.1,
        elbow_pole_L=(-0.75, 0.35, -0.55), elbow_pole_R=(0.75, 0.35, -0.55),
        knee_pole_L=(0.0, -1.0, 0.45), knee_pole_R=(0.0, -1.0, 0.45),
    )
    base.update(kw)
    return make_pose('guard', root, yaw, **base)


def standing(root, yaw, **kw):
    base = dict(hips=0.950, brow=0.1, hands=((-0.235, -0.02, 0.90), (0.235, -0.02, 0.90)),
                feet=((-0.12, 0.02, 0.10), (0.12, 0.04, 0.10)))
    base.update(kw)
    return make_pose('stand', root, yaw, **base)


def fallen(root, yaw, side=1, **kw):
    base = dict(hips=0.20, hips_pitch=-78 * side, hips_roll=12 * side, chest_yaw=8,
                head_pitch=12, head_yaw=25 * side, eye=0.06, mouth=0.25, brow=-0.1,
                feet=((-0.10, 0.52, 0.10), (0.22, 0.40, 0.10)), foot_yaw=(60, 40),
                hands=((-0.42, 0.30, 0.16), (0.30, 0.46, 0.20)), curl_L=0.35, curl_R=0.5,
                elbow_pole_L=(-0.7, 0.2, 0.6), elbow_pole_R=(0.7, 0.2, 0.6))
    base.update(kw)
    return make_pose('fallen', root, yaw, **base)


def breathe(p, t, amp=1.0, freq=1.6):
    q = dict(p)
    dx = sin(t * freq * 2 * math.pi) * 0.010 * amp
    dz = sin(t * freq * 2 * math.pi + 0.4) * 0.006 * amp
    h = q['hips']
    q['hips'] = (h[0], h[1], h[2] + dz)
    q['chest_pitch'] = q.get('chest_pitch', 0) + dx * 40
    return q


# ------------------------------------------------------------------- câmera
class Cam:
    def __init__(self, ob):
        self.ob = ob

    def set(self, loc, target, lens, roll=0.0, shake=(0, 0), focus=None, fstop=0.0):
        d = V(target) - V(loc)
        q = d.to_track_quat('-Z', 'Y')
        e = q.to_euler()
        e.z += rad(roll)
        self.ob.location = V(loc) + V((shake[0], 0, shake[1]))
        self.ob.rotation_euler = e
        self.ob.data.lens = lens
        self.ob.data.dof.use_dof = fstop > 0
        if fstop > 0:
            self.ob.data.dof.focus_distance = focus if focus else d.length
            self.ob.data.dof.aperture_fstop = fstop


def handheld(t, seed=0, amp=1.0):
    return (sin(t * 7.1 + seed) * 0.004 + sin(t * 17.3 + seed * 2) * 0.0018) * amp, \
           (sin(t * 5.7 + seed * 1.7) * 0.0035 + sin(t * 13.1 + seed) * 0.0015) * amp


# ------------------------------------------------------------------- efeitos
def streak(coll, mat, name):
    bm = bmesh.new(); LR.bm_box(bm, (0.012, 0.55, 0.012), (0, 0, 0))
    ob = LR.new_obj(name, bm, mat, coll, smooth_shade=False)
    ob.hide_render = True
    return ob


def add_fx(coll):
    m = LR.mat_mix("fx.streak", (1, 1, 1), 0.4, emit=(1.0, 0.96, 0.90), emit_str=9.0)
    m2 = LR.mat_mix("fx.ring", (1, 1, 1), 0.4, emit=(1.0, 0.55, 0.25), emit_str=12.0)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    rings = []
    for i in range(2):
        ob = LR.new_obj(f"fx_ring{i}", bm.copy() if False else bmesh.new(), m2, coll, smooth_shade=False)
        rings.append(ob)
    fx = dict(streaks=[streak(coll, m, f"fx_s{i}") for i in range(6)], rings=rings)
    return fx


def fx_streaks(fx, cam_pos, centre, phase, count=5, length=0.55):
    """Traços de velocidade ao redor do centro do golpe (2-3 quadros)."""
    for i, ob in enumerate(fx['streaks']):
        if i >= count:
            ob.hide_render = True
            continue
        a = i / max(1, count) * math.pi * 2 + phase
        off = V((math.cos(a) * 0.30, math.sin(a) * 0.18, math.sin(a * 1.7) * 0.22))
        ob.location = V(centre) + off
        d = (V(centre) - V(cam_pos))
        ob.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        ob.scale = (1, length / 0.55, 1)
        ob.hide_render = False


def fx_clear(fx):
    for ob in fx['streaks'] + fx['rings']:
        ob.hide_render = True


# ------------------------------------------------------------------- cenas
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 10
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.06
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.max_bounces = 3
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 2
    sc.cycles.transparent_max_bounces = 4
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.use_fast_gi = False
    sc.cycles.sample_clamp_indirect = 4.0
    sc.render.resolution_x = RES_X
    sc.render.resolution_y = RES_Y
    sc.render.resolution_percentage = 100
    sc.render.use_persistent_data = True
    sc.render.threads_mode = 'AUTO'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.compression = 30
    try:
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'AgX - Punchy'
    except Exception:
        pass
    sc.view_settings.exposure = 0.15
    cam_data = bpy.data.cameras.new("CAM")
    cam_data.sensor_fit = 'VERTICAL'
    cam_data.sensor_height = 24.0
    cam = bpy.data.objects.new("CAM", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, Cam(cam)


ENVS = {'A': LS.build_dojo, 'B': LS.build_rooftop, 'C': LS.build_mirror_room}


def setup_shot(env):
    sc, cam = reset_scene()
    info = ENVS[env]()
    fx = add_fx(info['coll'])
    return sc, cam, info, fx


# ============================================================ personagens
KAI_BODY = (0.048, 0.048, 0.056)
KAI_ACC = (0.82, 0.10, 0.13)
OPP = {
    'a1': ((0.235, 0.090, 0.640), (0.14, 0.05, 0.40)),
    'a2': ((0.030, 0.290, 0.135), (0.02, 0.18, 0.09)),
    'a3': ((0.330, 0.235, 0.070), (0.20, 0.14, 0.03)),
    'a4': ((0.250, 0.260, 0.290), (0.14, 0.15, 0.17)),
    'a5': ((0.450, 0.100, 0.050), (0.26, 0.06, 0.03)),
    'a6': ((0.070, 0.140, 0.620), (0.04, 0.08, 0.38)),
    'a7': ((0.120, 0.120, 0.140), (0.07, 0.07, 0.08)),
}


def add_char(coll, name, root, body, accent, detailed=False, band=True, scale=1.0, shoulders=1.12):
    return LR.Stickman(name, root=root, body=body, accent=accent, coll=coll,
                       detailed_hands=detailed, band=band, scale=scale, shoulders=shoulders)


def yaw_to(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    return math.degrees(math.atan2(-dx, -dy))


# =================================================================== PLANOS
def setup_S01(sc, cam, info, fx):
    k = add_char(info['coll'], "kai", (0, 0), KAI_BODY, KAI_ACC, detailed=True)
    k.pose(standing((0, 0), 14, eye=0.06, brow=0.1, mouth=0.0, head_pitch=2))
    return dict(kai=k)


def upd_S01(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    e_open = LR.tween({'v': 0.06}, {'v': 1.0}, min(1, max(0, (t - 0.28) / 0.34)), 'out')['v']
    p = standing((0, 0), 14,
                 eye=e_open, brow=0.15 + 0.5 * min(1, max(0, (t - 0.5) / 0.5)),
                 mouth=0.03 + 0.05 * t, head_pitch=2 - 3.0 * min(1, t / 0.7),
                 look_z=0.05 + 0.12 * min(1, t / 0.8),
                 hands=((-0.235, -0.02, 0.90), (0.235, -0.02, 0.90)))
    p = breathe(p, t, 1.6, 1.1)
    ctx['kai'].pose(p)
    press = LR.tween({'v': 0.0}, {'v': 1.0}, t, 'in2')['v']
    e = ctx['kai'].eye_world
    cam.set((e.x + 0.075 - 0.02 * press, e.y - 1.06 + 0.08 * press, e.z - 0.035),
            (e.x, e.y + 0.02, e.z - 0.002), 62, shake=handheld(t, 3, 0.8), fstop=5.6)


def _s02_pos(i):
    """Kai em (0,-0.55); 7 oponentes em arco atrás dele (todos no quadro)."""
    kai = (0.0, -0.55)
    a = math.radians(-68 + i * (136 / 6))
    return (kai[0] + 2.15 * math.sin(a), kai[1] + 2.15 * math.cos(a))


def setup_S02(sc, cam, info, fx):
    k = add_char(info['coll'], "kai", (0, -0.55), KAI_BODY, KAI_ACC, detailed=True)
    k.pose(guard((0, -0.55), 175))
    ops = {}
    for i, (nm, col) in enumerate(OPP.items()):
        x, y = _s02_pos(i)
        ops[nm] = add_char(info['coll'], nm, (x, y), col[0], col[1])
        ops[nm].pose(guard((x, y), yaw_to((x, y), (0, -0.55))))
    return dict(kai=k, ops=ops)


def upd_S02(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    k = ctx['kai']
    k.pose(breathe(guard((0, -0.55), 175, crouch=0.01), t, 0.8, 1.2))
    for i, (nm, ob) in enumerate(ctx['ops'].items()):
        x, y = _s02_pos(i)
        yaw = yaw_to((x, y), (0, -0.55))
        ob.pose(breathe(guard((x, y), yaw, sway=0.004 * i), t + i * 0.13, 1.1, 1.4))
    cam.set((-2.35 - 0.15 * t, -3.55, 1.70 + 0.22 * t), (0.05, 0.45, 1.12), 22,
            shake=handheld(t, 11, 1.0), fstop=0)


def setup_S03(sc, cam, info, fx):
    k = add_char(info['coll'], "kai", (0, 0), KAI_BODY, KAI_ACC, detailed=True)
    k.pose(standing((0, 0), 24))
    return dict(kai=k)


def upd_S03(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    curl = LR.tween({'v': 1.0}, {'v': 0.04}, min(1, max(0, (t - 0.18) / 0.62)), 'inout')['v']
    p = standing((0, 0), 26,
                 hips=0.945, chest_yaw=6, head_pitch=-8, head_yaw=-18, brow=0.2,
                 mouth=0.05, look_z=-0.2, look_x=0.3,
                 hands=((-0.30, -0.05, 0.90), (0.205, -0.395, 1.235)),
                 curl_R=curl, curl_L=0.25,
                 hand_roll_R=118 - 26 * (1 - curl), hand_pitch_R=-16,
                 elbow_pole_R=(0.80, 0.30, -0.45))
    ctx['kai'].pose(breathe(p, t, 1.2, 1.0))
    h = ctx['kai'].hand_world['R']
    orb = LR.tween({'v': 0.26}, {'v': 0.12}, t, 'inout')['v']
    cam.set((h.x + 0.30 + orb, h.y - 0.62, h.z + 0.46), (h.x - 0.04, h.y + 0.06, h.z - 0.04), 48,
            shake=handheld(t, 5, 0.5), fstop=8.0)


def setup_S04(sc, cam, info, fx):
    k = add_char(info['coll'], "kai", (0, -0.1), KAI_BODY, KAI_ACC, detailed=True)
    k.pose(guard((0, -0.1), 6))
    ops = {}
    for i, (nm, col) in enumerate(OPP.items()):
        a = -math.pi / 2 + (i / 7) * math.pi * 2
        x, y = math.cos(a) * 1.85, math.sin(a) * 1.85 + 0.1
        ops[nm] = add_char(info['coll'], nm, (x, y), col[0], col[1])
    return dict(kai=k, ops=ops)


def upd_S04(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    step = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.25) / 0.5)), 'inout')['v']
    ctx['kai'].pose(breathe(guard((0, -0.1), 6, crouch=0.02 + 0.02 * step), t, 0.9, 1.1))
    for i, (nm, ob) in enumerate(ctx['ops'].items()):
        a = -math.pi / 2 + (i / 7) * math.pi * 2
        r = 1.85 - 0.42 * step
        x, y = math.cos(a) * r, math.sin(a) * r + 0.1
        yaw = yaw_to((x, y), (0, -0.1))
        st = step if i % 2 == 0 else max(0.0, step * 1.15 - 0.15)
        p = guard((x, y), yaw, sway=-0.02 * st, crouch=0.02)
        p['foot_L'] = wz((x, y), yaw, (-0.135, -0.27 - 0.16 * st, 0.10 + 0.05 * abs(sin(st * math.pi))))
        p['foot_R'] = wz((x, y), yaw, (0.155, 0.215 - 0.18 * st, 0.10 + 0.05 * abs(sin(st * math.pi))))
        ob.pose(breathe(p, t + i * 0.11, 1.0, 1.3))
    cam.set((1.15 - 0.18 * t, -3.90, 0.70 + 0.05 * t), (0.0, 0.20, 1.06), 21,
            shake=handheld(t, 21, 1.1), fstop=0)


def setup_S05(sc, cam, info, fx):
    kk = add_char(info['coll'], "kai", (-0.26, -0.05), KAI_BODY, KAI_ACC, detailed=True)
    a1 = add_char(info['coll'], "a1", (0.30, 0.42), OPP['a1'][0], OPP['a1'][1])
    return dict(kai=kk, a1=a1)


def upd_S05(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    kai = ctx['kai']
    a1 = ctx['a1']
    # A1: jab; Kai: desvio com a palma
    jab = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.05) / 0.22)), 'out')['v']
    ret = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.40) / 0.40)), 'inout')['v']
    jab = jab * (1 - ret * 0.75)
    a1r = (0.30, 0.42)
    yaw1 = yaw_to(a1r, (-0.26, -0.05))
    p1 = guard(a1r, yaw1, crouch=0.03 + 0.02 * jab)
    chin = (-0.26 + 0.02, -0.05 - 0.16, 1.44)
    reach = (0.30 + (-0.26 - 0.30) * 0.72 * jab, 0.42 + (-0.05 - 0.42) * 0.72 * jab, 1.44)
    p1['hand_R'] = (reach[0], reach[1], reach[2] - 0.02 * (1 - jab))
    p1['hand_L'] = (0.30 + 0.06, 0.42 - 0.12, 1.24)
    p1['chest_yaw'] = 13 + 26 * jab
    p1['hips_yaw'] = -9 + 14 * jab
    p1['spine_pitch'] = 7 + 8 * jab
    p1['head_pitch'] = -3 - 4 * jab
    p1['brow'] = 0.5 + 0.4 * jab
    p1['mouth'] = 0.1 + 0.25 * jab
    p1['foot_L'] = wz(a1r, yaw1, (-0.135, -0.27 - 0.16 * jab, 0.10))
    a1.pose(p1)
    # Kai desvia: palma encontra o antebraço de A1
    par = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.16) / 0.18)), 'out')['v']
    par = par * (1 - LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.55) / 0.35)), 'inout')['v'] * 0.8)
    kaip = guard((-0.26, -0.05), 118, crouch=0.02, spread=1.0)
    contact = (0.055, 0.20, 1.35)
    kaip['hand_L'] = (-0.26 + (-0.42) * par + 0.02, -0.05 + 0.28 * par * 0.55, 1.30 - 0.02 * par)
    kaip['hand_L'] = (contact[0] * par + (-0.26 - 0.16) * (1 - par),
                      contact[1] * par + (-0.05 - 0.30) * (1 - par),
                      contact[2] * par + 1.22 * (1 - par))
    kaip['hand_R'] = (contact[0] + 0.16, contact[1] - 0.10, 1.18)
    kaip['curl_L'] = 0.9 - 0.75 * par
    kaip['hand_roll_L'] = -40 * par
    kaip['chest_yaw'] = 13 + 16 * par
    kaip['hips_yaw'] = -9 - 12 * par
    kaip['head_yaw'] = -9 - 8 * par
    kaip['head_pitch'] = -3 + 3 * par
    kaip['brow'] = 0.42 + 0.35 * par
    kaip['eye'] = 0.92 - 0.2 * par
    kai.pose(breathe(kaip, t, 0.8, 1.5))
    if 0.20 < t < 0.36:
        fx_streaks(fx, (-1.6, -2.2, 1.4), (0.06, 0.18, 1.36), t * 9, count=4, length=0.5)
    cam.set((-1.55, -2.35, 1.42), (0.02, 0.20, 1.24), 28,
            shake=handheld(t, 33, 0.9) if t < 0.3 else (handheld(t, 33, 2.4) if t < 0.42 else handheld(t, 33, 0.9)),
            fstop=5.6)


def setup_S06(sc, cam, info, fx):
    kk = add_char(info['coll'], "kai", (-0.22, -0.06), KAI_BODY, KAI_ACC, detailed=True)
    a1 = add_char(info['coll'], "a1", (0.34, 0.40), OPP['a1'][0], OPP['a1'][1])
    return dict(kai=kk, a1=a1)


def upd_S06(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    kai, a1 = ctx['kai'], ctx['a1']
    wind = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.02) / 0.18)), 'in2')['v']
    hit = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.22) / 0.10)), 'out')['v']
    fall = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.30) / 0.42)), 'in2')['v']
    settle = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.72) / 0.28)), 'out2')['v']
    # Kai: mesmo jab de A1 (cópia)
    kaip = guard((-0.22, -0.06), yaw_to((-0.22, -0.06), (0.34, 0.40)) + 8, crouch=0.02 + 0.02 * wind)
    chest_a1 = (0.34 - 0.10, 0.40 - 0.16, 1.30)
    kaip['hand_R'] = (((-0.22 + 0.02) * (1 - wind) + chest_a1[0] * wind * hit + (-0.28) * (1 - hit) * wind),
                      ((-0.06 - 0.24) * (1 - wind) + chest_a1[1] * wind * hit + (-0.06) * (1 - hit) * wind),
                      (1.20 * (1 - hit * wind) + 1.30 * hit * wind))
    kaip['chest_yaw'] = 13 + 30 * hit
    kaip['hips_yaw'] = -9 + 16 * hit
    kaip['spine_pitch'] = 7 + 6 * hit
    kaip['brow'] = 0.5 + 0.4 * hit
    kaip['mouth'] = 0.05 + 0.3 * hit
    kaip['curl_R'] = 0.95
    kaip['foot_L'] = wz((-0.22, -0.06), kaip['yaw'], (-0.135, -0.34 * wind, 0.10))
    kai.pose(breathe(kaip, t, 1.0, 1.6))
    # A1: reação + queda
    a1r = (0.34 + 0.30 * fall, 0.40 + 0.34 * fall)
    yaw1 = yaw_to((0.34, 0.40), (-0.22, -0.06))
    if fall < 0.5:
        p1 = guard(a1r, yaw1, crouch=0.02 + 0.05 * hit)
        p1['hips_pitch'] = 5 - 26 * hit * fall * 2
        p1['head_pitch'] = -3 - 22 * hit
        p1['chest_yaw'] = 13 - 20 * hit
        p1['mouth'] = 0.1 + 0.5 * hit
        p1['eye'] = 0.9 - 0.55 * hit
        p1['hand_L'] = (0.34 - 0.30 * hit, 0.40 - 0.30 * hit, 1.30 + 0.10 * hit)
        p1['hand_R'] = (0.34 + 0.30 * hit, 0.40 - 0.22 * hit, 1.22)
    else:
        p1 = fallen(a1r, yaw1 + 20, side=1)
        p1 = LR.tween(p1, fallen((a1r[0] + 0.10, a1r[1] + 0.14), yaw1 + 26, side=1), settle * 0.35)
    a1.pose(p1)
    if 0.22 < t < 0.37:
        fx_streaks(fx, (0.7, -2.1, 1.3), (0.24, 0.24, 1.32), t * 11, count=5, length=0.62)
    punch = 1 + 0.10 * (hit - LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.32) / 0.4)), 'out2')['v'])
    cam.set((0.10, -3.05, 1.16), (0.14, 0.28, 1.05), 29 * punch,
            shake=handheld(t, 41, 1.0) if not (0.22 < t < 0.40) else (handheld(t, 41, 5.5)),
            fstop=5.6)


def setup_S07(sc, cam, info, fx):
    kk = add_char(info['coll'], "kai", (-0.30, -0.10), KAI_BODY, KAI_ACC, detailed=True)
    a3 = add_char(info['coll'], "a3", (0.34, 0.40), OPP['a3'][0], OPP['a3'][1])
    return dict(kai=kk, a1=a3)


def upd_S07(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    kai, a3 = ctx['kai'], ctx['a1']
    wind = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.0) / 0.26)), 'in2')['v']
    kick = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.26) / 0.14)), 'out')['v']
    fly = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.40) / 0.45)), 'out2')['v']
    kroot = (-0.30, -0.10)
    yaw = yaw_to(kroot, (0.34, 0.40))
    p = guard(kroot, yaw - 20 * wind, crouch=0.03, spread=1.05)
    p['hips'] = (0.0, 0.0, 0.925 - 0.03 * wind)
    p['hips_yaw'] = -9 - 46 * kick
    p['chest_yaw'] = 13 + 30 * kick - 20 * wind
    p['hips_roll'] = 16 * kick
    p['head_yaw'] = -9 + 30 * kick
    p['foot_R'] = (kroot[0] + (0.155 * (1 - kick) + (0.34 - kroot[0]) * 0.86 * kick),
                   kroot[1] + (0.215 * (1 - kick) + (0.40 - kroot[1]) * 0.86 * kick),
                   0.10 + (1.22 - 0.10) * kick * (1 - fly * 0.30))
    p['foot_L'] = (kroot[0] - 0.14, kroot[1] + 0.05, 0.10 + 0.16 * kick)
    p['foot_pitch_R'] = 26 * kick
    p['hand_L'] = (kroot[0] - 0.30, kroot[1] - 0.06, 1.16 + 0.06 * kick)
    p['hand_R'] = (kroot[0] + 0.34, kroot[1] - 0.16, 1.34)
    p['brow'] = 0.5 + 0.4 * kick
    p['mouth'] = 0.05 + 0.45 * kick
    p['eye'] = 0.92 - 0.35 * kick
    kai.pose(breathe(p, t, 0.9, 2.0))
    a3r = (0.34 + 0.85 * fly, 0.40 + 0.75 * fly)
    yaw3 = yaw_to((0.34, 0.40), kroot)
    if fly < 0.35:
        p3 = guard(a3r, yaw3, crouch=0.03)
        p3['hips_pitch'] = 5
        p3['hand_L'] = (0.34 - 0.20, 0.40 - 0.24, 1.30)
        p3['hand_R'] = (0.34 + 0.24, 0.40 - 0.16, 1.24)
        p3['mouth'] = 0.15 + 0.4 * kick
        p3['eye'] = 0.9 - 0.4 * kick
        p3['head_pitch'] = -3 - 14 * kick
    else:
        p3 = fallen((a3r[0] + 0.25, a3r[1] + 0.18), yaw3 + 40, side=-1)
    a3.pose(p3)
    if 0.27 < t < 0.42:
        fx_streaks(fx, (1.6, -2.6, 1.5), (0.22, 0.28, 1.24), t * 13, count=6, length=0.75)
    cam.set((1.45, -3.15, 0.86 + 0.12 * t), (0.10, 0.30, 1.02 + 0.10 * kick), 23,
            shake=handheld(t, 51, 1.2) if not (0.28 < t < 0.46) else handheld(t, 51, 6.0),
            fstop=0)


def setup_S08(sc, cam, info, fx):
    kk = add_char(info['coll'], "kai", (-0.18, -0.15), KAI_BODY, KAI_ACC, detailed=True)
    a4 = add_char(info['coll'], "a4", (0.36, 0.55), OPP['a4'][0], OPP['a4'][1])
    a4.pose(fallen((0.36, 0.55), 40, side=1))
    return dict(kai=kk, a1=a4)


def upd_S08(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    kai, a4 = ctx['kai'], ctx['a1']
    jump = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.0) / 0.34)), 'out2')['v']
    drop = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.34) / 0.16)), 'in2')['v']
    ground = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.50) / 0.50)), 'out2')['v']
    kroot = (-0.18 + 0.42 * jump * (1 - drop), -0.15 + 0.52 * jump * (1 - drop))
    z = 0.925 + 0.52 * jump - 0.52 * drop
    p = guard(kroot, yaw_to((-0.18, -0.15), (0.36, 0.55)), crouch=0.0)
    p['hips'] = (0.0, 0.0, max(0.55, z))
    p['hips_pitch'] = 5 + 18 * drop
    p['spine_pitch'] = 7 + 12 * drop
    p['foot_L'] = (kroot[0] - 0.16, kroot[1] - 0.30 + 0.10 * jump, max(0.10, z - 0.74))
    p['foot_R'] = (kroot[0] + 0.18, kroot[1] - 0.10, max(0.10, z - 0.66))
    p['foot_pitch_L'] = 24 * jump
    elb = (0.36 - 0.06, 0.55 - 0.10, 1.02)
    p['hand_R'] = (elb[0] * drop + (kroot[0] + 0.30) * (1 - drop),
                   elb[1] * drop + (kroot[1] - 0.22) * (1 - drop),
                   elb[2] * drop + (max(0.55, z) + 0.30) * (1 - drop))
    p['hand_L'] = (kroot[0] - 0.30, kroot[1] - 0.22, max(0.55, z) + 0.28)
    p['elbow_pole_R'] = (0.25, 0.92, 0.30)
    p['brow'] = 0.55 + 0.35 * drop
    p['mouth'] = 0.05 + 0.5 * drop
    p['eye'] = 0.95 - 0.4 * drop
    p['curl_R'] = 0.9
    kai.pose(p)
    # A4: em guarda até o cotovelo acertar (t=0.50), depois desaba
    crumple = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.50) / 0.16)), 'in2')['v']
    p4s = guard((0.36, 0.55), yaw_to((0.36, 0.55), (-0.18, -0.15)), crouch=0.03)
    p4s['eye'] = 0.92 - 0.75 * crumple
    p4s['brow'] = 0.42 + 0.30 * crumple
    p4s['mouth'] = 0.05 + 0.45 * crumple
    p4f = fallen((0.40, 0.62), 44, side=1, mouth=0.55, eye=0.05)
    p4 = LR.tween(p4s, p4f, crumple) if crumple > 0 else p4s
    a4.pose(p4)
    if 0.49 < t < 0.62:
        fx_streaks(fx, (0.9, -2.4, 1.5), (0.38, 0.50, 1.05), t * 17, count=5, length=0.5)
    cam.set((0.55, -3.35, 1.42 - 0.14 * ground), (0.10, 0.38, 1.12 - 0.16 * ground), 24,
            shake=handheld(t, 61, 1.1) if not (0.50 < t < 0.64) else handheld(t, 61, 6.5),
            fstop=0)


def setup_S09(sc, cam, info, fx):
    k = add_char(info['coll'], "kai", (0.05, -0.25), KAI_BODY, KAI_ACC, detailed=True)
    ops = {}
    spots = [(-1.75, 0.45, 20), (-0.55, 1.55, -35), (1.35, 1.05, 120), (2.05, -0.55, 200),
             (-2.15, -1.25, 65), (0.95, -1.85, 250), (-0.95, -2.05, 140)]
    for i, (nm, col) in enumerate(OPP.items()):
        x, y, yaw = spots[i]
        ops[nm] = add_char(info['coll'], nm, (x, y), col[0], col[1])
    return dict(kai=k, ops=ops)


def upd_S09(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    spots = [(-1.75, 0.45, 20), (-0.55, 1.55, -35), (1.35, 1.05, 120), (2.05, -0.55, 200),
             (-2.15, -1.25, 65), (0.95, -1.85, 250), (-0.95, -2.05, 140)]
    k = ctx['kai']
    p = standing((0.05, -0.25), 172, hips=0.95 - 0.012 * abs(sin(t * 2.2 * math.pi)),
                 chest_pitch=3 + 2 * sin(t * 2.2 * math.pi), head_pitch=-6, head_yaw=-8,
                 brow=0.15, mouth=0.12, eye=0.8,
                 hands=((-0.26, 0.02, 0.90), (0.26, 0.02, 0.90)))
    p['tail'] = 14 * sin(t * 6.0)
    k.pose(p)
    for i, (nm, ob) in enumerate(ctx['ops'].items()):
        x, y, yaw = spots[i]
        ob.pose(fallen((x, y), yaw, side=1 if i % 2 else -1,
                       mouth=0.15 + 0.06 * sin(t * 3 + i), eye=0.05))
    cam.set((2.45 - 0.45 * t, -4.05 + 0.35 * t, 1.10 + 0.05 * t), (0.05, 0.35, 1.00), 21,
            shake=handheld(t, 71, 0.8), fstop=0)


def setup_S10(sc, cam, info, fx):
    """Duelo final no dojo: o duplo (faixa cinza) se levanta no fundo."""
    k = add_char(info['coll'], "kai", (-0.6, -0.25), KAI_BODY, KAI_ACC, detailed=True)
    r = add_char(info['coll'], "refl", (-0.55, 0.95), (0.030, 0.030, 0.036), (0.30, 0.30, 0.33),
                 detailed=False, band=True)
    return dict(kai=k, refl=r)


def upd_S10(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    kai, refl = ctx['kai'], ctx['refl']
    p = standing((-0.6, -0.25), 205, hips=0.95, head_pitch=-6, brow=0.30 + 0.45 * t,
                 mouth=0.04 + 0.16 * t, eye=0.85,
                 hands=((-0.24, -0.02, 0.92), (0.24, -0.02, 0.92)))
    p['tail'] = 5 * sin(t * 4)
    p['head_yaw'] = -6 - 6 * t
    kai.pose(breathe(p, t, 1.1, 1.3))
    rise = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.22) / 0.34)), 'inout')['v']
    q = standing((-0.55, 0.95), 25, hips=0.44 + 0.475 * rise, eye=0.04 + 0.96 * rise,
                 brow=0.05 + 0.55 * rise, mouth=0.08,
                 hands=((-0.23, 0.0, 0.62 + 0.28 * rise), (0.23, 0.0, 0.62 + 0.28 * rise)))
    # de joelhos -> em pé, pés sempre no chão (sem levitar)
    q['hips_pitch'] = -16 * (1 - rise)
    q['spine_pitch'] = 26 * (1 - rise)
    q['head_pitch'] = -30 * (1 - rise) - 4 * rise
    q['head_yaw'] = 10 * (1 - rise)
    q['foot_L'] = wz((-0.55, 0.95), 25, (-0.13, 0.10, 0.10))
    q['foot_R'] = wz((-0.55, 0.95), 25, (0.13, 0.16, 0.10))
    q['knee_pole_L'] = (0.15, -1.0, 0.85)
    q['knee_pole_R'] = (0.15, -1.0, 0.85)
    refl.pose(q)
    cam.set((-2.62 - 0.10 * t, -2.08, 1.74), (-0.48, 0.55, 1.18), 24,
            shake=handheld(t, 81, 1.6), fstop=5.6, roll=-1.5)


def setup_S11(sc, cam, info, fx):
    k = add_char(info['coll'], "kai", (-0.6, -0.25), KAI_BODY, KAI_ACC, detailed=True)
    r = add_char(info['coll'], "refl", (-0.55, 0.95), (0.030, 0.030, 0.036), (0.30, 0.30, 0.33),
                 detailed=False, band=True)
    return dict(kai=k, refl=r)


def upd_S11(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    kai, refl = ctx['kai'], ctx['refl']
    raise_ = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, t / 0.18)), 'out')['v']
    punch = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.34) / 0.13)), 'out')['v']
    ret = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.50) / 0.20)), 'inout')['v']
    frozen = min(1, max(0, (t - 0.78) / 0.05))
    punch = punch * (1 - ret * 0.82)
    p = guard((-0.6, -0.25), 205, crouch=0.02, spread=1.05)
    p['hand_R'] = (-0.6 + 0.30 * punch + 0.06, -0.25 + 0.42 * punch, 1.30 + 0.08 * punch)
    p['hand_L'] = (-0.6 + 0.20, -0.25 - 0.20, 1.22 + 0.05 * raise_)
    p['chest_yaw'] = 12 + 20 * punch
    p['hips_yaw'] = -8 + 10 * punch
    p['spine_pitch'] = 6 + 5 * punch
    p['head_pitch'] = -3 - 7 * punch
    p['brow'] = 0.45 + 0.45 * punch
    p['mouth'] = 0.10 + 0.40 * punch
    p['eye'] = 0.85 - 0.30 * punch
    p['foot_L'] = wz((-0.6, -0.25), 205, (-0.13, -0.26 * (1 - punch * 0.5), 0.10))
    kai.pose(breathe(p, t, 1.0, 1.6))
    q = guard((-0.55, 0.95), 25, crouch=0.02, spread=1.05)
    q['hand_R'] = (-0.55 - 0.30 * punch - 0.06, 0.95 - 0.42 * punch, 1.30 + 0.08 * punch)
    q['hand_L'] = (-0.55 - 0.20, 0.95 + 0.20, 1.22 + 0.05 * raise_)
    q['chest_yaw'] = 12 + 20 * punch
    q['hips_yaw'] = -8 + 10 * punch
    q['spine_pitch'] = 6 + 5 * punch
    q['head_pitch'] = -3 - 7 * punch
    q['brow'] = 0.45 + 0.45 * punch
    q['mouth'] = 0.10 + 0.40 * punch
    q['eye'] = 0.85 - 0.30 * punch - 0.80 * frozen
    q['head_yaw'] = -8 - 14 * frozen
    q['hips'] = (0.0, 0.0, 0.915 + 0.005 * sin(t * 9) * (1 - frozen))
    refl.pose(q)
    if 0.34 < t < 0.48:
        fx_streaks(fx, (-2.4, -1.4, 1.5), (-0.30, 0.55, 1.28), t * 19, count=4, length=0.55)
    cam.set((-2.95 - 0.18 * t, -2.15, 1.56), (-0.45, 0.45, 1.20), 22,
            shake=handheld(t, 91, 1.2) if not (0.35 < t < 0.48) else handheld(t, 91, 5.0),
            fstop=6.0)


def setup_S12(sc, cam, info, fx):
    k = add_char(info['coll'], "kai", (0, 0), KAI_BODY, KAI_ACC, detailed=True)
    k.pose(standing((0, 0), 14, eye=1.0))
    return dict(kai=k)


def upd_S12(f, n, ctx, cam, info, fx):
    t = f / max(1, n - 1)
    fx_clear(fx)
    close = LR.tween({'v': 0.0}, {'v': 1.0}, min(1, max(0, (t - 0.55) / 0.40)), 'inout')['v']
    # termina EXATAMENTE no estado inicial do S01 (loop perfeito)
    p = standing((0, 0), 14, eye=1.0 - 0.94 * close, brow=0.65 - 0.50 * close,
                 mouth=0.08 - 0.05 * close, head_pitch=-1 + 3 * close,
                 look_z=0.15 - 0.10 * close,
                 hands=((-0.235, -0.02, 0.90), (0.235, -0.02, 0.90)))
    ctx['kai'].pose(breathe(p, t - 1.0, 1.2, 1.1))
    e = ctx['kai'].eye_world
    cam.set((e.x + 0.075, e.y - 1.06, e.z - 0.035), (e.x, e.y + 0.02, e.z - 0.002), 62,
            shake=handheld(t - 1.0, 3, 0.8), fstop=5.6)


SHOTS = [
    ('S01', 0, 57, 'A', setup_S01, upd_S01),
    ('S02', 57, 102, 'A', setup_S02, upd_S02),
    ('S03', 102, 168, 'A', setup_S03, upd_S03),
    ('S04', 168, 237, 'A', setup_S04, upd_S04),
    ('S05', 237, 297, 'A', setup_S05, upd_S05),
    ('S06', 297, 348, 'A', setup_S06, upd_S06),
    ('S07', 348, 384, 'B', setup_S07, upd_S07),
    ('S08', 384, 426, 'B', setup_S08, upd_S08),
    ('S09', 426, 510, 'B', setup_S09, upd_S09),
    ('S10', 510, 558, 'A', setup_S10, upd_S10),
    ('S11', 558, 648, 'A', setup_S11, upd_S11),
    ('S12', 648, 684, 'A', setup_S12, upd_S12),
]
TOTAL_FRAMES = SHOTS[-1][2]


def render_shot(sid, f0, f1, env, setup, update, samples=10, only=None, outdir=None, step=1):
    outdir = outdir or f"{FRAMES}/{sid}"
    os.makedirs(outdir, exist_ok=True)
    sc, cam, info, fx = setup_shot(env)
    sc.cycles.samples = samples
    ctx = setup(sc, cam, info, fx)
    n = f1 - f0
    frames = [only] if only is not None else list(range(0, n, step))
    t0 = time.time()
    done = 0
    for i in frames:
        path = f"{outdir}/f{i:04d}.png"
        if only is None and os.path.exists(path):
            continue
        t = time.time()
        update(i, n, ctx, cam, info, fx)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        done += 1
        el = time.time() - t
        print(f"[{sid}] f{i:04d}/{n} {el:.1f}s (total {(time.time()-t0)/max(1,done):.1f}s/q)", flush=True)
    return outdir


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "draft"
    if mode == "draft":
        os.makedirs(f"{ROOT}/draft", exist_ok=True)
        for sid, f0, f1, env, setup, update in SHOTS:
            n = f1 - f0
            pick = int(n * 0.45)
            render_shot(sid, f0, f1, env, setup, update, samples=6, only=pick,
                        outdir=f"{ROOT}/draft")
            os.rename(f"{ROOT}/draft/f{pick:04d}.png", f"{ROOT}/draft/{sid}.png")
    elif mode == "shots":
        for want in sys.argv[2:]:
            for sid, f0, f1, env, setup, update in SHOTS:
                if sid == want:
                    render_shot(sid, f0, f1, env, setup, update, samples=int(os.environ.get("SPP", 10)))
    elif mode == "all":
        for sid, f0, f1, env, setup, update in SHOTS:
            render_shot(sid, f0, f1, env, setup, update, samples=int(os.environ.get("SPP", 10)), step=int(os.environ.get("STEP", 1)))
