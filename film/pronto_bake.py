"""Bake da malha PRONTA (CesiumMan, CC-BY-4.0) deformada pelo rig — em CPU, via bpy.

Nada é renderizado no Blender: o bpy só avalia o esqueleto (pele/roupa contínuas) e
exporta vértices, normais, UVs e triângulos para o rasterizador do repositório.
Grava assets/pronto_anim.npz.
"""
import sys, os, numpy as np
import bpy

GLTF = "assets/human/CesiumMan.gltf"
OUT = "assets/pronto_anim.npz"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLTF)
ob = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith("Cesium_Man")][0]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
sc = bpy.context.scene
act = bpy.data.actions[0]
sc.frame_start, sc.frame_end = 1, 48
print("action:", act.name, "range:", act.frame_range[:])

# UV por vértice (média dos loops) e triangulação
me = ob.data
me.calc_loop_triangles()
tris = np.array([[t.vertices[0], t.vertices[1], t.vertices[2]] for t in me.loop_triangles], np.int32)
uvl = me.uv_layers.active.data
acc = np.zeros((len(me.vertices), 2), np.float64)
cnt = np.zeros(len(me.vertices), np.float64)
for li, l in enumerate(me.loops):
    acc[l.vertex_index] += np.array(uvl[li].uv)
    cnt[l.vertex_index] += 1
uv = acc / np.maximum(cnt, 1)[:, None]
print("verts:", len(me.vertices), "tris:", len(tris), "uv ok")

dg = bpy.context.evaluated_depsgraph_get()
V, N = [], []
for f in range(1, 49):
    sc.frame_set(f)
    dg.update()
    obe = ob.evaluated_get(dg)
    m = obe.to_mesh()
    mw = obe.matrix_world
    co = np.array([tuple(mw @ v.co) for v in m.vertices], np.float32)   # Z-up (mundo)
    nr = np.array([tuple((mw.to_3x3() @ v.normal)) for v in m.vertices], np.float32)
    V.append(co); N.append(nr)
    obe.to_mesh_clear()
V = np.stack(V); N = np.stack(N)
# Blender Z-up -> cena Y-up: (x, z, -y)
V = np.stack([V[..., 0], V[..., 2], -V[..., 1]], -1)
N = np.stack([N[..., 0], N[..., 2], -N[..., 1]], -1)
n = np.linalg.norm(N, axis=-1, keepdims=True); N = N / np.maximum(n, 1e-6)
# normaliza escala e apoia os pés em y=0
h = V[..., 1].max() - V[..., 1].min()
s = 1.78 / h
V *= s
V[..., 1] -= V[0, :, 1].min()
print("altura final:", round(float(V[..., 1].max()), 3), "m | escala", round(float(s), 3))
ys = V[0, :, 1]
head = V[0][ys > V[0, :, 1].max() - 0.25]
print("bbox ciclo0 x %.2f..%.2f z %.2f..%.2f" % (V[0][:, 0].min(), V[0][:, 0].max(), V[0][:, 2].min(), V[0][:, 2].max()))
print("frente do rosto (y medio): z do nariz ~", round(float(head[np.argmax(np.abs(head[:, 2]))][2]), 3))
os.makedirs("assets", exist_ok=True)
np.savez_compressed(OUT, V=V.astype(np.float32), N=N.astype(np.float32),
                    tris=tris, uv=uv.astype(np.float32),
                    frames=np.arange(1, 49))
print("salvo", OUT, os.path.getsize(OUT) // 1024, "KB")
