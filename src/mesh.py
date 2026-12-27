"""Procedural 3D mesh primitives + a Mesh container carrying per-vertex material data.

All primitives are wound so that outside faces are COUNTER-CLOCKWISE when seen from
outside, matching the rasterizer's backface cull (front faces = negative signed area
in the y-down screen space).
"""
import numpy as np
from mathutil import apply, apply_dir, normal_matrix, identity

F = np.float32


class Mesh:
    __slots__ = ("verts", "normals", "tris", "albedo", "rough", "metal", "emi", "ao", "uv")

    def __init__(self, verts, normals, tris):
        self.verts = np.asarray(verts, dtype=np.float64).reshape(-1, 3)
        self.normals = np.asarray(normals, dtype=np.float64).reshape(-1, 3)
        self.tris = np.asarray(tris, dtype=np.int32).reshape(-1, 3)
        n = len(self.verts)
        self.albedo = np.tile(np.array([0.6, 0.6, 0.6]), (n, 1))
        self.rough = np.full(n, 0.5)
        self.metal = np.zeros(n)
        self.emi = np.zeros((n, 3))
        self.ao = np.ones(n)
        self.uv = np.zeros((n, 2))

    # ---- material painting -------------------------------------------------
    def paint(self, albedo=None, rough=None, metal=None, emi=None, emi_strength=1.0, ao=None):
        if albedo is not None:
            self.albedo = np.tile(np.asarray(albedo, dtype=np.float64), (len(self.verts), 1))
        if rough is not None:
            self.rough = np.full(len(self.verts), float(rough))
        if metal is not None:
            self.metal = np.full(len(self.verts), float(metal))
        if emi is not None:
            e = np.asarray(emi, dtype=np.float64) * float(emi_strength)
            self.emi = np.tile(e, (len(self.verts), 1))
        if ao is not None:
            self.ao = np.full(len(self.verts), float(ao))
        return self

    def tint(self, factor):
        self.albedo = self.albedo * float(factor)
        return self

    def scale_emi(self, factor):
        self.emi = self.emi * float(factor)
        return self

    def ao_gradient(self, y0, y1, v0, v1):
        y = self.verts[:, 1]
        t = np.clip((y - y0) / max(y1 - y0, 1e-6), 0, 1)
        self.ao = v0 + (v1 - v0) * t
        return self

    # ---- transforms --------------------------------------------------------
    def transform(self, m):
        self.verts = apply(m, self.verts)
        nm = normal_matrix(m)
        self.normals = apply_dir(nm, self.normals)
        ln = np.linalg.norm(self.normals, axis=1, keepdims=True)
        self.normals /= np.maximum(ln, 1e-9)
        return self

    def mirror_y(self):
        """Mirror across the floor plane, flipping winding to keep normals outward."""
        self.verts = self.verts * np.array([1.0, -1.0, 1.0])
        self.normals = self.normals * np.array([1.0, -1.0, 1.0])
        self.normals /= np.maximum(np.linalg.norm(self.normals, axis=1, keepdims=True), 1e-9)
        t = self.tris.copy()
        self.tris = t[:, [0, 2, 1]]
        self.emi = self.emi * 0.55
        self.albedo = self.albedo * 0.55
        return self

    def copy(self):
        m = Mesh(self.verts.copy(), self.normals.copy(), self.tris.copy())
        m.uv = self.uv.copy()
        m.albedo = self.albedo.copy()
        m.rough = self.rough.copy()
        m.metal = self.metal.copy()
        m.emi = self.emi.copy()
        m.ao = self.ao.copy()
        return m

    def shift(self, x=0.0, y=0.0, z=0.0):
        self.verts = self.verts + np.array([x, y, z])
        return self


def merge(meshes):
    meshes = [m for m in meshes if m is not None and len(m.tris) > 0]
    if not meshes:
        return Mesh(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int32))
    off = 0
    vs, ns, ts, al, ro, me, em, ao = [], [], [], [], [], [], [], []
    for m in meshes:
        vs.append(m.verts)
        ns.append(m.normals)
        ts.append(m.tris + off)
        off += len(m.verts)
        al.append(m.albedo)
        ro.append(m.rough)
        me.append(m.metal)
        em.append(m.emi)
        ao.append(m.ao)
    out = Mesh(np.concatenate(vs), np.concatenate(ns), np.concatenate(ts))
    out.albedo = np.concatenate(al)
    out.rough = np.concatenate(ro)
    out.metal = np.concatenate(me)
    out.emi = np.concatenate(em)
    out.ao = np.concatenate(ao)
    return out


# --------------------------------------------------------------------------
# primitives
# --------------------------------------------------------------------------
def sphere(radius=1.0, seg=24, rings=16, exponent=1.0, y_scale=1.0):
    """UV sphere. exponent<1 gives a chamfered (superellipsoid) silhouette."""
    verts, normals, tris = [], [], []
    for i in range(rings + 1):
        v = i / rings
        theta = v * np.pi
        st, ct = np.sin(theta), np.cos(theta)
        for j in range(seg):
            u = j / seg
            phi = u * 2 * np.pi
            sp, cp = np.sin(phi), np.cos(phi)
            p = np.array([st * cp, ct, st * sp])
            if exponent != 1.0:
                s = np.sign(p) * np.abs(p) ** exponent
                ln = np.linalg.norm(s) + 1e-12
                s = s / ln
                d = np.array([sp * cp, ct, sp * sp]) * 0.0 + p
                n = np.sign(d) * np.abs(d) ** (1.0 - exponent)
                ln2 = np.linalg.norm(n) + 1e-12
                p = s
                n = n / ln2
            else:
                n = p
            verts.append([p[0] * radius, p[1] * radius * y_scale, p[2] * radius])
            normals.append(n)
    for i in range(rings):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            tris.append([a, c, b])
            tris.append([b, c, d])
    return Mesh(np.array(verts), np.array(normals), np.array(tris))


def dome(radius=1.0, seg=24, rings=8, theta_max=1.2, y_scale=1.0):
    """Calota esférica aberta (de theta=0 até theta_max) — usada para cabelo,
    de modo que o volume cubra topo/nuca sem invadir o rosto."""
    verts, normals, tris = [], [], []
    for i in range(rings + 1):
        theta = (i / rings) * theta_max
        st, ct = np.sin(theta), np.cos(theta)
        for j in range(seg):
            phi = j / seg * 2 * np.pi
            sp, cp = np.sin(phi), np.cos(phi)
            n = np.array([st * cp, ct, st * sp])
            verts.append([n[0] * radius, n[1] * radius * y_scale, n[2] * radius])
            normals.append(n)
    for i in range(rings):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            tris.append([a, c, b])
            tris.append([b, c, d])
    return Mesh(np.array(verts), np.array(normals), np.array(tris))


def capsule(p0, p1, radius, seg=16, rings=6):
    """Capsule between two points (cylinder body + hemispherical caps)."""
    p0 = np.asarray(p0, dtype=np.float64)
    p1 = np.asarray(p1, dtype=np.float64)
    axis = p1 - p0
    length = np.linalg.norm(axis)
    if length < 1e-9:
        m = sphere(radius, seg, rings)
        return m.shift(*p0)
    zhat = axis / length
    tmp = np.array([0.0, 1.0, 0.0]) if abs(zhat[1]) < 0.95 else np.array([1.0, 0.0, 0.0])
    xhat = np.cross(zhat, tmp)
    xhat /= np.linalg.norm(xhat)
    yhat = np.cross(zhat, xhat)

    verts, normals, tris = [], [], []

    def push(p, n):
        verts.append(p)
        normals.append(n)

    # body: rings along axis (skip caps here), plus hemispheres
    body_rings = [0.0, 1.0]
    for t in body_rings:
        c = p0 + axis * t
        for j in range(seg):
            a = j / seg * 2 * np.pi
            n = np.cos(a) * xhat + np.sin(a) * yhat
            push(c + n * radius, n)
    nbody = 2 * seg
    # top cap (at p1)
    for r in range(1, rings + 1):
        th = (r / rings) * (np.pi / 2)
        st, ct = np.sin(th), np.cos(th)
        for j in range(seg):
            a = j / seg * 2 * np.pi
            nr = np.cos(a) * xhat + np.sin(a) * yhat
            n = nr * st + zhat * ct
            push(p1 + n * radius, n)
    # bottom cap (at p0)
    for r in range(1, rings + 1):
        th = (r / rings) * (np.pi / 2)
        st, ct = np.sin(th), np.cos(th)
        for j in range(seg):
            a = j / seg * 2 * np.pi
            nr = np.cos(a) * xhat + np.sin(a) * yhat
            n = nr * st - zhat * ct
            push(p0 + n * radius, n)

    def ring_start(k):
        if k == 0:
            return 0
        if k == 1:
            return seg
        if k <= 1 + rings:
            return nbody + (k - 2) * seg
        return nbody + rings * seg + (k - 2 - rings) * seg

    nrings = 2 + 2 * rings
    for k in range(nrings - 1):
        a0 = ring_start(k)
        a1 = ring_start(k + 1)
        for j in range(seg):
            jn = (j + 1) % seg
            tris.append([a0 + j, a1 + j, a0 + jn])
            tris.append([a0 + jn, a1 + j, a1 + jn])
    return Mesh(np.array(verts), np.array(normals), np.array(tris))


def box(size=(1, 1, 1), bevel=0.12, seg=4):
    """Rounded (chamfered) box built as a superellipsoid-ish quad sphere."""
    sx, sy, sz = size
    ex = max(0.02, min(0.9, bevel))
    verts, normals, tris = [], [], []
    rings_n, seg_n = seg * 4, seg * 4
    for i in range(rings_n + 1):
        v = i / rings_n
        theta = v * np.pi
        ct, st = np.cos(theta), np.sin(theta)
        for j in range(seg_n):
            u = j / seg_n
            phi = u * 2 * np.pi
            cp, sp = np.cos(phi), np.sin(phi)
            # squircle mapping
            pu = np.sign(cp) * np.abs(cp) ** ex
            pv = np.sign(sp) * np.abs(sp) ** ex
            pth = np.sign(ct) * np.abs(ct) ** ex
            pst = np.sign(st) * np.abs(st) ** ex
            p = np.array([pst * pu, pth, pst * pv])
            n = np.array([st * pu, ct, st * pv])
            n /= np.linalg.norm(n) + 1e-12
            verts.append([p[0] * sx * 0.5, p[1] * sy * 0.5, p[2] * sz * 0.5])
            normals.append(n)
    for i in range(rings_n):
        for j in range(seg_n):
            a = i * seg_n + j
            b = i * seg_n + (j + 1) % seg_n
            c = (i + 1) * seg_n + j
            d = (i + 1) * seg_n + (j + 1) % seg_n
            tris.append([a, c, b])
            tris.append([b, c, d])
    return Mesh(np.array(verts), np.array(normals), np.array(tris))


def cylinder(p0, p1, r0, r1=None, seg=20, caps=True):
    if r1 is None:
        r1 = r0
    p0 = np.asarray(p0, dtype=np.float64)
    p1 = np.asarray(p1, dtype=np.float64)
    axis = p1 - p0
    L = np.linalg.norm(axis)
    zhat = axis / (L + 1e-12)
    tmp = np.array([0.0, 1.0, 0.0]) if abs(zhat[1]) < 0.95 else np.array([1.0, 0.0, 0.0])
    xhat = np.cross(zhat, tmp); xhat /= np.linalg.norm(xhat)
    yhat = np.cross(zhat, xhat)
    slope = (r0 - r1) / (L + 1e-9)
    verts, normals, tris = [], [], []
    for k, (c, r) in enumerate(((p0, r0), (p1, r1))):
        for j in range(seg):
            a = j / seg * 2 * np.pi
            nr = np.cos(a) * xhat + np.sin(a) * yhat
            n = nr + zhat * slope
            n /= np.linalg.norm(n)
            verts.append(c + nr * r)
            normals.append(n)
    for j in range(seg):
        jn = (j + 1) % seg
        tris.append([j, seg + j, jn])
        tris.append([jn, seg + j, seg + jn])
    if caps:
        for k, (c, r, sgn) in enumerate(((p1, r1, 1.0), (p0, r0, -1.0))):
            base = len(verts)
            verts.append(c)
            normals.append(zhat * sgn)
            for j in range(seg):
                a = j / seg * 2 * np.pi
                nr = np.cos(a) * xhat + np.sin(a) * yhat
                verts.append(c + nr * r)
                normals.append(zhat * sgn)
            for j in range(seg):
                jn = (j + 1) % seg
                if sgn > 0:
                    tris.append([base, base + 1 + j, base + 1 + jn])
                else:
                    tris.append([base, base + 1 + jn, base + 1 + j])
    return Mesh(np.array(verts), np.array(normals), np.array(tris))


def torus(R=1.0, r=0.2, seg=32, sides=12):
    verts, normals, tris = [], [], []
    for i in range(seg):
        u = i / seg * 2 * np.pi
        cu, su = np.cos(u), np.sin(u)
        for j in range(sides):
            v = j / sides * 2 * np.pi
            cv, sv = np.cos(v), np.sin(v)
            p = np.array([(R + r * cv) * cu, r * sv, (R + r * cv) * su])
            n = np.array([cv * cu, sv, cv * su])
            verts.append(p)
            normals.append(n)
    for i in range(seg):
        for j in range(sides):
            a = i * sides + j
            b = i * sides + (j + 1) % sides
            c = ((i + 1) % seg) * sides + j
            d = ((i + 1) % seg) * sides + (j + 1) % sides
            tris.append([a, c, b])
            tris.append([b, c, d])
    return Mesh(np.array(verts), np.array(normals), np.array(tris))


def plane(w=1.0, d=1.0, nx=1, nz=1, normal_up=True):
    """Plane in XZ, facing +Y."""
    verts, normals, tris = [], [], []
    for i in range(nx + 1):
        for j in range(nz + 1):
            x = (i / nx - 0.5) * w
            z = (j / nz - 0.5) * d
            verts.append([x, 0.0, z])
            normals.append([0.0, 1.0, 0.0])
    for i in range(nx):
        for j in range(nz):
            a = i * (nz + 1) + j
            b = a + 1
            c = (i + 1) * (nz + 1) + j
            d = c + 1
            if normal_up:
                # winding que o rasterizador aceita como face frontal vista de cima
                tris.append([a, c, b])
                tris.append([b, c, d])
            else:
                tris.append([a, b, c])
                tris.append([b, d, c])
    return Mesh(np.array(verts), np.array(normals), np.array(tris))


def quad(w=1.0, h=1.0, facing=(0, 0, 1)):
    """Flat rectangle centered at origin in the plane perpendicular to `facing`."""
    f = np.asarray(facing, dtype=np.float64)
    f = f / (np.linalg.norm(f) + 1e-12)
    up = np.array([0.0, 1.0, 0.0])
    if abs(np.dot(f, up)) > 0.98:
        up = np.array([0.0, 0.0, 1.0])
    x = np.cross(up, f); x /= np.linalg.norm(x)
    y = np.cross(f, x)
    verts = np.array([-x * w / 2 - y * h / 2, x * w / 2 - y * h / 2,
                      x * w / 2 + y * h / 2, -x * w / 2 + y * h / 2])
    normals = np.tile(f, (4, 1))
    tris = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
    return Mesh(verts, normals, tris)


def disc_path(points, radius, seg=8):
    """Chain of capsules following a polyline (used for neon tubes / holo lines)."""
    parts = []
    for i in range(len(points) - 1):
        parts.append(capsule(points[i], points[i + 1], radius, seg=seg, rings=3))
    return merge(parts)
