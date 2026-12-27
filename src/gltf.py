"""Leitor glTF 2.0 / GLB (CC0) usado para trazer os kits reais para o pipeline.

Sem dependencia de three.js: le o chunk JSON + BIN, achata a hierarquia de nodes,
extrai POSITION/NORMAL/TEXCOORD_0/COLOR_0 e as texturas baseColor (webp/png/jpeg),
e devolve malhas no nosso formato (verts, normals, tris) com cor por vertice.

A cor por vertice vem de: baseColorFactor * COLOR_0 * amostra(baseColorTexture, uv).
"""
import json
import os
import struct

import numpy as np
from PIL import Image

COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2),
        5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Gltf:
    def __init__(self, path):
        self.dir = os.path.dirname(os.path.abspath(path))
        data = open(path, "rb").read()
        if data[:4] == b"glTF":
            _, _, total = struct.unpack_from("<III", data, 0)
            off, js, bins = 12, None, []
            while off < total:
                clen, ctype = struct.unpack_from("<II", data, off)
                off += 8
                chunk = data[off:off + clen]
                off += clen
                if ctype == 0x4E4F534A:
                    js = json.loads(chunk.decode("utf-8"))
                elif ctype == 0x004E4942:
                    bins.append(chunk)
            self.json = js
            self.bin = bins[0] if bins else b""
        else:                                          # .gltf com .bin externo
            self.json = json.loads(data.decode("utf-8"))
            bufs = []
            for b in self.json.get("buffers", []):
                uri = b.get("uri", "")
                if uri.startswith("data:"):
                    import base64
                    bufs.append(base64.b64decode(uri.split(",", 1)[1]))
                elif uri:
                    bufs.append(open(os.path.join(self.dir, uri), "rb").read())
            self.bin = bufs[0] if bufs else b""
        self._img_cache = {}

    # ---------------------------------------------------------------- accessors
    def data(self, idx):
        acc = self.json["accessors"][idx]
        n = NCOMP[acc["type"]]
        fmt, size = COMP[acc["componentType"]]
        bv = self.json["bufferViews"][acc["bufferView"]]
        base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride") or (size * n)
        count = acc["count"]
        if stride == size * n:
            arr = np.frombuffer(self.bin, dtype=np.dtype("<" + fmt),
                                count=count * n, offset=base).reshape(count, n)
        else:
            out = np.empty((count, n), dtype=np.dtype("<" + fmt))
            for i in range(count):
                out[i] = np.frombuffer(self.bin, dtype=np.dtype("<" + fmt),
                                       count=n, offset=base + i * stride)
            arr = out
        if acc.get("normalized") and acc["componentType"] != 5126:
            mx = {5121: 255.0, 5123: 65535.0, 5120: 127.0, 5122: 32767.0}[acc["componentType"]]
            arr = arr.astype(np.float64) / mx
        return arr.astype(np.float64)

    # ---------------------------------------------------------------- imagens
    def image(self, idx):
        if idx in self._img_cache:
            return self._img_cache[idx]
        im = self.json["images"][idx]
        if "bufferView" in im:
            bv = self.json["bufferViews"][im["bufferView"]]
            base = bv.get("byteOffset", 0)
            raw = self.bin[base:base + bv["byteLength"]]
        else:
            raw = open(os.path.join(self.dir, im["uri"]), "rb").read()
        import io
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        self._img_cache[idx] = np.asarray(img, dtype=np.float64) / 255.0
        return self._img_cache[idx]

    # ---------------------------------------------------------------- nodes
    @staticmethod
    def _mat(node):
        if "matrix" in node:
            return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
        t = np.array(node.get("translation", [0, 0, 0]), dtype=np.float64)
        r = node.get("rotation", [0, 0, 0, 1])
        s = np.array(node.get("scale", [1, 1, 1]), dtype=np.float64)
        x, y, z, w = r
        rot = np.array([
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m = np.eye(4)
        m[:3, :3] = rot @ np.diag(s)
        m[:3, 3] = t
        return m

    def primitives(self):
        """Devolve dicts prontos para virar Mesh: verts/normals/uv/cols/tris/material."""
        out = []
        scene = self.json.get("scenes", [{}])[self.json.get("scene", 0)]
        stack = [(i, np.eye(4)) for i in scene.get("nodes", list(range(len(self.json.get("nodes", [])))))]
        while stack:
            ni, parent = stack.pop()
            node = self.json["nodes"][ni]
            world = parent @ self._mat(node)
            if "mesh" in node:
                mesh = self.json["meshes"][node["mesh"]]
                for pr in mesh["primitives"]:
                    if pr.get("mode", 4) != 4:
                        continue
                    pos = self.data(pr["attributes"]["POSITION"])
                    nrm = (self.data(pr["attributes"]["NORMAL"])
                           if "NORMAL" in pr["attributes"] else None)
                    uv = (self.data(pr["attributes"]["TEXCOORD_0"])
                          if "TEXCOORD_0" in pr["attributes"] else None)
                    col = (self.data(pr["attributes"]["COLOR_0"])
                           if "COLOR_0" in pr["attributes"] else None)
                    if "indices" in pr:
                        tris = self.data(pr["indices"]).astype(np.int64).reshape(-1)
                    else:
                        tris = np.arange(len(pos))
                    out.append(dict(pos=pos, nrm=nrm, uv=uv, col=col,
                                    tris=tris.reshape(-1, 3),
                                    mat=self.json.get("materials", [{}])[pr["material"]]
                                    if "material" in pr else {},
                                    name=node.get("name", ""),
                                    world=world))
            for ch in node.get("children", []):
                stack.append((ch, world))
        return out

    def material_color(self, mat, uv=None):
        """baseColorFactor * (COLOR_0) * amostra da textura baseColor no UV."""
        pbr = mat.get("pbrMetallicRoughness", {})
        base = np.array(pbr.get("baseColorFactor", [1, 1, 1, 1])[:3], dtype=np.float64)
        tex = None
        if "baseColorTexture" in pbr:
            ti = self.json["textures"][pbr["baseColorTexture"]["index"]]
            src = ti.get("source")
            if src is None:                      # EXT_texture_webp guarda em extensions
                for ext in ti.get("extensions", {}).values():
                    if "source" in ext:
                        src = ext["source"]
                        break
            tex = self.image(src) if src is not None else None
        rough = float(pbr.get("roughnessFactor", 0.85))
        metal = float(pbr.get("metallicFactor", 0.0))
        return base, tex, rough, metal


def sample_tex(tex, uv):
    """Amostragem bilinear com wrap, vetorizada."""
    if tex is None:
        return None
    h, w = tex.shape[:2]
    u = np.mod(uv[:, 0], 1.0) * w - 0.5
    v = np.mod(uv[:, 1], 1.0) * h - 0.5
    x0 = np.floor(u).astype(np.int64)
    y0 = np.floor(v).astype(np.int64)
    fx = (u - x0)[:, None]
    fy = (v - y0)[:, None]
    x0 %= w
    y0 %= h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    c00 = tex[y0, x0]
    c10 = tex[y0, x1]
    c01 = tex[y1, x0]
    c11 = tex[y1, x1]
    return (c00 * (1 - fx) * (1 - fy) + c10 * fx * (1 - fy)
            + c01 * (1 - fx) * fy + c11 * fx * fy)
