"""Bake do personagem PRONTO escolhido (Soldier.glb, Mixamo via three.js) — CPU/bpy."""
import os, numpy as np, bpy

SRC = "assets/human/Soldier.glb"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
print("meshes:", [(o.name, len(o.data.vertices), len(o.data.materials)) for o in meshes])
print("actions:", [(a.name, tuple(round(x) for x in a.frame_range)) for a in bpy.data.actions])
print("images:", [(i.name, i.size[:]) for i in bpy.data.images])
ob = max(meshes, key=lambda o: len(o.data.vertices))
print("usando:", ob.name, "| bones:", len(arm.data.bones), "| mats:", [m.name for m in ob.data.materials])

# textura embutida -> arquivo
for i in bpy.data.images:
    if i.size[0] > 8:
        i.filepath_raw = "assets/human/soldier_tex.png"; i.file_format = 'PNG'; i.save()
        print("textura salva:", i.name, i.size[:]); break

me = ob.data
me.calc_loop_triangles()
tris = np.array([[t.vertices[0], t.vertices[1], t.vertices[2]] for t in me.loop_triangles], np.int32)
uvl = me.uv_layers.active.data
acc = np.zeros((len(me.vertices), 2)); cnt = np.zeros(len(me.vertices))
for li, l in enumerate(me.loops):
    acc[l.vertex_index] += np.array(uvl[li].uv); cnt[l.vertex_index] += 1
uv = acc / np.maximum(cnt, 1)[:, None]

sc = bpy.context.scene
sc.render.fps = 30
def bake_action(name, nframes):
    a = bpy.data.actions[name]
    arm.animation_data.action = a
    f0 = a.frame_range[0]
    dg = bpy.context.evaluated_depsgraph_get()
    V, N = [], []
    for k in range(nframes):
        sc.frame_set(int(round(f0)) + k)
        dg.update()
        obe = ob.evaluated_get(dg)
        m = obe.to_mesh(); mw = obe.matrix_world
        V.append(np.array([tuple(mw @ v.co) for v in m.vertices], np.float32))
        N.append(np.array([tuple(mw.to_3x3() @ v.normal) for v in m.vertices], np.float32))
        obe.to_mesh_clear()
    V = np.stack(V); N = np.stack(N)
    V = np.stack([V[..., 0], V[..., 2], -V[..., 1]], -1)   # Z-up -> Y-up
    N = np.stack([N[..., 0], N[..., 2], -N[..., 1]], -1)
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-6)
    return V.astype(np.float32), N.astype(np.float32)

names = [a.name for a in bpy.data.actions]
run = next((n for n in names if 'run' in n.lower()), names[0])
idle = next((n for n in names if 'idle' in n.lower()), run)
print("run:", run, "| idle:", idle)
Vr, Nr = bake_action(run, 24)
Vi, Ni = bake_action(idle, 24)
# altura/escala comuns (pés em y=0)
h = Vr[..., 1].max() - Vi[..., 1].min()
s = 1.78 / h
Vr *= s; Vi *= s
Vr[..., 1] -= Vi[0, :, 1].min(); Vi[..., 1] -= Vi[0, :, 1].min()
np.savez_compressed("assets/pronto_anim.npz", V_run=Vr, N_run=Nr, V_idle=Vi, N_idle=Ni,
                    tris=tris, uv=uv.astype(np.float32))
print("verts", len(me.vertices), "tris", len(tris), "| altura", round(float(Vr[..., 1].max()), 3),
      "| bbox x %.2f..%.2f z %.2f..%.2f" % (Vr[0][:, 0].min(), Vr[0][:, 0].max(), Vr[0][:, 2].min(), Vr[0][:, 2].max()))
print("salvo assets/pronto_anim.npz", os.path.getsize("assets/pronto_anim.npz") // 1024, "KB")
