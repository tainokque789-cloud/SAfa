"""Procedural geometry builders (pure NumPy).

Every builder returns (verts Nx3 float32, normals Nx3, uvs Nx2, tris Mx3 int32).
Coordinates are Y-up, matching three.js conventions (props rest at y=0).
"""
import numpy as np


def _norm(v):
    n = np.linalg.norm(v, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return (v / n).astype(np.float32)


def box(sx=1.0, sy=1.0, sz=1.0):
    """Box centered at origin, per-face uvs (0..1 each face)."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    faces = [
        # (normal, corners CCW seen from outside)
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
        ((1, 0, 0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
        ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ((0, 1, 0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]
    verts, norms, uvs, tris = [], [], [], []
    uvquad = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for n, quad in faces:
        base = len(verts)
        verts.extend(quad)
        norms.extend([n] * 4)
        uvs.extend(uvquad)
        tris.append((base, base + 1, base + 2))
        tris.append((base, base + 2, base + 3))
    return (np.array(verts, np.float32), np.array(norms, np.float32),
            np.array(uvs, np.float32), np.array(tris, np.int32))


def sphere(r=0.5, w=16, h=12):
    """UV sphere centered at origin, smooth normals."""
    verts, uvs = [], []
    for j in range(h + 1):
        v = j / h
        phi = v * np.pi
        for i in range(w + 1):
            u = i / w
            theta = u * 2 * np.pi
            x = r * np.sin(phi) * np.cos(theta)
            y = r * np.cos(phi)
            z = r * np.sin(phi) * np.sin(theta)
            verts.append((x, y, z))
            uvs.append((u, 1 - v))
    verts = np.array(verts, np.float32)
    tris = []
    for j in range(h):
        for i in range(w):
            a = j * (w + 1) + i
            b = a + w + 1
            tris.append((a, a + 1, b))
            tris.append((b, a + 1, b + 1))
    return verts, _norm(verts.copy()), np.array(uvs, np.float32), np.array(tris, np.int32)


def cylinder(r_top=0.5, r_bot=0.5, height=1.0, seg=14, capped=True):
    """Cylinder along +Y, base at -height/2, top at +height/2."""
    verts, norms, uvs, tris = [], [], [], []
    for i in range(seg + 1):
        u = i / seg
        a = u * 2 * np.pi
        ca, sa = np.cos(a), np.sin(a)
        verts.append((r_bot * ca, -height / 2, r_bot * sa))
        verts.append((r_top * ca, height / 2, r_top * sa))
        norms.append((ca, 0, sa))
        norms.append((ca, 0, sa))
        uvs.append((u, 0))
        uvs.append((u, 1))
    for i in range(seg):
        a0 = i * 2
        tris.append((a0, a0 + 1, a0 + 2))
        tris.append((a0 + 2, a0 + 1, a0 + 3))
    if capped:
        cb = len(verts); verts.append((0, -height / 2, 0)); norms.append((0, -1, 0)); uvs.append((.5, .5))
        ct = len(verts); verts.append((0, height / 2, 0)); norms.append((0, 1, 0)); uvs.append((.5, .5))
        for i in range(seg):
            a0 = i * 2
            tris.append((cb, a0, a0 + 2))
            tris.append((ct, a0 + 3, a0 + 1))
    return (np.array(verts, np.float32), np.array(norms, np.float32),
            np.array(uvs, np.float32), np.array(tris, np.int32))


def cone(r=0.5, height=1.0, seg=12):
    return cylinder(0.0, r, height, seg, capped=True)


def torus(r_major=1.0, r_minor=0.18, seg_u=28, seg_v=12, arc=2 * np.pi):
    """Torus in XY plane (ring around Z axis), arc from angle 0."""
    verts, uvs = [], []
    nu = max(2, int(seg_u * arc / (2 * np.pi))) if arc < 2 * np.pi - 1e-6 else seg_u
    closed = arc >= 2 * np.pi - 1e-6
    for j in range(seg_v + 1):
        v = j / seg_v
        b = v * 2 * np.pi
        for i in range(nu + 1):
            u = i / nu
            a = u * arc
            cx = (r_major + r_minor * np.cos(b)) * np.cos(a)
            cy = (r_major + r_minor * np.cos(b)) * np.sin(a)
            cz = r_minor * np.sin(b)
            verts.append((cx, cy, cz))
            uvs.append((u, v))
    verts = np.array(verts, np.float32)
    norms_list = []
    for (x, y, z), (u, v) in zip(verts, [uv for row in [uvs[0:0]] for uv in row] or []):
        pass
    # recompute normals analytically
    norms = np.zeros_like(verts)
    idx = 0
    for j in range(seg_v + 1):
        b = j / seg_v * 2 * np.pi
        for i in range(nu + 1):
            a = i / nu * arc
            cb = np.cos(b)
            n = np.array([cb * np.cos(a), cb * np.sin(a), np.sin(b)], np.float32)
            norms[idx] = n
            idx += 1
    tris = []
    for j in range(seg_v):
        for i in range(nu):
            a0 = j * (nu + 1) + i
            b0 = a0 + nu + 1
            tris.append((a0, a0 + 1, b0))
            tris.append((b0, a0 + 1, b0 + 1))
    return verts, norms, np.array(uvs, np.float32), np.array(tris, np.int32)


def flat_shade(verts, norms, uvs, tris):
    """Explode to non-indexed triangles with face normals (low-poly look)."""
    v = verts[tris].reshape(-1, 3)
    uv = uvs[tris].reshape(-1, 2) if uvs is not None else np.zeros((len(v), 2), np.float32)
    e1 = v[1::3] - v[0::3]
    e2 = v[2::3] - v[0::3]
    fn = np.cross(e1, e2)
    fn = _norm(fn)
    n = np.repeat(fn, 3, axis=0).astype(np.float32)
    t = np.arange(len(v), dtype=np.int32).reshape(-1, 3)
    return v.astype(np.float32), n, uv.astype(np.float32), t


def plane(w=1.0, h=1.0, seg=1):
    """Plane in XY facing +Z, centered at origin."""
    verts, uvs, tris = [], [], []
    for j in range(seg + 1):
        for i in range(seg + 1):
            u, v = i / seg, j / seg
            verts.append(((u - .5) * w, (v - .5) * h, 0))
            uvs.append((u, v))
    for j in range(seg):
        for i in range(seg):
            a = j * (seg + 1) + i
            b = a + seg + 1
            tris.append((a, a + 1, b))
            tris.append((b, a + 1, b + 1))
    norms = np.tile(np.array([[0, 0, 1]], np.float32), (len(verts), 1))
    return (np.array(verts, np.float32), norms,
            np.array(uvs, np.float32), np.array(tris, np.int32))


def disc(radius=1.0, seg=24, rings=3, y_bumps=None):
    """Ground disc in XZ plane (normal +Y). y_bumps: optional callable(x,z)->y."""
    verts = [(0.0, 0.0, 0.0)]
    uvs = [(0.5, 0.5)]
    for r_i in range(1, rings + 1):
        r = radius * r_i / rings
        for i in range(seg):
            a = i / seg * 2 * np.pi
            x, z = r * np.cos(a), r * np.sin(a)
            y = float(y_bumps(x, z)) if y_bumps else 0.0
            verts.append((x, y, z))
            uvs.append((x / (2 * radius) + .5, z / (2 * radius) + .5))
    tris = []
    for i in range(seg):
        tris.append((0, 1 + (i + 1) % seg, 1 + i))
    for r_i in range(1, rings):
        inner = 1 + (r_i - 1) * seg
        outer = inner + seg
        for i in range(seg):
            j = (i + 1) % seg
            tris.append((inner + i, outer + j, outer + i))
            tris.append((inner + i, inner + j, outer + j))
    verts = np.array(verts, np.float32)
    norms = np.tile(np.array([[0, 1, 0]], np.float32), (len(verts), 1))
    return verts, norms, np.array(uvs, np.float32), np.array(tris, np.int32)


def crystal(height=1.0, radius=0.22, seg=6):
    """Elongated bipyramid crystal (point up and down), flat shaded."""
    top = (0, height / 2, 0)
    bot = (0, -height / 2, 0)
    ring = [(radius * np.cos(i / seg * 2 * np.pi), 0, radius * np.sin(i / seg * 2 * np.pi))
            for i in range(seg)]
    verts = [top, bot] + ring
    tris = []
    for i in range(seg):
        j = (i + 1) % seg
        tris.append((0, 2 + j, 2 + i))
        tris.append((1, 2 + i, 2 + j))
    v = np.array(verts, np.float32)
    n = np.zeros_like(v)
    u = np.zeros((len(v), 2), np.float32)
    return flat_shade(v, n, u, np.array(tris, np.int32))


def merge(geoms):
    """Merge list of (verts,norms,uvs,tris) (already transformed)."""
    V, N, U, T = [], [], [], []
    off = 0
    for v, n, u, t in geoms:
        V.append(v); N.append(n); U.append(u)
        T.append(t + off)
        off += len(v)
    return (np.concatenate(V), np.concatenate(N),
            np.concatenate(U), np.concatenate(T))


def transform(geom, mat4):
    """Apply 4x4 matrix to geometry (normals via upper 3x3, renormalized)."""
    v, n, u, t = geom
    vh = np.concatenate([v, np.ones((len(v), 1), np.float32)], axis=1)
    v2 = (vh @ mat4.T)[:, :3].astype(np.float32)
    n2 = (n @ mat4[:3, :3].T)
    ln = np.linalg.norm(n2, axis=1, keepdims=True)
    ln[ln == 0] = 1
    return v2, (n2 / ln).astype(np.float32), u, t
