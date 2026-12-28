"""Construtores de malha paramétrica (grids varridos, tubos, revoluções, caixas)."""
import numpy as np
from .mat3 import norm, F32
from .raster import Mesh


def _attr(val, P, k):
    """Aceita escalar, tupla constante, (N,), (N,k) ou callable(P)->array."""
    if callable(val):
        val = val(P)
    arr = np.asarray(val, F32)
    n = len(P)
    if arr.ndim == 0:
        return np.full(n, float(arr), F32) if k == 1 else np.full((n, k), float(arr), F32)
    if k == 1:
        if arr.size == 1:
            return np.full(n, float(arr), F32)
        return arr.reshape(-1)
    if arr.ndim == 1:
        if arr.size == k:
            return np.tile(arr, (n, 1))
        if arr.size == n:
            return np.repeat(arr[:, None], k, axis=1)
        raise ValueError("atributo com forma inesperada: %s" % (arr.shape,))
    return arr.reshape(-1, k)


def grid_mesh(P, alb=(0.5, 0.5, 0.5), rough=0.6, metal=0.0, emis=(0, 0, 0),
              mid=0, want=None, cull=True, wrap_u=False, wrap_v=False):
    P = np.asarray(P, F32)
    nu, nv, _ = P.shape
    du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    n = norm(np.cross(du, dv))
    Q = P.reshape(-1, 3)
    n = n.reshape(-1, 3)
    if want is not None:
        if np.mean(np.einsum("ij,j->i", n, np.asarray(want, F32))) < 0:
            n = -n
    else:
        c = Q.mean(0)
        if np.mean(np.einsum("ij,ij->i", n, Q - c)) < 0:
            n = -n
    i = np.arange(nu - 1)[:, None]
    j = np.arange(nv - 1)[None, :]
    a = i * nv + j; b = (i + 1) * nv + j
    c = (i + 1) * nv + j + 1; d = i * nv + j + 1
    tri = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3),
                          np.stack([a, c, d], -1).reshape(-1, 3)])
    return Mesh(Q, tri, n, _attr(alb, Q, 3), _attr(rough, Q, 1), _attr(metal, Q, 1),
                _attr(emis, Q, 3), _attr(mid, Q, 1), cull)


def frames_along(path):
    path = np.asarray(path, F32)
    k = len(path)
    tg = np.gradient(path, axis=0)
    tg = norm(tg)
    ref = np.array([0.0, 1.0, 0.0], F32)
    if abs(np.dot(tg[0], ref)) > 0.9:
        ref = np.array([1.0, 0.0, 0.0], F32)
    u = norm(np.cross(tg[0], ref))
    us = [u]
    for i in range(1, k):
        v = us[-1] - tg[i] * np.dot(us[-1], tg[i])
        us.append(norm(v))
    us = np.stack(us)
    vs = norm(np.cross(tg, us))
    return tg, us, vs


def tube(path, radii, sides=12, prof=None, scale=None, cap0=True, cap1=True,
         alb=(0.5, 0.5, 0.5), rough=0.6, metal=0.0, emis=(0, 0, 0), mid=0, cull=True,
         want=None, twist=0.0):
    """Tubo varrido com seção opcional (m,2) por t; pontas arredondadas opcionais."""
    path = np.asarray(path, F32)
    k = len(path)
    tg, us, vs = frames_along(path)
    rad = np.asarray(radii, F32) * np.ones(k, F32) if np.isscalar(radii) else np.asarray(radii, F32)
    if prof is None:
        ang = np.linspace(0, 2 * np.pi, sides, endpoint=False) + twist
        pr = np.stack([np.cos(ang), np.sin(ang)], 1)
    else:
        pr = np.asarray(prof, F32)
    m = len(pr)
    if scale is None:
        sc = np.ones((k, 2), F32)
    else:
        sc = np.asarray(scale, F32)
        if sc.ndim == 1:
            sc = np.stack([sc, sc], 1)
    rings = []
    for i in range(k):
        su, sv = sc[i] * rad[i]
        p = path[i] + us[i] * (pr[:, 0] * su)[:, None] + vs[i] * (pr[:, 1] * sv)[:, None]
        rings.append(p)
    body = np.stack(rings)  # (k,m,3)
    parts = []
    if cap0:
        caps = []
        for f in (0.72, 0.42):
            pass
        d = -tg[0]
        caprings = []
        for f in (0.75, 0.45):
            r = np.sqrt(max(1 - f * f, 0.01))
            p = path[0] + d * (rad[0] * f) + us[0] * (pr[:, 0] * sc[0, 0] * rad[0] * r)[:, None] \
                + vs[0] * (pr[:, 1] * sc[0, 1] * rad[0] * r)[:, None]
            caprings.append(p)
        caprings.append(np.repeat((path[0] + d * rad[0])[None, :], m, 0))
        parts.append(np.stack(caprings))
    parts.append(body)
    if cap1:
        d = tg[-1]
        caprings = []
        for f in (0.75, 0.45):
            r = np.sqrt(max(1 - f * f, 0.01))
            p = path[-1] + d * (rad[-1] * f) + us[-1] * (pr[:, 0] * sc[-1, 0] * rad[-1] * r)[:, None] \
                + vs[-1] * (pr[:, 1] * sc[-1, 1] * rad[-1] * r)[:, None]
            caprings.append(p)
        caprings.append(np.repeat((path[-1] + d * rad[-1])[None, :], m, 0))
        parts.append(np.stack(caprings))
    P = np.concatenate(parts, 0)  # (nu, m, 3)
    if not cap0:
        P = np.concatenate([P, body], 0)
    return grid_mesh(P, alb=alb, rough=rough, metal=metal, emis=emis, mid=mid,
                     want=want, cull=cull)


def revolve(profile, sides=16, alb=(0.5, 0.5, 0.5), rough=0.6, metal=0.0,
            emis=(0, 0, 0), mid=0, want=None, cull=True, deform=None):
    """profile: (k,2) de (raio, altura) em torno do eixo Y."""
    prof = np.asarray(profile, F32)
    ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    r = prof[:, 0:1]; y = prof[:, 1:2]
    X = r * np.cos(ang)[None, :]
    Z = r * np.sin(ang)[None, :]
    Y = np.repeat(y, sides, 1)
    P = np.stack([X, Y, Z], -1)
    if deform is not None:
        P = deform(P)
    return grid_mesh(P, alb=alb, rough=rough, metal=metal, emis=emis, mid=mid,
                     want=(0, 0, 1) if want is None else want, cull=cull)


def sphere(radius=1.0, nu=20, nv=28, deform=None, alb=(0.5, 0.5, 0.5), rough=0.6,
           metal=0.0, emis=(0, 0, 0), mid=0, cull=True, want=None):
    th = np.linspace(0.001, np.pi - 0.001, nu)[:, None]
    ph = np.linspace(0, 2 * np.pi, nv, endpoint=False)[None, :]
    x = np.sin(th) * np.cos(ph); z = np.sin(th) * np.sin(ph)
    y = np.cos(th) * np.ones_like(x)
    P = np.stack([x, y, z], -1) * radius
    if deform is not None:
        P = deform(P)
    return grid_mesh(P, alb=alb, rough=rough, metal=metal, emis=emis, mid=mid,
                     want=want, cull=cull)


def plane(origin, eu, ev, nu=2, nv=2, alb=(0.5, 0.5, 0.5), rough=0.6, metal=0.0,
          emis=(0, 0, 0), mid=0, bias=0.0, cull=True, deform=None):
    o = np.asarray(origin, F32); eu = np.asarray(eu, F32); ev = np.asarray(ev, F32)
    a = np.linspace(0, 1, nu)[:, None, None]
    b = np.linspace(0, 1, nv)[None, :, None]
    P = o + eu * a + ev * b
    if deform is not None:
        P = deform(P)
    if bias:
        n = norm(np.cross(eu, ev))
        P = P + n * bias
    return grid_mesh(P, alb=alb, rough=rough, metal=metal, emis=emis, mid=mid,
                     want=norm(np.cross(eu, ev)), cull=cull)


def box(center, size, alb=(0.5, 0.5, 0.5), rough=0.6, metal=0.0, emis=(0, 0, 0), mid=0,
        bevel=0.0):
    cx, cy, cz = center; sx, sy, sz = (np.asarray(size, F32) * 0.5)
    verts = []
    tris = []
    nrm = []
    faces = [((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0)),
             ((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
             ((0, 1, 0), (0, 0, 1), (1, 0, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1))]
    for n, u, v in faces:
        n = np.array(n, F32); u = np.array(u, F32); v = np.array(v, F32)
        h = np.array([sx, sy, sz], F32)
        c = np.array([cx, cy, cz], F32) + n * (h * np.abs(n)).sum()
        eu = u * (h * np.abs(u)).sum() * 2
        ev = v * (h * np.abs(v)).sum() * 2
        base = len(verts)
        for a in (0, 1):
            for b in (0, 1):
                verts.append(c - eu * 0.5 - ev * 0.5 + eu * a + ev * b)
                nrm.append(n)
        tris += [[base, base + 1, base + 3], [base, base + 3, base + 2]]
    V = np.array(verts, F32); Nn = np.array(nrm, F32); Tr = np.array(tris, np.int32)
    return Mesh(V, Tr, Nn, _attr(alb, V, 3), _attr(rough, V, 1), _attr(metal, V, 1),
                _attr(emis, V, 3), _attr(mid, V, 1), True)


def torus(R=1.0, r=0.1, nu=16, nv=8, alb=(1, 1, 1), rough=0.4, metal=0.0,
          emis=(0, 0, 0), mid=0, cull=True, want=None):
    a = np.linspace(0, 2 * np.pi, nu, endpoint=False)[:, None]
    b = np.linspace(0, 2 * np.pi, nv, endpoint=False)[None, :]
    x = (R + r * np.cos(b)) * np.cos(a)
    z = (R + r * np.cos(b)) * np.sin(a)
    y = r * np.sin(b) * np.ones_like(a)
    P = np.stack([x, y, z], -1)
    return grid_mesh(P, alb=alb, rough=rough, metal=metal, emis=emis, mid=mid,
                     want=want, cull=cull)


def noise2(x, y, seed=0):
    """Ruído de valor 2D barato (soma de senos com fases determinísticas)."""
    rng = np.random.default_rng(int(abs(seed)*7919) % (2**31))
    x = np.asarray(x, F32); y = np.asarray(y, F32)
    x, y = np.broadcast_arrays(x, y)
    out = np.zeros(x.shape, F32)
    amp = 1.0
    fx, fy = 1.0, 1.0
    for i in range(4):
        px, py = rng.uniform(0, 6.28, 2)
        out += amp * np.sin(x * fx * 2.1 + px) * np.sin(y * fy * 1.7 + py)
        amp *= 0.55; fx *= 2.3; fy *= 2.7
    return out


def patch_sphere(radius=1.0, th0=0.2, th1=1.2, ph0=-2.2, ph1=-1.0, nu=10, nv=12,
                 center=(0, 0, 0), deform=None, **kw):
    th = np.linspace(th0, th1, nu)[:, None]
    ph = np.linspace(ph0, ph1, nv)[None, :]
    x = np.sin(th) * np.cos(ph); z = np.sin(th) * np.sin(ph)
    y = np.cos(th) * np.ones_like(x)
    P = np.stack([x, y, z], -1) * radius + np.asarray(center, F32)
    if deform is not None:
        P = deform(P)
    return grid_mesh(P, **kw)


def disc(radius=1.0, sides=18, rings=3, center=(0, 0, 0), normal=(0, 0, -1), **kw):
    n = norm(np.asarray(normal, F32))
    ref = np.array([0.0, 1.0, 0.0], F32)
    if abs(np.dot(n, ref)) > 0.9:
        ref = np.array([1.0, 0.0, 0.0], F32)
    u = norm(np.cross(n, ref)); v = np.cross(n, u)
    r = np.linspace(0.02, 1.0, max(rings, 2))[:, None] * radius
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)[None, :]
    P = (np.asarray(center, F32)[None, None, :] + n[None, None, :] * 0.0
         + u[None, None, :] * (r * np.cos(a))[..., None]
         + v[None, None, :] * (r * np.sin(a))[..., None])
    m = grid_mesh(P, want=n, **kw)
    return m


def arc(center, radius, a0, a1, n=9, plane="xz", y_scale=1.0):
    a = np.linspace(a0, a1, n)
    c = np.asarray(center, F32)
    if plane == "xz":
        P = np.stack([np.cos(a) * radius, np.zeros_like(a) * y_scale, np.sin(a) * radius], -1)
    else:
        P = np.stack([np.cos(a) * radius, np.sin(a) * radius * y_scale, np.zeros_like(a)], -1)
    return P + c


def dome_cap(p0, axis, radius, squash, prof, sc, fracs=(0.75, 0.45)):
    """rings de fechamento arredondado na ponta p0 na direção axis."""
    rings = []
    for f in fracs:
        r = np.sqrt(max(1 - f * f, 0.02))
        rings.append(p0 + axis * (radius * f)
                     + sc[0] * prof[:, 0:1] * (radius * r)
                     + sc[1] * prof[:, 1:2] * (radius * r))
    rings.append(np.repeat(p0[None, :] + (axis * radius)[None, :], len(prof), 0))
    return rings
