"""Ponte entre os kits CC0 (.glb) e o nosso Mesh.

- achata o GLB em UMA malha (vert/normal/cor por vertice)
- cor = baseColorFactor * COLOR_0 * textura baseColor amostrada no UV
- decimacao por *vertex clustering* (mantem a silhueta e derruba a contagem de tris)
- cacheia o resultado em assets/gen/*.npz (o render nao reparseia glTF por frame)

Nada aqui inventa geometria: a forma vem sempre do arquivo CC0 baixado.
"""
import os

import numpy as np

from gltf import Gltf, sample_tex
from mesh import Mesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CC0 = os.path.join(ROOT, "assets", "cc0")
GEN = os.path.join(ROOT, "assets", "gen")


# COLOR_0 dos kits Quaternius e um ID de material (ex.: 1,0.36,0.36) — se
# multiplicar por ele tudo vira rosa. A cor vem do baseColorTexture. Para os
# materiais cuja textura nao serve como cor (folhas com alpha), usa-se a tabela.
MAT_OVERRIDE = {
    "Leaves": (0.185, 0.300, 0.115),
    "Bark": (0.250, 0.185, 0.130),
    "Grass": (0.210, 0.330, 0.130),
}


def _bake(path, use_vcol=False):
    g = Gltf(path)
    V, N, C, R, M, T = [], [], [], [], [], []
    base_i = 0
    for pr in g.primitives():
        pos, nrm, uv, col, tris, mat, world = (pr["pos"], pr["nrm"], pr["uv"], pr["col"],
                                               pr["tris"], pr["mat"], pr["world"])
        if len(tris) == 0:
            continue
        base, tex, rough, metal = g.material_color(mat)
        c = np.tile(base, (len(pos), 1))
        if tex is not None and uv is not None:
            c = c * sample_tex(tex, uv)
        if use_vcol and col is not None:
            c = c * col[:, :3]
        mname = mat.get("name", "")
        for sub, override in MAT_OVERRIDE.items():
            if sub.lower() in mname.lower():
                c = np.tile(np.array(override, dtype=np.float64), (len(pos), 1))
                break
        p = pos
        n = nrm if nrm is not None else np.zeros_like(pos)
        # normal matrix (inversa transposta da parte 3x3)
        a = world[:3, :3]
        nm = np.linalg.inv(a).T if abs(np.linalg.det(a)) > 1e-12 else np.eye(3)
        V.append(p @ a.T + world[:3, 3])
        N.append(n @ nm.T)
        C.append(np.clip(c, 0.0, 1.0))
        R.append(np.full(len(p), rough))
        M.append(np.full(len(p), metal))
        T.append(tris + base_i)
        base_i += len(p)
    verts = np.concatenate(V)
    norms = np.concatenate(N)
    cols = np.concatenate(C)
    rough = np.concatenate(R)
    metal = np.concatenate(M)
    tris = np.concatenate(T).astype(np.int64)
    ln = np.linalg.norm(norms, axis=1, keepdims=True)
    norms = norms / np.maximum(ln, 1e-9)
    return verts, norms, cols, rough, metal, tris


def _cluster(verts, norms, cols, rough, metal, tris, cell):
    """Decimacao: agrupa vertices em celulas de tamanho `cell` e remove degenerados."""
    if cell <= 0:
        return verts, norms, cols, rough, metal, tris
    key = np.floor(verts / cell).astype(np.int64)
    # indice unico por celula (usa quantizacao em base grande)
    key = key - key.min(0)
    dims = key.max(0) + 1
    flat = (key[:, 0] * dims[1] + key[:, 1]) * dims[2] + key[:, 2]
    uniq, inv = np.unique(flat, return_inverse=True)
    n = len(uniq)
    cnt = np.bincount(inv, minlength=n).astype(np.float64)
    out_v = np.empty((n, 3))
    out_n = np.empty((n, 3))
    out_c = np.empty((n, 3))
    out_r = np.empty(n)
    out_m = np.empty(n)
    for k in range(3):
        out_v[:, k] = np.bincount(inv, weights=verts[:, k], minlength=n) / cnt
        out_n[:, k] = np.bincount(inv, weights=norms[:, k], minlength=n) / cnt
        out_c[:, k] = np.bincount(inv, weights=cols[:, k], minlength=n) / cnt
    out_r = np.bincount(inv, weights=rough, minlength=n) / cnt
    out_m = np.bincount(inv, weights=metal, minlength=n) / cnt
    t = inv[tris]
    good = ((t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2]))
    t = t[good]
    # normais por area (mantem leitura das faces chapadas depois do clustering)
    ln = np.linalg.norm(out_n, axis=1, keepdims=True)
    out_n = out_n / np.maximum(ln, 1e-9)
    return out_v, out_n, out_c, out_r, out_m, t.astype(np.int64)


class Kit:
    """Cache de pecas do kit: name -> Mesh (copia barata por uso)."""

    def __init__(self):
        self._cache = {}
        os.makedirs(GEN, exist_ok=True)

    def raw(self, name, sub="city"):
        """Malha crua (sem escala) do .glb, com cache em npz."""
        key = f"{sub}__{name}"
        if key in self._cache:
            return self._cache[key]
        npz = os.path.join(GEN, key + ".npz")
        if os.path.exists(npz):
            d = np.load(npz)
            arr = (d["v"], d["n"], d["c"], d["r"], d["m"], d["t"])
        else:
            path = os.path.join(CC0, "quaternius-models", sub, name + ".glb")
            arr = _bake(path)
            np.savez_compressed(npz, v=arr[0], n=arr[1], c=arr[2], r=arr[3],
                                m=arr[4], t=arr[5])
        self._cache[key] = arr
        return arr

    def mesh(self, name, sub="city", scale=None, cell=0.05, rot_y=0.0,
             offset=(0.0, 0.0, 0.0), target_tris=None, tint=1.0, rough=None,
             foliage_center=None):
        """Devolve um Mesh pronto (clonado) posicionado no mundo."""
        v, n, c, r, m, t = (x.copy() for x in self.raw(name, sub))
        if target_tris:
            # escolhe a celula que chega mais perto do alvo de triangulos
            lo, hi = 0.02, 1.20
            best, best_err = None, 1e18
            for _ in range(9):
                mid = 0.5 * (lo + hi)
                cand = _cluster(v, n, c, r, m, t, mid)
                err = abs(len(cand[5]) - target_tris)
                if err < best_err:
                    best, best_err = cand, err
                if len(cand[5]) > target_tris:
                    lo = mid
                else:
                    hi = mid
            v, n, c, r, m, t = best
        elif cell:
            v, n, c, r, m, t = _cluster(v, n, c, r, m, t, cell)
        if scale:
            s = np.array(scale, dtype=np.float64)
            v = v * s
            n = n / np.maximum(np.abs(s), 1e-9)
            n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        if rot_y:
            ca, sa = np.cos(rot_y), np.sin(rot_y)
            R = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
            v = v @ R.T
            n = n @ R.T
        # copa de arvore: normais radiais (cartoes cruzados viram volume)
        if foliage_center is not None:
            fc = np.array(foliage_center, dtype=np.float64)
            d = v - fc
            d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
            n = 0.35 * n + 0.65 * d
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        v = v + np.array(offset, dtype=np.float64)
        me = Mesh(v, n, t)
        me.albedo = np.clip(c, 0, 1) * float(tint)
        me.rough = r if rough is None else np.full(len(v), rough)
        me.metal = m
        me.ao = np.ones(len(v))
        return me


KIT = Kit()


def bounds(name, sub="city"):
    v = KIT.raw(name, sub)[0]
    return v.min(0), v.max(0)
