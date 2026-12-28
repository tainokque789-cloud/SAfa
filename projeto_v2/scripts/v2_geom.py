#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v2_geom.py — geometria procedural tessellada a partir de SDFs de forma fechada.
Nada de caixa/esfera nua: superelipsoide com expoente controla o BEVEL (raio de
arredondamento), cápsula controla membros, toro modulado dá pneus sulcados,
lathe dá o casco do capacete (perfil, não esfera).

Cada mesh é dict: V(n,3) N(n,3) A(n,) ao T(m,3) M(m,) mat_id
"""
import numpy as np

# ---------------------------------------------------------------- util
def _sgn_pow(x, e):
    return np.sign(x) * (np.abs(x) ** e)

def _grid_to_mesh(P, wrap_u=True, wrap_v=False):
    """P: (nv, nu, 3) grade de superfície -> V,N,T com normais suaves."""
    nv, nu = P.shape[:2]
    # normais por diferenças finitas (produto vetorial das tangentes)
    du = np.roll(P, -1, axis=1) - np.roll(P, 1, axis=1)
    dv = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
    if not wrap_v:
        du[[0, -1]] = du[[1, -2]]
        dv[0] = dv[1]; dv[-1] = dv[-2]
    if not wrap_u:
        du[:, [0, -1]] = du[:, [1, -2]]
        dv[:, 0] = dv[:, 1]; dv[:, -1] = dv[:, -2]
    N = np.cross(du, dv)
    ln = np.linalg.norm(N, axis=2, keepdims=True)
    N = np.where(ln > 1e-12, N / np.maximum(ln, 1e-12), np.array([0, 1, 0]))
    V = P.reshape(-1, 3)
    N = N.reshape(-1, 3)
    idx = np.arange(nv * nu).reshape(nv, nu)
    i0 = idx
    i1 = np.roll(idx, -1, axis=1)
    i2 = np.roll(np.roll(idx, -1, axis=1), -1, axis=0)
    i3 = np.roll(idx, -1, axis=0)
    if not wrap_u:
        i1[:, -1] = idx[:, -1]; i2[:, -1] = i3[:, -1]
    if not wrap_v:
        i3[-1] = idx[-1]; i2[-1] = i1[-1]
    a = np.stack([i0, i1, i2], -1).reshape(-1, 3)
    b = np.stack([i0, i2, i3], -1).reshape(-1, 3)
    T = np.concatenate([a, b], 0)
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
    return V, N, T

def superellipsoid(sx, sy, sz, e=0.30, nu=18, nv=12):
    """caixa arredondada real (bevel): e->0 vira caixa com quinas arredondadas."""
    u = np.linspace(-np.pi, np.pi, nu, endpoint=False)
    v = np.linspace(-np.pi / 2, np.pi / 2, nv)
    U, Vv = np.meshgrid(u, v)
    cv = _sgn_pow(np.cos(Vv), e); sv = _sgn_pow(np.sin(Vv), e)
    cu = _sgn_pow(np.cos(U), e);  su = _sgn_pow(np.sin(U), e)
    P = np.stack([sx * cv * cu, sy * sv, sz * cv * su], -1)
    V, N, T = _grid_to_mesh(P, wrap_u=True, wrap_v=False)
    c = np.array([0, 0, 0])
    flip = np.einsum('ij,ij->i', N, V - c) < 0
    N[flip] *= -1
    return V, N, T

def capsule(p0, p1, r0, r1=None, seg=10, rings=3):
    """cápsula cônica (membros, tubos) com tampas hemisféricas."""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    if r1 is None:
        r1 = float(r0)
    ax = p1 - p0
    L = np.linalg.norm(ax) + 1e-9
    ax = ax / L
    tmp = np.array([0.0, 0.0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = np.cross(ax, tmp); e1 /= np.linalg.norm(e1) + 1e-12
    e2 = np.cross(ax, e1)
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    cx, sy_ = np.cos(th), np.sin(th)
    rows = []
    for k in range(rings):                      # tampa inferior (-r0 .. 0)
        phi = -np.pi / 2 + (np.pi / 2) * (k + 1) / rings
        rr = r0 * np.cos(phi); off = r0 * np.sin(phi)
        rows.append(p0 + ax * off
                    + np.outer(cx * rr, e1) + np.outer(sy_ * rr, e2))
    rows.append(p1 + np.outer(cx * r1, e1) + np.outer(sy_ * r1, e2))   # corpo -> topo
    for k in range(rings):                      # tampa superior
        phi = (np.pi / 2) * (k + 1) / rings
        rr = r1 * np.cos(phi); off = r1 * np.sin(phi)
        rows.append(p1 + ax * off
                    + np.outer(cx * rr, e1) + np.outer(sy_ * rr, e2))
    P = np.stack(rows, 0)
    V, N, T = _grid_to_mesh(P, wrap_u=True, wrap_v=False)
    mid = (p0 + p1) / 2
    return V, N, T

def cylinder(r0, r1, h, seg=14, axis='y', center=(0, 0, 0)):
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    rows = []
    for t, r in ((-0.5, r0), (0.5, r1)):
        rows.append(np.stack([np.cos(th) * r, np.full(seg, t * h), np.sin(th) * r], -1))
    P = np.array(rows)
    V, N, T = _grid_to_mesh(P, wrap_u=True, wrap_v=False)
    if axis == 'x':
        V = V[:, [0, 1, 2]]; V = np.stack([V[:, 1], V[:, 2], V[:, 0]], -1)
        N = np.stack([N[:, 1], N[:, 2], N[:, 0]], -1)
    elif axis == 'z':
        V = np.stack([V[:, 1], V[:, 2], V[:, 0]], -1)
        N = np.stack([N[:, 1], N[:, 2], N[:, 0]], -1)
    V = V + np.asarray(center, float)
    return V, N, T

def disc(r, h, seg=18, center=(0, 0, 0), axis='x'):
    """disco fino com duas faces (aro / pastilha de freio)."""
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.stack([np.cos(th) * r, np.sin(th) * r, np.zeros(seg)], -1)
    f = ring.copy(); f[:, 2] = h / 2
    b = ring.copy(); b[:, 2] = -h / 2
    V = np.vstack([f, b, [[0, 0, h / 2]], [[0, 0, -h / 2]]])
    cF, cB = 2 * seg, 2 * seg + 1
    T = []
    for i in range(seg):
        j = (i + 1) % seg
        T.append([i, j, cF])                 # face +z
        T.append([seg + j, seg + i, cB])     # face -z
        T.append([i, seg + i, seg + j])      # borda
        T.append([i, seg + j, j])
    T = np.array(T, np.int32)
    N = np.zeros((len(V), 3))
    N[:seg] = (0, 0, 1); N[seg:2 * seg] = (0, 0, -1)
    N[cF] = (0, 0, 1); N[cB] = (0, 0, -1)
    rim = np.arange(seg)
    nr = np.stack([np.cos(th), np.sin(th), np.zeros(seg)], -1)
    N[rim] = N[rim] * 0.5 + nr * 0.5
    N[seg + rim] = N[seg + rim] * 0.5 + nr * 0.5
    if axis == 'x':
        V = V[:, [2, 1, 0]]; N = N[:, [2, 1, 0]]
    V = V + np.asarray(center, float)
    return V, N, T

def tire(R=0.245, r=0.075, width=1.0, seg_u=26, seg_v=12, grooves=24, groove_depth=0.10):
    """pneu: toro em torno do eixo x, com sulcos transversais (normais reais)."""
    u = np.linspace(0, 2 * np.pi, seg_u, endpoint=False)     # volta da roda
    v = np.linspace(0, 2 * np.pi, seg_v, endpoint=False)     # seção
    U, Vv = np.meshgrid(u, v)
    rr = r * (1.0 - groove_depth * (0.5 + 0.5 * np.cos(grooves * U)) ** 2)
    # achatamento da banda de rodagem
    rr = rr * (1.0 + 0.18 * np.abs(np.cos(Vv)))
    # varredura angular em torno do eixo x (toro com seção modulada)
    ring = R + rr * np.cos(Vv)
    X = rr * np.sin(Vv) * width
    Y = ring * np.cos(U)
    Z = ring * np.sin(U)
    P = np.stack([X, Y, Z], -1)
    V, N, T = _grid_to_mesh(P, wrap_u=True, wrap_v=True)
    flip = np.einsum('ij,ij->i', N, V) < 0
    N[flip] *= -1
    return V, N, T

def lathe(profile, seg=20, close_top=True):
    """revolução de um perfil 2D (r, y) em torno do eixo y."""
    pr = np.asarray(profile, float)
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    rows = []
    for (r, y) in pr:
        rows.append(np.stack([np.cos(th) * r, np.full(seg, y), np.sin(th) * r], -1))
    P = np.array(rows)
    V, N, T = _grid_to_mesh(P, wrap_u=True, wrap_v=False)
    flip = np.einsum('ij,ij->i', N, V) < 0
    N[flip] *= -1
    return V, N, T

def quad_strip(pts_a, pts_b):
    """duas polilinhas -> faixa de quads (usado em guard-rail, sarjeta)."""
    A = np.asarray(pts_a, float); B = np.asarray(pts_b, float)
    P = np.stack([A, B], 0)
    return _grid_to_mesh(P, wrap_u=False, wrap_v=False)

# ---------------------------------------------------------------- composição
class Mesh:
    __slots__ = ("V", "N", "A", "T", "M")
    def __init__(self, V, N, T, mat, ao=None):
        self.V = np.asarray(V, np.float64)
        self.N = np.asarray(N, np.float64)
        T = np.asarray(T, np.int32)
        self.T = T
        self.M = np.full(len(T), int(mat), np.int32)
        self.A = np.ones(len(self.V), np.float64) if ao is None else np.asarray(ao, np.float64)

    def copy(self):
        m = Mesh(self.V.copy(), self.N.copy(), self.T.copy(), 0)
        m.M = self.M.copy(); m.A = self.A.copy()
        return m

def add(mesh, V, N, T, mat, ao=1.0):
    off = len(mesh.V)
    mesh.V = np.vstack([mesh.V, np.asarray(V, float)])
    mesh.N = np.vstack([mesh.N, np.asarray(N, float)])
    mesh.T = np.vstack([mesh.T, np.asarray(T, np.int32) + off]).astype(np.int32)
    mesh.M = np.concatenate([mesh.M, np.full(len(T), int(mat), np.int32)])
    ao_arr = np.full(len(V), float(ao)) if np.isscalar(ao) else np.asarray(ao, float)
    mesh.A = np.concatenate([mesh.A, ao_arr])
    return mesh

def empty():
    return Mesh(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), np.int32), 0, np.zeros(0))

def xform(mesh, R=None, t=None, scale=None):
    V = mesh.V; N = mesh.N
    if scale is not None:
        V = V * np.asarray(scale, float)
        N = N / np.asarray(scale, float)
    if R is not None:
        R = np.asarray(R, float)
        V = V @ R.T; N = N @ R.T
        if np.linalg.det(R) < 0:
            N = -N
    if t is not None:
        V = V + np.asarray(t, float)
    N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)
    m = Mesh(V, N, mesh.T, 0, mesh.A)
    m.M = mesh.M.copy()
    return m

def merge(*meshes):
    out = empty()
    for m in meshes:
        off = len(out.V)
        out.V = np.vstack([out.V, m.V])
        out.N = np.vstack([out.N, m.N])
        out.A = np.concatenate([out.A, m.A])
        out.T = np.vstack([out.T, m.T + off]).astype(np.int32)
        out.M = np.concatenate([out.M, m.M])
    return out

def rotx(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)

def roty(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)

def rotz(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)
