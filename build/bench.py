import bpy, time, math, sys
from mathutils import Vector
res = int(sys.argv[sys.argv.index('--')+1]); spp = int(sys.argv[sys.argv.index('--')+2])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
# --- representative proxy scene: floor, backdrop, 60 objects, 3 lights, 1 character-ish blob ---
def mat(name, col, rough=0.6, metal=0.0, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes=True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col,1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value=(*emit,1); b.inputs["Emission Strength"].default_value=2.0
    return m
bpy.ops.mesh.primitive_plane_add(size=12, location=(0,0,0))
bpy.context.object.data.materials.append(mat("floor",(0.25,0.2,0.17),0.5))
for i in range(60):
    bpy.ops.mesh.primitive_cube_add(size=0.25, location=(math.sin(i*2.3)*3, 2+ (i%10)*0.5, 0.12+ (i%3)*0.1))
    bpy.context.object.rotation_euler=(i*.3,i*.2,i*.1)
    bpy.context.object.data.materials.append(mat(f"m{i}",(0.5,0.4,0.3),0.4+i*0.005))
for i in range(6):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.5, location=(i*0.25-0.6,0,0.25))
    bpy.context.object.data.materials.append(mat("limb",(0.05,0.05,0.06),0.35))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(i*0.25-0.6,0,0.66))
    bpy.context.object.data.materials.append(mat("head",(0.9,0.75,0.62),0.5))
bpy.ops.object.light_add(type='AREA', location=(2,-2,3)); bpy.context.object.data.energy=400; bpy.context.object.data.size=3
bpy.ops.object.light_add(type='AREA', location=(-3,-1,2)); bpy.context.object.data.energy=120; bpy.context.object.data.size=4
bpy.ops.object.light_add(type='AREA', location=(0,3,2.5)); bpy.context.object.data.energy=90
bpy.ops.object.camera_add(location=(0,-4,1.1), rotation=(math.radians(85),0,0))
sc.camera = bpy.context.object
sc.render.engine='CYCLES'
sc.cycles.device='CPU'; sc.cycles.samples=spp; sc.cycles.use_denoising=True
sc.cycles.denoiser='OPENIMAGEDENOISE'
sc.cycles.use_adaptive_sampling=True; sc.cycles.adaptive_threshold=0.05
sc.render.resolution_x=res; sc.render.resolution_y=int(res*16/9); sc.render.resolution_percentage=100
sc.render.threads_mode='AUTO'
sc.render.filepath='/tmp/bench.png'
t=time.time(); bpy.ops.render.render(write_still=True); dt=time.time()-t
print(f"RESULT res={res}x{int(res*16/9)} spp={spp} time={dt:.2f}s per_frame")
