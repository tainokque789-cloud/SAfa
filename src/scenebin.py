"""Packs a frame description into the binary format consumed by src/raster.c."""
import struct
import numpy as np
from mathutil import look_at, perspective

MAGIC = b"S3D2"


class Scene:
    def __init__(self, w=1080, h=1920, ss=2):
        self.w, self.h, self.ss = w, h, ss
        self.eye = np.array([0.0, 1.6, -4.0])
        self.target = np.array([0.0, 1.2, 0.0])
        self.up = np.array([0.0, 1.0, 0.0])
        self.fov = 42.0
        self.lights = []
        self.sky = (0.02, 0.03, 0.06)
        self.exposure = 1.15
        self.bloom = 0.55
        self.vignette = 0.28
        self.grain = 0.006
        self.fog_density = 0.028
        self.fog_color = (0.03, 0.045, 0.085)
        self.shadow_on = 1
        self.sm = (1536, 1536)
        self.shadow_center = (0.0, 1.0, 0.0)
        self.shadow_half = 7.5
        self.shadow_bias = 0.03
        self.shadow_strength = 0.75
        self.texture_path = None      # arquivo RGBA cru (int32 w, h, ch + pixels)
        # sort so painter order is predictable: reflection -> floor -> opaque -> additive
        self.batches = []

    def light(self, kind="dir", dir=(0, 1, 0), color=(1, 1, 1), intensity=1.0,
              shadow=0.0, radius=6.0):
        self.lights.append(dict(kind=kind, dir=dir, color=color, intensity=intensity,
                                shadow=shadow, radius=radius))

    def add(self, mesh, mode="opaque", alpha=1.0, order=None, tex=False, cull=True):
        """mode: opaque(0) | alpha(1) | additive(2) | nocast(3) | decal(4).
        tex=True amostra a textura RGBA do `Scene.texture_path` no UV do vertice.
        cull=False rasteriza os dois lados (kits CC0 sao doubleSided)."""
        if mesh is None or len(mesh.tris) == 0:
            return
        b = dict(mesh=mesh, mode={"opaque": 0, "alpha": 1, "additive": 2,
                                  "nocast": 3, "decal": 4}[mode],
                 alpha=alpha, tex=1 if tex else 0, cull=1 if cull else 0,
                 order=len(self.batches) if order is None else order)
        self.batches.append(b)

    def view_proj(self):
        view = look_at(self.eye, self.target, self.up)
        proj = perspective(self.fov, self.w / float(self.h), 0.05, 300.0)
        return proj @ view

    def light_view_proj(self):
        ld = np.array(self.lights[0]["dir"], dtype=np.float64) if self.lights else np.array([0.5, 1.0, 0.4])
        ld = ld / (np.linalg.norm(ld) + 1e-12)
        center = np.array(self.shadow_center, dtype=np.float64)
        hh = self.shadow_half
        dist = hh * 4.0                 # luz a 4*half do centro
        depth_half = hh * 2.0           # só +-2*half de profundidade mapeia (evita
        eye = center + ld * dist        # geometria colada na luz "escurecer tudo")
        view = look_at(eye, center, (0, 1, 0))
        ortho = np.array([[1 / hh, 0, 0, 0],
                          [0, 1 / hh, 0, 0],
                          [0, 0, 1 / depth_half, dist / depth_half],
                          [0, 0, 0, 1]], dtype=np.float64)
        return ortho @ view

    def write(self, path):
        batches = sorted(self.batches, key=lambda b: b["order"])
        vp = self.view_proj()
        lvp = self.light_view_proj()
        buf = bytearray()
        buf += MAGIC
        buf += struct.pack("<iii", self.w, self.h, self.ss)
        buf += struct.pack("<3f", *[float(v) for v in self.eye])
        buf += struct.pack("<16f", *[float(v) for v in vp.reshape(-1)])
        buf += struct.pack("<i", len(self.lights))
        for L in self.lights:
            kind = 0 if L["kind"] == "dir" else 1
            buf += struct.pack("<i", kind)
            buf += struct.pack("<3f", *[float(v) for v in L["dir"]])
            buf += struct.pack("<3f", *[float(v) for v in L["color"]])
            buf += struct.pack("<f", float(L["intensity"]))
            buf += struct.pack("<f", float(L["shadow"]))
            buf += struct.pack("<f", float(L["radius"]))
        buf += struct.pack("<3f", *[float(v) for v in self.sky])
        buf += struct.pack("<fffff", float(self.exposure), float(self.bloom),
                           float(self.vignette), float(self.grain), float(self.fog_density))
        buf += struct.pack("<3f", *[float(v) for v in self.fog_color])
        buf += struct.pack("<iii", int(self.shadow_on), int(self.sm[0]), int(self.sm[1]))
        buf += struct.pack("<16f", *[float(v) for v in lvp.reshape(-1)])
        buf += struct.pack("<ff", float(self.shadow_bias), float(self.shadow_strength))
        tp = (self.texture_path or "").encode("utf-8")
        buf += struct.pack("<i", len(tp)) + tp
        buf += struct.pack("<i", len(batches))
        for b in batches:
            m = b["mesh"]
            nv = len(m.verts)
            nt = len(m.tris)
            buf += struct.pack("<ifii", int(b["mode"]), float(b["alpha"]),
                               int(b.get("tex", 0)), int(b.get("cull", 1)))
            buf += struct.pack("<ii", nv, nt)
            uv = getattr(m, "uv", None)
            if uv is None:
                uv = np.zeros((nv, 2))
            vdata = np.concatenate([m.verts, m.normals, m.albedo,
                                    m.emi,
                                    m.rough[:, None], m.metal[:, None], m.ao[:, None],
                                    np.asarray(uv, dtype=np.float64)[:, :2]],
                                   axis=1).astype(np.float32)
            buf += vdata.tobytes()
            buf += m.tris.astype(np.int32).tobytes()
        with open(path, "wb") as f:
            f.write(buf)
        return len(buf)
