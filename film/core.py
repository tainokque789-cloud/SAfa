"""Núcleo de render 3D em CPU: álgebra linear, câmera, rasterizador numpy.

Tudo é float32 e os laços quentes são vetorizados por triângulo (bounding box).
"""
import numpy as np

# ---------------------------------------------------------------- álgebra linear
def T(x, y, z):
    m = np.eye(4, dtype=np.float64)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def Rx(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def Ry(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def Rz(a):
    c, s = np.cos(a), np.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def Ry3(a):
    return Ry(a)[:3, :3]


def Rx3(a):
    return Rx(a)[:3, :3]


def Rz3(a):
    return Rz(a)[:3, :3]


def basis_from_dir(d, up=(0.0, 1.0, 0.0), roll=0.0):
    """Matriz de rotação cujo +Z aponta para d (usado para ossos 'aim')."""
    d = np.asarray(d, dtype=np.float64)
    n = np.linalg.norm(d)
    if n < 1e-9:
        d = np.array([0.0, 0.0, 1.0])
    else:
        d = d / n
    up = np.asarray(up, dtype=np.float64)
    if abs(np.dot(up, d)) > 0.98:
        up = np.array([0.0, 0.0, 1.0]) if abs(d[1]) > 0.9 else np.array([1.0, 0.0, 0.0])
    x = np.cross(up, d)
    x /= np.linalg.norm(x)
    y = np.cross(d, x)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2] = x, y, d
    if roll:
        m = m @ Rz(roll)
    return m


def look_at(eye, target, up=(0.0, 1.0, 0.0)):
    eye = np.asarray(eye, dtype=np.float64)
    f = np.asarray(target, dtype=np.float64) - eye
    f /= np.linalg.norm(f)
    up = np.asarray(up, dtype=np.float64)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = r, u, f      # +Z na câmera = frente
    m[0, 3], m[1, 3], m[2, 3] = -r @ eye, -u @ eye, -f @ eye
    return m


def xform(m, v):
    """Aplica 4x4 em Nx3 (pontos)."""
    return v @ m[:3, :3].T + m[:3, 3]


def xform_dir(m, v):
    return v @ m[:3, :3].T


def normalize(v, eps=1e-9):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, eps)


# ---------------------------------------------------------------- câmera
class Camera:
    """Câmera perspectiva. Depth = +Z no espaço de câmera."""

    def __init__(self, eye, target, fov_deg=50.0, W=1080, H=1920, roll=0.0, shift=(0.0, 0.0)):
        self.eye = np.asarray(eye, dtype=np.float64)
        self.view = look_at(eye, target)
        if roll:
            self.view = Rz(roll) @ self.view
        self.fov = np.radians(fov_deg)
        self.W, self.H = int(W), int(H)
        self.f = (self.H * 0.5) / np.tan(self.fov * 0.5)
        self.cx = self.W * 0.5 + shift[0]
        self.cy = self.H * 0.5 + shift[1]

    def to_view(self, p):
        return xform(self.view, np.asarray(p, dtype=np.float64).reshape(-1, 3))

    def project(self, p):
        v = self.to_view(p)
        z = np.maximum(v[:, 2], 1e-4)
        sx = self.cx + self.f * v[:, 0] / z
        sy = self.cy - self.f * v[:, 1] / z
        return np.stack([sx, sy, v[:, 2]], axis=1)

    def ray(self, x, y):
        """Direção (mundo) do raio de cada pixel (x,y em float)."""
        vx = (x - self.cx) / self.f
        vy = -(y - self.cy) / self.f
        d = np.stack([vx, vy, np.ones_like(vx)], axis=-1)
        R = self.view[:3, :3]          # linhas = right, up, forward
        return normalize(d @ R)        # -> mundo


# ---------------------------------------------------------------- rasterizador
def raster_gbuf(S, tris, nrm=None, mat=None, W=1080, H=1920, cull=True,
                depth=None, gbuf=None):
    """Rasteriza triângulos em um g-buffer (depth, normal, mat).

    S: (N,3) vértices em espaço de tela (x, y, z=profundidade).
    tris: (M,3) índices.
    nrm: (N,3) normais por vértice (espaço de tela/mundo — passe já convertida).
    Retorna (depth, nx, ny, nz, matid).
    """
    if depth is None:
        depth = np.full((H, W), np.inf, dtype=np.float32)
        gbuf = (np.zeros((H, W, 3), dtype=np.float32),
                np.zeros((H, W), dtype=np.int16))
    NX, MID = gbuf
    sx = S[:, 0].astype(np.float64)
    sy = S[:, 1].astype(np.float64)
    sz = S[:, 2].astype(np.float64)
    if nrm is None:
        nrm = np.zeros_like(S)
    nx_, ny_, nz_ = nrm[:, 0].astype(np.float64), nrm[:, 1].astype(np.float64), nrm[:, 2].astype(np.float64)
    matids = (np.zeros(len(tris), dtype=np.int32) if mat is None else np.asarray(mat, dtype=np.int32))

    order = np.arange(len(tris))
    for i in order:
        a, b, c = tris[i]
        x0, y0, z0 = sx[a], sy[a], sz[a]
        x1, y1, z1 = sx[b], sy[b], sz[b]
        x2, y2, z2 = sx[c], sy[c], sz[c]
        if z0 <= 1e-4 or z1 <= 1e-4 or z2 <= 1e-4:
            continue
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if area <= 1e-9:
            if cull:
                continue
            area = -area
        minx = int(np.floor(min(x0, x1, x2)))
        maxx = int(np.ceil(max(x0, x1, x2)))
        miny = int(np.floor(min(y0, y1, y2)))
        maxy = int(np.ceil(max(y0, y1, y2)))
        if maxx < 0 or minx >= W or maxy < 0 or miny >= H:
            continue
        minx = max(minx, 0); miny = max(miny, 0)
        maxx = min(maxx, W - 1); maxy = min(maxy, H - 1)
        if minx > maxx or miny > maxy:
            continue
        inv = 1.0 / area
        xs = np.arange(minx, maxx + 1, dtype=np.float64) + 0.5
        ys = np.arange(miny, maxy + 1, dtype=np.float64) + 0.5
        px = xs[None, :] - x0
        py = ys[:, None] - y0
        w1 = (px * (y2 - y0) - py * (x2 - x0)) * inv
        w2 = (py * (x1 - x0) - px * (y1 - y0)) * inv
        w0 = 1.0 - w1 - w2
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        # profundidade perspectiva-correta
        iz = w0 / z0 + w1 / z1 + w2 / z2
        z = 1.0 / np.maximum(iz, 1e-9)
        sub = depth[miny:maxy + 1, minx:maxx + 1]
        m &= z < sub
        if not m.any():
            continue
        # interpolação perspectiva-correta: a = (w*x/z) / iz
        def interp(v0, v1, v2):
            return ((w0 / z0)[..., None] * v0 + (w1 / z1)[..., None] * v1 +
                    (w2 / z2)[..., None] * v2) / iz[..., None]
        nn = interp(np.array([nx_[a], ny_[a], nz_[a]]), np.array([nx_[b], ny_[b], nz_[b]]),
                    np.array([nx_[c], ny_[c], nz_[c]]))
        sub[m] = z[m]
        NX[miny:maxy + 1, minx:maxx + 1][m] = nn[m]
        MID[miny:maxy + 1, minx:maxx + 1][m] = matids[i]
    return depth, NX, MID


# ---------------------------------------------------------------- pós-processo
def box_blur(img, r, passes=2):
    """Blur gaussiano aproximado (box triplo) separável, em float32."""
    if r < 1:
        return img
    out = img.astype(np.float32, copy=True)
    for _ in range(passes):
        for axis in (0, 1):
            pad = [(0, 0)] * out.ndim
            pad[axis] = (r + 1, r)
            p = np.pad(out, pad, mode='edge')
            c = np.cumsum(p, axis=axis, dtype=np.float64)
            n = out.shape[axis]
            sl_hi = [slice(None)] * out.ndim
            sl_lo = [slice(None)] * out.ndim
            sl_hi[axis] = slice(2 * r + 1, 2 * r + 1 + n)
            sl_lo[axis] = slice(0, n)
            out = ((c[tuple(sl_hi)] - c[tuple(sl_lo)]) / (2 * r + 1)).astype(np.float32)
    return out


def upscale(img, W, H):
    """Bilinear simples (numpy) de (h,w,c) para (H,W,c)."""
    if img.ndim == 2:
        return upscale(img[..., None], W, H)[..., 0]
    h, w = img.shape[:2]
    if (h, w) == (H, W):
        return img.astype(np.float32)
    xs = (np.arange(W, dtype=np.float32) + 0.5) * (w / W) - 0.5
    ys = (np.arange(H, dtype=np.float32) + 0.5) * (h / H) - 0.5
    x0 = np.clip(np.floor(xs), 0, w - 1).astype(np.int32)
    y0 = np.clip(np.floor(ys), 0, h - 1).astype(np.int32)
    x1 = np.clip(x0 + 1, 0, w - 1)
    y1 = np.clip(y0 + 1, 0, h - 1)
    fx = (xs - x0)[None, :, None]
    fy = (ys - y0)[:, None, None]
    a = img[y0][:, x0]
    b = img[y0][:, x1]
    c = img[y1][:, x0]
    d = img[y1][:, x1]
    top = a + (b - a) * fx
    bot = c + (d - c) * fx
    return top + (bot - top) * fy


def downsample(img, f):
    H, W = img.shape[:2]
    H2, W2 = H // f, W // f
    if img.ndim == 3:
        return img[:H2 * f, :W2 * f].reshape(H2, f, W2, f, -1).mean(axis=(1, 3))
    return img[:H2 * f, :W2 * f].reshape(H2, f, W2, f).mean(axis=(1, 3))
