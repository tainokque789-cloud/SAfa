"""lib_sets.py — cenários 3D (frente / meio / fundo) para os 3 ambientes do filme."""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
import lib_rig as LR

V = Vector
rx, ry, rz = LR.rx, LR.ry, LR.rz


def box(name, size, pos, mat, coll, rot=(0, 0, 0)):
    bm = bmesh.new(); LR.bm_box(bm, size, (0, 0, 0))
    ob = LR.new_obj(name, bm, mat, coll, smooth_shade=False)
    ob.location = pos
    ob.rotation_euler = rot
    return ob


def cyl(name, r, h, pos, mat, coll, axis='Z', seg=16, rot=(0, 0, 0)):
    bm = bmesh.new(); LR.bm_cone(bm, r, r, h, seg, axis='Z')
    ob = LR.new_obj(name, bm, mat, coll)
    ob.location = pos; ob.rotation_euler = rot
    return ob


def sphere(name, r, pos, mat, coll, scale=(1, 1, 1)):
    bm = bmesh.new(); LR.bm_sphere(bm, r, (0, 0, 0), scale, seg=20, ring=12)
    ob = LR.new_obj(name, bm, mat, coll)
    ob.location = pos
    return ob


def plane(name, sx, sy, pos, mat, coll, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
    LR.bmesh_scale = None
    for v in bm.verts:
        v.co.x *= sx / 2; v.co.y *= sy / 2
    ob = LR.new_obj(name, bm, mat, coll)
    ob.location = pos; ob.rotation_euler = rot
    return ob


def new_coll(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def world_gradient(top, bottom, strength=1.0):
    w = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        if n.type not in ('OUTPUT_WORLD',):
            nt.nodes.remove(n)
    out = nt.nodes["World Output"]
    bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs[1].default_value = strength
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (*bottom, 1)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (*top, 1)
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs['From Min'].default_value = -0.25
    mapr.inputs['From Max'].default_value = 0.75
    nt.links.new(tex.outputs['Generated'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], mapr.inputs['Value'])
    nt.links.new(mapr.outputs['Result'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    return w


def light(name, kind, loc, energy, color=(1, 1, 1), size=1.0, rot=(0, 0, 0), spot_deg=45):
    d = bpy.data.lights.new(name, kind)
    d.energy = energy
    d.color = color
    if kind == 'AREA':
        d.size = size
    if kind == 'SUN':
        d.angle = math.radians(size)
    if kind == 'SPOT':
        d.spot_size = math.radians(spot_deg)
        d.spot_blend = 0.35
        d.shadow_soft_size = size
    o = bpy.data.objects.new(name, d)
    o.location = loc; o.rotation_euler = rot
    bpy.context.scene.collection.objects.link(o)
    return o


# =====================================================================  A. DOJO
def build_dojo():
    c = new_coll("SET_dojo")
    sc = bpy.context.scene
    m_wood = LR.mat_mix("d.wood", (0.115, 0.070, 0.040), 0.52, noise_scale=14,
                        noise_col=(0.190, 0.115, 0.062))
    m_wood_dark = LR.mat_mix("d.wood_dark", (0.055, 0.034, 0.021), 0.58, noise_scale=20,
                             noise_col=(0.090, 0.055, 0.030))
    m_tatami = LR.mat_mix("d.tatami", (0.255, 0.200, 0.110), 0.85, noise_scale=34,
                          noise_col=(0.310, 0.245, 0.140))
    m_paper = LR.mat_mix("d.paper", (0.86, 0.72, 0.50), 0.9, emit=(1.0, 0.76, 0.46), emit_str=1.1)
    m_cloth = LR.mat_mix("d.cloth", (0.42, 0.055, 0.055), 0.92)
    m_cream = LR.mat_mix("d.cream", (0.62, 0.55, 0.40), 0.95)
    m_lamp = LR.mat_mix("d.lamp", (1.0, 0.72, 0.34), 0.6, emit=(1.0, 0.66, 0.28), emit_str=7.0)
    m_iron = LR.mat_mix("d.iron", (0.035, 0.033, 0.032), 0.42, metal=0.8)
    m_dust = LR.mat_mix("d.dust", (1, 0.9, 0.7), 0.9, emit=(1.0, 0.85, 0.6), emit_str=2.2)

    # ---- chão: tábuas
    for i in range(14):
        x = -3.5 + i * 0.5
        box(f"plank{i}", (0.49, 9.0, 0.06), (x, 0, -0.03), m_wood, c)
    # ---- tatame central
    for i in range(3):
        for j in range(3):
            box(f"mat{i}{j}", (0.98, 0.98, 0.022), (-1.0 + i, -1.0 + j, 0.010), m_tatami, c)
    for i in range(3):
        box(f"matb{i}", (0.06, 3.05, 0.026), (-1.52 + i, 0, 0.012), m_cloth, c)
        box(f"matc{i}", (3.05, 0.06, 0.026), (0, -1.52 + i, 0.012), m_cloth, c)
    # ---- parede de fundo com shoji
    box("wall_back", (11.0, 0.30, 5.0), (0, 3.6, 2.5), m_wood_dark, c)
    for i in range(5):
        x = -2.4 + i * 1.2
        plane(f"shoji{i}", 1.05, 2.5, (x, 3.42, 1.45), m_paper, c, rot=(math.radians(90), 0, 0))
    for i in range(6):
        x = -2.95 + i * 1.2
        box(f"shoji_v{i}", (0.075, 0.09, 2.6), (x, 3.40, 1.45), m_wood_dark, c)
    for k in range(4):
        box(f"shoji_h{k}", (6.6, 0.08, 0.075), (0, 3.40, 0.25 + k * 0.85), m_wood_dark, c)
    box("shoji_sill", (6.6, 0.16, 0.10), (0, 3.38, 0.06), m_wood_dark, c)
    # ---- paredes laterais
    box("wall_L", (0.30, 8.0, 5.0), (-3.6, 0, 2.5), m_wood_dark, c)
    box("wall_R", (0.30, 8.0, 5.0), (3.6, 0, 2.5), m_wood_dark, c)
    # ---- pilares e vigas
    for x in (-3.2, 3.2):
        for y in (-2.6, 0.4, 3.0):
            cyl(f"pillar{x}{y}", 0.13, 4.6, (x, y, 2.3), m_wood, c, seg=12)
    for y in (-2.6, 0.4, 3.0):
        box(f"beam{y}", (7.0, 0.16, 0.22), (0, y, 4.35), m_wood_dark, c)
    for i in range(7):
        box(f"rafter{i}", (0.14, 8.0, 0.14), (-3.0 + i, 0, 4.55), m_wood_dark, c)
    # ---- lanternas
    for i, (x, y, z) in enumerate([(-2.1, 1.6, 3.05), (2.2, -0.6, 3.35), (0.2, 2.9, 2.85)]):
        cyl(f"cord{i}", 0.008, 1.4, (x, y, z + 0.75), m_iron, c, seg=6)
        sphere(f"lamp{i}", 0.20, (x, y, z), m_lamp, c, scale=(1, 1, 1.25))
        cyl(f"lampcap{i}", 0.10, 0.06, (x, y, z + 0.24), m_iron, c, seg=10)
    # ---- faixas/banners
    for i, (x, w) in enumerate([(-2.55, 0.42), (2.5, 0.34)]):
        bm = bmesh.new(); LR.bm_box(bm, (w, 0.02, 2.0), (0, 0, 0))
        ob = LR.new_obj(f"banner{i}", bm, m_cloth if i == 0 else m_cream, c, smooth_shade=False)
        ob.location = (x, 3.25, 2.15)
        ob.rotation_euler = (0, math.radians(1.5 * (-1) ** i), 0)
    # ---- props de frente (frente do quadro, desfocados)
    box("bench", (2.6, 0.42, 0.12), (-1.9, -3.05, 0.46), m_wood, c)
    for x in (-3.0, -0.85):
        box(f"benchleg{x}", (0.14, 0.34, 0.44), (x, -3.05, 0.22), m_wood_dark, c)
    # saco de pancada pendurado (objeto de contato do S06)
    cyl("bagrope", 0.012, 1.05, (1.75, -1.7, 3.35), m_iron, c, seg=6)
    bm = bmesh.new(); LR.bm_cone(bm, 0.19, 0.19, 0.62, 16, axis='Z')
    bag = LR.new_obj("bag", bm, m_cream, c); bag.location = (1.75, -1.7, 2.35)
    # banco baixo + gourd + tijolos (meio/fundo)
    box("stool", (0.36, 0.36, 0.30), (2.55, 1.15, 0.15), m_wood, c)
    sphere("gourd", 0.13, (2.55, 1.15, 0.42), m_cream, c, scale=(1, 1, 1.3))
    for i in range(4):
        box(f"tile{i}", (0.30, 0.30, 0.05), (-2.9 + (i % 2) * 0.32, 2.4, 0.035 + (i // 2) * 0.055), m_iron, c)
    # poeira suspensa
    rnd = random.Random(7)
    for i in range(16):
        sphere(f"dust{i}", 0.008 + rnd.random() * 0.008,
               (rnd.uniform(-2.4, 2.4), rnd.uniform(-2.0, 2.2), rnd.uniform(0.4, 2.6)), m_dust, c)
    # ---- luz
    light("key_warm", 'AREA', (-2.0, -2.6, 3.5), 1500, (1.0, 0.80, 0.56), size=2.6,
          rot=(math.radians(52), 0, math.radians(-30)))
    light("rim_cool", 'AREA', (2.6, 2.2, 2.9), 700, (0.50, 0.68, 1.0), size=2.0,
          rot=(math.radians(112), 0, math.radians(138)))
    world_gradient((0.045, 0.035, 0.028), (0.012, 0.010, 0.009), 1.0)
    return dict(coll=c, center=V((0, 0, 0)), bag=V((1.75, -1.7, 2.35)))


# ==================================================================  B. TELHADO
def build_rooftop():
    c = new_coll("SET_roof")
    m_conc = LR.mat_mix("r.conc", (0.075, 0.082, 0.090), 0.42, noise_scale=26,
                        noise_col=(0.115, 0.125, 0.135))
    m_wet = LR.mat_mix("r.wet", (0.045, 0.052, 0.062), 0.14)
    m_metal = LR.mat_mix("r.metal", (0.115, 0.120, 0.128), 0.35, metal=0.85)
    m_dark = LR.mat_mix("r.dark", (0.030, 0.033, 0.038), 0.55)
    m_neon_o = LR.mat_mix("r.neon_o", (1.0, 0.45, 0.12), 0.5, emit=(1.0, 0.42, 0.10), emit_str=22.0)
    m_neon_p = LR.mat_mix("r.neon_p", (1.0, 0.20, 0.55), 0.5, emit=(1.0, 0.18, 0.55), emit_str=14.0)
    m_window = LR.mat_mix("r.window", (1.0, 0.85, 0.55), 0.5, emit=(1.0, 0.78, 0.42), emit_str=2.6)
    m_win_cool = LR.mat_mix("r.window_c", (0.6, 0.85, 1.0), 0.5, emit=(0.50, 0.78, 1.0), emit_str=2.0)
    m_cloth = LR.mat_mix("r.cloth", (0.72, 0.70, 0.66), 0.92)
    m_moon = LR.mat_mix("r.moon", (1, 1, 1), 0.5, emit=(0.80, 0.88, 1.0), emit_str=7.0)

    # ---- piso
    box("roof_floor", (13.0, 13.0, 0.30), (0, 0, -0.15), m_conc, c)
    for i in range(6):  # poças / manchas molhadas
        rnd = random.Random(i)
        plane(f"puddle{i}", rnd.uniform(0.8, 2.2), rnd.uniform(0.7, 1.8),
              (rnd.uniform(-3.4, 3.4), rnd.uniform(-3.4, 3.4), 0.004), m_wet, c,
              rot=(0, 0, math.radians(rnd.uniform(0, 180))))
    # ---- parapeito
    box("parapet_B", (13.0, 0.35, 1.0), (0, 5.6, 0.5), m_conc, c)
    box("parapet_L", (0.35, 11.5, 1.0), (-5.9, 0, 0.5), m_conc, c)
    box("parapet_R", (0.35, 11.5, 1.0), (5.9, 0, 0.5), m_conc, c)
    for x in (-5.9, 5.9):
        box(f"coping{x}", (0.5, 11.7, 0.09), (x, 0, 1.04), m_metal, c)
    box("coping_B", (13.0, 0.5, 0.09), (0, 5.6, 1.04), m_metal, c)
    # ---- caixa d'água
    for dx in (-0.95, 0.95):
        for dy in (-0.95, 0.95):
            cyl(f"tankleg{dx}{dy}", 0.06, 1.5, (-3.2 + dx, 3.2 + dy, 0.75), m_metal, c, seg=8)
    bm = bmesh.new(); LR.bm_cone(bm, 1.15, 1.15, 1.5, 20, axis='Z')
    tank = LR.new_obj("tank", bm, m_dark, c); tank.location = (-3.2, 3.2, 1.5)
    bm = bmesh.new(); LR.bm_cone(bm, 1.22, 0.16, 0.55, 20, axis='Z')
    cap = LR.new_obj("tankcap", bm, m_metal, c); cap.location = (-3.2, 3.2, 3.02)
    cyl("tankpipe", 0.07, 1.3, (-2.2, 3.2, 0.65), m_metal, c, seg=10)
    # ---- antena
    cyl("mast", 0.045, 4.2, (4.0, 3.6, 2.1), m_metal, c, seg=10)
    for i in range(4):
        box(f"boom{i}", (1.6 - i * 0.28, 0.05, 0.05), (4.0, 3.6, 2.8 + i * 0.45), m_metal, c)
    # ---- ar-condicionado + dutos
    box("ac1", (1.15, 0.85, 0.70), (-4.3, -2.2, 0.35), m_metal, c)
    cyl("acfan", 0.30, 0.06, (-4.3, -2.2, 0.72), m_dark, c, seg=18)
    box("ac2", (0.95, 0.7, 0.6), (4.35, -3.3, 0.30), m_metal, c)
    for i in range(3):
        cyl(f"pipe{i}", 0.055, 5.4, (-5.5 + i * 0.22, -4.2, 0.55), m_metal, c, axis='Y', seg=10,
            rot=(math.radians(-90), 0, 0))
    # ---- casa de escada
    box("stairbox", (2.2, 1.9, 2.3), (-4.2, 1.0, 1.15), m_conc, c)
    box("stairdoor", (0.85, 0.08, 1.7), (-4.2, 0.02, 0.85), m_dark, c)
    # ---- varal
    for x in (1.2, 4.6):
        cyl(f"pole{x}", 0.04, 2.2, (x, -4.6, 1.1), m_metal, c, seg=8)
    cyl("line", 0.008, 3.4, (2.9, -4.6, 2.05), m_dark, c, axis='Y', seg=6,
        rot=(math.radians(-90), 0, 0))
    for i, x in enumerate((1.9, 2.8, 3.7)):
        bm = bmesh.new(); LR.bm_box(bm, (0.55, 0.02, 0.75), (0, 0, 0))
        ob = LR.new_obj(f"cloth{i}", bm, m_cloth, c, smooth_shade=False)
        ob.location = (x, -4.6, 1.65); ob.rotation_euler = (0, math.radians(4 * (i - 1)), 0)
    # ---- letreiro neon (fundo)
    box("signbox", (1.5, 0.16, 3.4), (3.9, 5.35, 2.6), m_dark, c)
    for i in range(4):
        box(f"neontube{i}", (1.15, 0.06, 0.10), (3.9, 5.22, 1.5 + i * 0.62), m_neon_o, c)
    box("neontube_p", (0.08, 0.06, 1.9), (4.62, 5.22, 2.6), m_neon_p, c)
    # ---- skyline (silhuetas com janelas)
    rnd = random.Random(21)
    for i in range(34):
        a = -1.75 + i * 0.104
        d = 15 + rnd.uniform(0, 12)
        x = math.sin(a) * d
        y = math.cos(a) * d + 6
        h = rnd.uniform(4, 17)
        w = rnd.uniform(1.6, 4.0)
        box(f"bld{i}", (w, w, h), (x, y, h / 2 - 2), m_dark, c)
        if i % 2 == 0:
            for k in range(3):
                for j in range(2):
                    mat = m_window if (i + k) % 3 else m_win_cool
                    box(f"win{i}{k}{j}", (w * 0.55, 0.04, 0.22),
                        (x, y - w / 2 - 0.02, 1.4 + k * 1.5 + j * 0.35), mat, c)
    sphere("moon", 1.15, (-11, 30, 17), m_moon, c)
    # ---- luz
    light("moon_key", 'SUN', (0, 0, 10), 4.2, (0.62, 0.78, 1.0), size=3.0,
          rot=(math.radians(62), 0, math.radians(-152)))
    light("neon_fill", 'AREA', (3.4, 4.4, 2.2), 900, (1.0, 0.45, 0.18), size=2.2,
          rot=(math.radians(96), 0, math.radians(198)))
    light("roof_fill", 'AREA', (-2.2, -5.2, 3.0), 380, (0.45, 0.70, 1.0), size=3.2,
          rot=(math.radians(58), 0, math.radians(-24)))
    world_gradient((0.030, 0.048, 0.062), (0.010, 0.018, 0.030), 1.0)
    return dict(coll=c, center=V((0, 0, 0)), bag=None)


# ==================================================================  C. ESPELHO
def build_mirror_room():
    """Sala com espelho = portal: sala real (y<3.62) + sala espelhada atrás (y>3.62)."""
    c = new_coll("SET_mirror")
    m_floor = LR.mat_mix("m.floor", (0.075, 0.082, 0.090), 0.16, noise_scale=16,
                         noise_col=(0.105, 0.115, 0.125))
    m_wall = LR.mat_mix("m.wall", (0.120, 0.132, 0.144), 0.62, noise_scale=9,
                        noise_col=(0.080, 0.092, 0.104))
    m_wall_m = LR.mat_mix("m.wall_m", (0.075, 0.086, 0.098), 0.66, noise_scale=9,
                          noise_col=(0.050, 0.060, 0.070))
    m_frame = LR.mat_mix("m.frame", (0.028, 0.030, 0.034), 0.42, metal=0.55)
    m_iron = LR.mat_mix("m.iron", (0.026, 0.026, 0.028), 0.40, metal=0.7)
    m_cone = LR.mat_mix("m.cone", (0.055, 0.058, 0.062), 0.42, metal=0.5)
    m_bulb = LR.mat_mix("m.bulb", (1, 0.95, 0.85), 0.4, emit=(1.0, 0.92, 0.78), emit_str=5.0)

    # ---- sala real
    box("mfloor", (12.0, 15.0, 0.30), (0, 2.0, -0.15), m_floor, c)
    box("mwall_B", (12.0, 0.30, 5.2), (0, -3.6, 2.6), m_wall, c)
    box("mwall_L", (0.30, 15.0, 5.2), (-4.0, 2.0, 2.6), m_wall, c)
    box("mwall_R", (0.30, 15.0, 5.2), (4.0, 2.0, 2.6), m_wall, c)
    box("mceil", (8.0, 12.0, 0.2), (0, 1.5, 5.0), m_wall_m, c)
    # ---- parede do espelho com vão
    for x0, w in ((-3.15, 1.7), (3.15, 1.7)):
        box(f"mwallF{x0}", (w, 0.32, 5.2), (x0, 3.62, 2.6), m_wall, c)
    box("mwallFtop", (4.6, 0.32, 1.5), (0, 3.62, 4.45), m_wall, c)
    # ---- moldura do espelho (4.4 x 3.3)
    for y in (3.52, 3.72):
        box(f"mfr_top{y}", (4.5, 0.10, 0.16), (0, y, 3.30), m_frame, c)
        box(f"mfr_bot{y}", (4.5, 0.10, 0.16), (0, y, 0.09), m_frame, c)
        for x in (-2.20, 2.20):
            box(f"mfr_s{x}{y}", (0.16, 0.10, 3.3), (x, y, 1.70), m_frame, c)
    # ---- sala espelhada (atrás do vidro): mais escura e fria
    box("mirror_room_floor", (9.0, 8.0, 0.10), (0, 7.6, -0.05), m_floor, c)
    box("mirror_room_back", (9.0, 0.3, 5.2), (0, 11.4, 2.6), m_wall_m, c)
    box("mirror_room_L", (0.3, 8.0, 5.2), (-4.4, 7.6, 2.6), m_wall_m, c)
    box("mirror_room_R", (0.3, 8.0, 5.2), (4.4, 7.6, 2.6), m_wall_m, c)
    box("mirror_room_ceil", (8.8, 8.0, 0.2), (0, 7.6, 5.0), m_wall_m, c)
    # ---- luminária industrial
    cyl("conedrop", 0.02, 1.2, (0, 1.4, 4.2), m_iron, c, seg=6)
    bm = bmesh.new(); LR.bm_cone(bm, 0.40, 0.09, 0.32, 20, axis='Z')
    cone = LR.new_obj("shade", bm, m_cone, c); cone.location = (0, 1.4, 3.15)
    sphere("bulb", 0.070, (0, 1.4, 3.08), m_bulb, c)
    # ---- dutos, banco, toalha, porta
    cyl("duct1", 0.10, 9.0, (2.6, 0, 4.30), m_iron, c, axis='Y', seg=12, rot=(math.radians(-90), 0, 0))
    cyl("duct2", 0.07, 6.0, (-2.2, 0, 4.50), m_iron, c, axis='Y', seg=10, rot=(math.radians(-90), 0, 0))
    box("mbench", (1.9, 0.4, 0.10), (-2.7, 2.2, 0.48), m_frame, c)
    for x in (-3.5, -1.9):
        box(f"mleg{x}", (0.10, 0.30, 0.46), (x, 2.2, 0.23), m_iron, c)
    box("mtowel", (0.42, 0.06, 0.66), (-2.7, 2.15, 0.84), m_wall, c)
    box("doorframe", (1.2, 0.14, 2.3), (3.6, -1.4, 1.15), m_frame, c)
    box("door", (1.05, 0.08, 2.2), (3.6, -1.46, 1.1), m_iron, c)
    rnd = random.Random(5)
    for i in range(7):
        box(f"crack{i}", (rnd.uniform(0.6, 2.4), 0.012, 0.012),
            (rnd.uniform(-2.5, 2.5), rnd.uniform(-2.5, 2.2), 0.002), m_iron, c,
            rot=(0, 0, math.radians(rnd.uniform(0, 180))))
    # ---- luz: spot duro na sala real, luar frio na sala espelhada
    light("top_spot", 'SPOT', (0, 2.3, 3.05), 1400, (1.0, 0.93, 0.84), size=0.20,
          rot=(0, 0, 0), spot_deg=62)
    light("key_face", 'AREA', (-1.85, 0.85, 1.95), 420, (1.0, 0.90, 0.78), size=2.0,
          rot=(math.radians(78), 0, math.radians(-46)))
    light("rim_mirror", 'AREA', (0.55, 4.35, 2.35), 380, (0.62, 0.82, 1.0), size=1.6,
          rot=(math.radians(74), 0, math.radians(186)))
    light("cold_fill", 'AREA', (-2.8, 1.2, 2.5), 140, (0.42, 0.66, 1.0), size=3.0,
          rot=(math.radians(64), 0, math.radians(-40)))
    light("mirror_glow", 'AREA', (0.0, 7.6, 3.4), 700, (0.62, 0.80, 1.0), size=2.6,
          rot=(math.radians(90), 0, math.radians(180)))
    world_gradient((0.018, 0.028, 0.038), (0.005, 0.009, 0.013), 1.0)
    return dict(coll=c, center=V((0, 0, 0)), mirror_y=3.62)
