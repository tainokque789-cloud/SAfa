import bpy, time, math, sys
res = int(sys.argv[sys.argv.index('--')+1]); spp=int(sys.argv[sys.argv.index('--')+2]); bounces=int(sys.argv[sys.argv.index('--')+3])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def mat(n,col,rough=0.6,metal=0.0,emit=None,str_=0):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*col,1); b.inputs["Roughness"].default_value=rough; b.inputs["Metallic"].default_value=metal
    if emit: b.inputs["Emission Color"].default_value=(*emit,1); b.inputs["Emission Strength"].default_value=str_
    return m
bpy.ops.mesh.primitive_plane_add(size=14, location=(0,0,0)); bpy.context.object.data.materials.append(mat("floor",(0.22,0.18,0.16),0.45))
for i in range(60):
    bpy.ops.mesh.primitive_cube_add(size=0.25, location=(math.sin(i*2.3)*3,2+(i%10)*0.5,0.12+(i%3)*0.1))
    bpy.context.object.data.materials.append(mat(f"m{i}",(0.5,0.4,0.3),0.4))
for i in range(6):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06,depth=0.5,location=(i*0.25-0.6,0,0.25))
    bpy.context.object.data.materials.append(mat("limb",(0.05,0.05,0.06),0.3))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16,location=(i*0.25-0.6,0,0.66))
    bpy.context.object.data.materials.append(mat("head",(0.9,0.75,0.62),0.5))
bpy.ops.object.light_add(type='SUN', location=(3,-3,5)); L=bpy.context.object; L.data.energy=3.5; L.data.angle=math.radians(8)
bpy.ops.object.light_add(type='AREA', location=(-2,1,2.5)); bpy.context.object.data.energy=150; bpy.context.object.data.size=4
bpy.ops.object.camera_add(location=(0,-4,1.1), rotation=(math.radians(85),0,0)); sc.camera=bpy.context.object
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True
w.node_tree.nodes["Background"].inputs[0].default_value=(0.35,0.42,0.5,1); w.node_tree.nodes["Background"].inputs[1].default_value=0.6
sc.render.engine='CYCLES'; sc.cycles.device='CPU'
sc.cycles.samples=spp; sc.cycles.use_denoising=True; sc.cycles.denoiser='OPENIMAGEDENOISE'
sc.cycles.use_adaptive_sampling=True; sc.cycles.adaptive_threshold=0.08
sc.cycles.max_bounces=bounces; sc.cycles.diffuse_bounces=1; sc.cycles.glossy_bounces=1; sc.cycles.transmission_bounces=1
sc.cycles.caustics_reflective=False; sc.cycles.caustics_refractive=False
sc.cycles.use_fast_gi=False
sc.render.resolution_x=res; sc.render.resolution_y=int(res*16/9); sc.render.use_persistent_data=True
sc.render.filepath='/tmp/b2.png'
t=time.time(); bpy.ops.render.render(write_still=True); dt=time.time()-t
print(f"RESULT {res}x{int(res*16/9)} spp={spp} b={bounces} -> {dt:.2f}s/frame")
