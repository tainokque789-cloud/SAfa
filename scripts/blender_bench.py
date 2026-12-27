"""FASE 5.1 - Bench de calibração: 1 frame (frame 150) em 1080x1920, Blender/Cycles CPU."""
import os, sys, time, math, random
import bpy
from mathutils import Vector

OUT = os.path.abspath("state/bench_bpy")
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = 1080, 1920, 100
scn.render.fps = 30
scn.render.engine = "CYCLES"
scn.cycles.device = "CPU"
scn.cycles.samples = int(os.environ.get("BPY_SAMPLES", 16))
scn.cycles.max_bounces = 2
scn.cycles.diffuse_bounces = 1
scn.cycles.glossy_bounces = 1
scn.cycles.transmission_bounces = 1
scn.cycles.use_denoising = False
scn.render.threads_mode = "FIXED"
scn.render.threads = 2
scn.render.film_transparent = False
scn.view_settings.view_transform = "Filmic"
scn.render.image_settings.file_format = "PNG"
scn.render.filepath = os.path.join(OUT, "frame0150.png")

def mat(name, base, rough=0.5, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*base, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m

def add_sphere(loc, r, m, scale=(1, 1, 1), segs=24, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=r, location=loc)
    o = bpy.context.object
    o.scale = scale
    o.data.materials.append(m)
    return o

def add_cyl(loc, r, depth, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.data.materials.append(m)
    return o

blue = mat("blue", (0.05, 0.18, 0.75), 0.35, 0.1)
orange = mat("orange", (0.9, 0.35, 0.05), 0.35, 0.1)
floor_m = mat("floor", (0.02, 0.02, 0.03), 0.12, 0.4)
neon = mat("neon", (0.1, 0.6, 1.0), 0.3, 0.0, emit=(0.1, 0.7, 1.0), strength=8.0)
neon2 = mat("neon2", (1.0, 0.1, 0.5), 0.3, 0.0, emit=(1.0, 0.15, 0.55), strength=8.0)
metal_m = mat("metal", (0.08, 0.09, 0.11), 0.35, 0.8)

# floor
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
bpy.context.object.data.materials.append(floor_m)

# two stickmen (rough proxy for the real rig: spheres + capsule limbs)
def stickman(x, col, z=0.0):
    add_sphere((x, 0, 1.55 + z), 0.16, col)                 # head
    add_sphere((x, 0, 1.15 + z), 0.17, col, scale=(1, 0.65, 1.6))  # torso
    for s in (-1, 1):
        add_cyl((x + s * 0.22, 0, 1.35 + z), 0.055, 0.42, col, rot=(0, s * 0.5, 0))  # arm
        add_cyl((x + s * 0.11, 0, 0.55 + z), 0.07, 0.85, col)                        # leg
        add_sphere((x + s * 0.11, 0, 0.1 + z), 0.1, col, scale=(1, 1.6, 0.5))        # foot

stickman(-0.45, blue)
stickman(0.45, orange)

# cenário: >=12 objetos
random.seed(7)
for i in range(6):
    a = i * math.pi / 3
    add_cyl((math.cos(a) * 5.5, math.sin(a) * 5.5, 2.6), 0.22, 5.2, metal_m)
for i in range(4):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-4 + i * 2.6, 4.5, 0.5))
    bpy.context.object.scale = (0.4, 0.4, 1.2)
    bpy.context.object.data.materials.append(neon if i % 2 else neon2)
for i in range(4):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-3 + i * 2.0, -4.5, 0.35))
    bpy.context.object.scale = (1.0, 0.3, 0.35)
    bpy.context.object.data.materials.append(metal_m)

# 3-point lighting + rim
def light(kind, loc, energy, color=(1, 1, 1), size=1.0, rot=(0, 0, 0)):
    d = bpy.data.lights.new("L", kind)
    d.energy = energy
    d.color = color
    if kind == "SUN":
        d.angle = 0.1
    else:
        d.size = size
    o = bpy.data.objects.new("L", d)
    o.location = loc
    o.rotation_euler = rot
    scn.collection.objects.link(o)
    return o

key = light("SUN", (3, -3, 6), 4.0, (1.0, 0.82, 0.6), rot=(0.9, 0.1, 0.7))
fill = light("SUN", (-4, -2, 3), 1.2, (0.55, 0.7, 1.0), rot=(1.1, -0.2, -0.6))
rim = light("SUN", (0, 5, 4), 5.0, (0.4, 0.9, 1.0), rot=(1.0, 0.0, 3.14))
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 6.5, 3.0))
bpy.context.object.scale = (3, 0.05, 1.0)
bpy.context.object.data.materials.append(neon)

world = bpy.data.worlds.new("W")
scn.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.015, 0.03, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 1.0

cam_d = bpy.data.cameras.new("Cam")
cam_d.lens = 24
cam = bpy.data.objects.new("Cam", cam_d)
cam.location = (0.2, -3.4, 1.35)
cam.rotation_euler = (math.radians(82), 0, math.radians(3))
scn.collection.objects.link(cam)
scn.camera = cam

t0 = time.time()
bpy.ops.render.render(write_still=True)
dt = time.time() - t0
print(f"BENCH_BPY samples={scn.cycles.samples} frame_time_s={dt:.3f}")
print(f"BENCH_BPY extrapolated_300_frames_min={dt*300/60:.1f}")
