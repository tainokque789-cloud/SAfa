import bpy, sys, math, bmesh
sys.path.insert(0, "/home/user/SAfa/build")
import lib_rig as LR
from mathutils import Vector as V
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
m = bpy.data.meshes.new("floor"); ob = bpy.data.objects.new("floor", m); sc.collection.objects.link(ob)
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6); bm.to_mesh(m); bm.free()
m.materials.append(LR.mat_mix("floor", (0.30,0.24,0.18), 0.5))
bpy.ops.object.light_add(type='SUN', location=(3,-4,5)); L=bpy.context.object; L.data.energy=4.0; L.data.angle=math.radians(6)
bpy.ops.object.light_add(type='AREA', location=(-2,-1.5,2.2)); A=bpy.context.object; A.data.energy=220; A.data.size=2.5
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True
w.node_tree.nodes["Background"].inputs[0].default_value=(0.20,0.24,0.30,1)
k = LR.Stickman("kai", root=(0,0,0))
p = k.default_pose()
p.update({'yaw': 16, 'hips': (0,0,0.90), 'hips_pitch': 4, 'hips_yaw': -8, 'spine_pitch': 6, 'chest_yaw': 10,
 'head_pitch': -3, 'head_yaw': -8,
 'foot_L': (-0.17,-0.24,0.10), 'foot_R': (0.17,0.22,0.10), 'foot_yaw_L': 18, 'foot_yaw_R': -28,
 'hand_L': (-0.24,-0.30,1.22), 'hand_R': (0.20,-0.26,1.30),
 'curl_L': 0.9, 'curl_R': 0.85, 'brow': 0.35, 'mouth': 0.1, 'look_z': 0.15})
cam_data = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_data); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=16
sc.cycles.use_denoising=True; sc.cycles.max_bounces=3; sc.cycles.diffuse_bounces=1
sc.render.resolution_x=480; sc.render.resolution_y=854
def shot(loc, target, lens, path):
    k.pose(p)
    cam.location = loc; cam_data.lens = lens
    cam.rotation_euler = (V(target)-V(loc)).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
shot((1.0,-3.3,1.55),(0,0,1.02), 45, "/home/user/SAfa/build/tr_body.png")
shot((0.30,-1.15,1.62),(0,-0.05,1.52), 85, "/home/user/SAfa/build/tr_face.png")
# mão aberta de perto (curl 0) para validar dedos
p2 = dict(p); p2.update({'curl_L': 0.0, 'hand_L': (-0.26,-0.34,1.34), 'yaw': 8})
k.pose(p2)
cam.location=(-0.42,-0.85,1.44); cam_data.lens=100
cam.rotation_euler = (V((-0.26,-0.34,1.34))-V(cam.location)).to_track_quat('-Z','Y').to_euler()
sc.render.filepath="/home/user/SAfa/build/tr_hand.png"; bpy.ops.render.render(write_still=True)
print("OK")
