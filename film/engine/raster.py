"""Rasterizador em NumPy: z-buffer, atributos com correção de perspectiva,
clipping de plano próximo e shadow map ortográfico (modo z-only)."""
import numpy as np

F32 = np.float32
# ATTR  = [pos(0:3) nrm(3:6) alb(6:9) emis(9:12) rough(12) metal(13) mid(14)]
NA = 15


class Mesh:
    __slots__ = ("v", "tri", "nrm", "alb", "rough", "metal", "emis", "mid", "tcull")

    def __init__(self, v, tri, nrm, alb, rough, metal, emis, mid, cull=True):
        self.v = np.ascontiguousarray(v, F32)
        self.tri = np.ascontiguousarray(tri, np.int32)
        self.nrm = np.ascontiguousarray(nrm, F32)
        self.alb = np.ascontiguousarray(alb, F32)
        self.rough = np.asarray(rough, F32).reshape(-1)
        self.metal = np.asarray(metal, F32).reshape(-1)
        self.emis = np.ascontiguousarray(emis, F32)
        self.mid = np.asarray(mid, np.int16).reshape(-1)
        self.tcull = np.full(len(self.tri), bool(cull))


def merge(meshes):
    meshes = [m for m in meshes if m is not None and len(m.tri)]
    if not meshes:
        return None
    off, vs, ns, al, ro, me, em, mi, tr, tc = 0, [], [], [], [], [], [], [], [], []
    for m in meshes:
        vs.append(m.v); ns.append(m.nrm); al.append(m.alb); ro.append(m.rough)
        me.append(m.metal); em.append(m.emis); mi.append(m.mid)
        tr.append(m.tri + off); tc.append(m.tcull)
        off += len(m.v)
    out = Mesh(np.concatenate(vs), np.concatenate(tr), np.concatenate(ns),
               np.concatenate(al), np.concatenate(ro), np.concatenate(me),
               np.concatenate(em), np.concatenate(mi))
    out.tcull = np.concatenate(tc)
    return out


def xform(m, R=None, t=None, s=None):
    v = m.v
    if s is not None:
        v = v * np.asarray(s, F32)
    if R is not None:
        R = np.asarray(R, F32)
        v = v @ R.T
        nrm = m.nrm @ R.T
    else:
        nrm = m.nrm
    if t is not None:
        v = v + np.asarray(t, F32)
    out = Mesh(v, m.tri, nrm, m.alb, m.rough, m.metal, m.emis, m.mid)
    out.tcull = m.tcull
    return out


def _clip_near(pc3, at3, near):
    """Devolve lista de (pc(3,3), attr(3,NA)) já recortados no plano z <= -near."""
    d = -pc3[:, 2] - near
    pos = d >= 0.0
    if pos.all():
        return [(pc3, at3)]
    if not pos.any():
        return []
    pp, pa = [], []
    for i in range(3):
        j = (i + 1) % 3
        if pos[i]:
            pp.append(pc3[i]); pa.append(at3[i])
        if pos[i] != pos[j]:
            t = d[i] / (d[i] - d[j])
            pp.append(pc3[i] + (pc3[j] - pc3[i]) * t)
            pa.append(at3[i] + (at3[j] - at3[i]) * t)
    if len(pp) < 3:
        return []
    out = []
    for k in range(1, len(pp) - 1):
        out.append((np.stack([pp[0], pp[k], pp[k + 1]]),
                    np.stack([pa[0], pa[k], pa[k + 1]])))
    return out


def rasterize(meshes, cam, W, H, full=True):
    vs, ns, al, ro, me, em, mi, tr, tc = [], [], [], [], [], [], [], [], []
    off = 0
    for m in meshes:
        if m is None or len(m.tri) == 0:
            continue
        vs.append(m.v); ns.append(m.nrm); al.append(m.alb); ro.append(m.rough)
        me.append(m.metal); em.append(m.emis); mi.append(m.mid)
        tr.append(m.tri + off); tc.append(m.tcull)
        off += len(m.v)
    if not vs:
        return None
    V = np.concatenate(vs); N = np.concatenate(ns); A = np.concatenate(al)
    R = np.concatenate(ro); M = np.concatenate(me); E = np.concatenate(em)
    I = np.concatenate(mi).astype(F32); T = np.concatenate(tr); TC = np.concatenate(tc)

    AT = np.empty((len(V), NA), F32)
    AT[:, 0:3] = V; AT[:, 3:6] = N; AT[:, 6:9] = A
    AT[:, 9:12] = E; AT[:, 12] = R; AT[:, 13] = M; AT[:, 14] = I

    p0, p1, p2 = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    # orientação pelo vetor de normais (não pelo enrolamento: os construtores
    # corrigem as normais para fora sem reordenar os triângulos)
    g = (N[T[:, 0]] + N[T[:, 1]] + N[T[:, 2]])
    cen = (p0 + p1 + p2) * (1.0 / 3.0)
    facing = np.einsum("ij,ij->i", g, cam.eye - cen)
    keep = (~TC) | (facing > 0)
    T = T[keep]
    if len(T) == 0:
        return None

    pc = cam.to_cam(V)
    near = cam.near
    zneg = pc[:, 2]
    allin = zneg <= -near

    zbuf = np.zeros((H, W), F32)
    if full:
        pos_b = np.zeros((H, W, 3), F32); nrm_b = np.zeros((H, W, 3), F32)
        alb_b = np.zeros((H, W, 3), F32); emis_b = np.zeros((H, W, 3), F32)
        rough_b = np.full((H, W), 0.6, F32); metal_b = np.zeros((H, W), F32)
        mid_b = np.zeros((H, W), np.int16)
    X = np.arange(W, dtype=F32) + 0.5
    Y = np.arange(H, dtype=F32) + 0.5
    two = AT  # alias

    def project3(pc3):
        z = -pc3[:, 2]
        inv = 1.0 / np.maximum(z, 1e-5)
        if cam.ortho is not None:
            hw, hh = cam.ortho
            sx = W * 0.5 + pc3[:, 0] * (W * 0.5 / hw)
            sy = H * 0.5 - pc3[:, 1] * (H * 0.5 / hh)
        else:
            sx = W * 0.5 + cam.fpx * pc3[:, 0] * inv
            sy = H * 0.5 - cam.fpx * pc3[:, 1] * inv
        return sx, sy, inv

    def draw(pc3, at3):
        sx, sy, inv = project3(pc3)
        x0, y0 = sx[0], sy[0]; x1, y1 = sx[1], sy[1]; x2, y2 = sx[2], sy[2]
        minx = int(max(0, np.floor(min(x0, x1, x2))))
        maxx = int(min(W - 1, np.ceil(max(x0, x1, x2))))
        miny = int(max(0, np.floor(min(y0, y1, y2))))
        maxy = int(min(H - 1, np.ceil(max(y0, y1, y2))))
        if minx > maxx or miny > maxy:
            return
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-10:
            return
        xs = X[minx:maxx + 1][None, :]
        ys = Y[miny:maxy + 1][:, None]
        w0 = (x1 - xs) * (y2 - ys) - (x2 - xs) * (y1 - ys)
        w1 = (x2 - xs) * (y0 - ys) - (x0 - xs) * (y2 - ys)
        w2 = (x0 - xs) * (y1 - ys) - (x1 - xs) * (y0 - ys)
        s = 1.0 if area > 0 else -1.0
        inside = (w0 * s >= 0) & (w1 * s >= 0) & (w2 * s >= 0)
        if not inside.any():
            return
        inv0, inv1, inv2 = inv[0], inv[1], inv[2]
        zi = (w0 * inv0 + w1 * inv1 + w2 * inv2) / area
        sub = zbuf[miny:maxy + 1, minx:maxx + 1]
        win = inside & (zi > sub)
        if not win.any():
            return
        p0w = w0 * inv0; p1w = w1 * inv1; p2w = w2 * inv2
        sw = p0w + p1w + p2w
        sw = np.where(np.abs(sw) < 1e-14, 1e-14, sw)
        p0w = p0w / sw; p1w = p1w / sw; p2w = p2w / sw
        sub[win] = zi[win]
        if not full:
            return
        jj, ii = np.nonzero(win)
        yy = jj + miny; xx = ii + minx
        ww = np.stack([p0w[win], p1w[win], p2w[win]], axis=1)  # (K,3)
        val = ww @ at3  # (K,NA)
        pos_b[yy, xx] = val[:, 0:3]
        nrm_b[yy, xx] = val[:, 3:6]
        alb_b[yy, xx] = val[:, 6:9]
        emis_b[yy, xx] = val[:, 9:12]
        rough_b[yy, xx] = val[:, 12]
        metal_b[yy, xx] = val[:, 13]
        mid_b[yy, xx] = val[:, 14].astype(np.int16)

    for t in T:
        i0, i1, i2 = int(t[0]), int(t[1]), int(t[2])
        if allin[i0] and allin[i1] and allin[i2]:
            draw(pc[np.array([i0, i1, i2])], two[np.array([i0, i1, i2])])
        elif not (allin[i0] or allin[i1] or allin[i2]):
            continue
        else:
            ids = np.array([i0, i1, i2])
            for pc3, at3 in _clip_near(pc[ids], two[ids], near):
                draw(pc3, at3)

    if not full:
        return {"zbuf": zbuf}
    return {"zbuf": zbuf, "pos": pos_b, "nrm": nrm_b, "alb": alb_b,
            "emis": emis_b, "rough": rough_b, "metal": metal_b, "mid": mid_b}
