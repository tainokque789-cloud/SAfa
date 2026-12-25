"""Scene: floating-island diorama + robot character 'NIPO'.

Everything animated is a pure function of t (seconds). No clocks, no delta.
World is Y-up; ground top surface of the main island is y=0.
"""
import numpy as np
import geometry as G
import renderer as R
from constants import BPM, PALETTE

rng = np.random.default_rng(20261225)


# ---------------------------------------------------------------- easings --
def clamp01(x):
    return min(1.0, max(0.0, x))


def smootherstep(x):
    x = clamp01(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def ease_in_out_cubic(x):
    x = clamp01(x)
    return 4 * x ** 3 if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2


def ease_out_cubic(x):
    return 1 - (1 - clamp01(x)) ** 3


def ease_in_quad(x):
    x = clamp01(x)
    return x * x


def ease_out_back(x, s=1.70158):
    x = clamp01(x)
    return 1 + (s + 1) * ((x - 1) ** 3) + s * ((x - 1) ** 2)


EASES = {'io': ease_in_out_cubic, 'out': ease_out_cubic, 'in': ease_in_quad,
         'back': ease_out_back, 'lin': lambda x: clamp01(x), 'smooth': smootherstep}


def env(t, t0, t1, fade=0.3):
    """Smooth plateau envelope: 0 before t0, 1 during [t0+fade, t1-fade], 0 after t1."""
    a = smootherstep((t - t0) / fade) if fade > 0 else (1.0 if t >= t0 else 0.0)
    b = 1 - smootherstep((t - (t1 - fade)) / fade) if fade > 0 else (1.0 if t <= t1 else 0.0)
    return clamp01(a * b) if t1 - t0 > 2 * fade else clamp01(min(a, b))


def track(t, keys, ease_default='io'):
    """keys: [(t, value, arc_or_None, easeName_or_None)] scalar or vec3 values."""
    if t <= keys[0][0]:
        return np.array(keys[0][1], float)
    if t >= keys[-1][0]:
        return np.array(keys[-1][1], float)
    for i in range(len(keys) - 1):
        t0, v0, arc0, e0 = keys[i]
        t1, v1, arc1, e1 = keys[i + 1]
        if t0 <= t < t1:
            u = (t - t0) / max(t1 - t0, 1e-9)
            e = EASES[e0 or ease_default](u)
            v = np.array(v0, float) * (1 - e) + np.array(v1, float) * e
            if arc0:
                v = v.copy()
                v[1] += arc0 * np.sin(np.pi * clamp01(u))
            return v
    return np.array(keys[-1][1], float)


# ---------------------------------------------------------------- textures --
def _periodic_sample(grid, u, v):
    """Bilinear sample of (n,n) random grid with wraparound. u,v arrays in 0..1 (tile units)."""
    n = grid.shape[0]
    x = u * n - 0.5
    y = v * n - 0.5
    x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64)
    fx = x - x0; fy = y - y0
    x0w = x0 % n; x1w = (x0 + 1) % n; y0w = y0 % n; y1w = (y0 + 1) % n
    return (grid[y0w, x0w] * (1 - fx) * (1 - fy) + grid[y0w, x1w] * fx * (1 - fy)
            + grid[y1w, x0w] * (1 - fx) * fy + grid[y1w, x1w] * fx * fy)


def value_noise(size, octaves=5, base=4, seed=1):
    """Tileable fBm in 0..1."""
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
    u = xx / size; v = yy / size
    out = np.zeros((size, size))
    amp, tot, n = 1.0, 0.0, base
    for _ in range(octaves):
        grid = r.random((n, n))
        out += amp * _periodic_sample(grid, u * n / n * (u * 0 + 1) * 0 + u, v) if False else \
            amp * _periodic_sample(grid, u, v) if n == base else amp * _periodic_sample(grid, u, v)
        # NOTE: periodic_sample maps u in tiles: scale by using u*n via second call trick
        tot += amp
        amp *= 0.55
        n *= 2
    # redo properly with tile scaling
    out = np.zeros((size, size)); amp = 1.0; tot = 0.0; n = base
    r = np.random.default_rng(seed)
    for _ in range(octaves):
        grid = r.random((n, n))
        uu = (xx / size * n) / n  # = u, but sampling grid with tile=1 octave needs u*n
        out += amp * _periodic_sample(grid, u * n / n, v * n / n) if False else amp * _sample_tiled(grid, u, v, n)
        tot += amp; amp *= 0.55; n *= 2
    return out / tot


def _sample_tiled(grid, u, v, n):
    """Sample n×n grid at u,v∈[0,1] treating grid as one tile (bilinear, wrap)."""
    gs = grid.shape[0]
    x = u * gs - 0.5; y = v * gs - 0.5
    x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64)
    fx = x - x0; fy = y - y0
    x0w = x0 % gs; x1w = (x0 + 1) % gs; y0w = y0 % gs; y1w = (y0 + 1) % gs
    return (grid[y0w, x0w] * (1 - fx) * (1 - fy) + grid[y0w, x1w] * fx * (1 - fy)
            + grid[y1w, x0w] * (1 - fx) * fy + grid[y1w, x1w] * fx * fy)


def noise2(x, z, seed=0, freq=1.0):
    """Analytic smooth-ish bump for disc displacement (few harmonics)."""
    return (0.5 * np.sin(x * freq * 1.7 + seed) * np.cos(z * freq * 1.3 + seed * 2.1)
            + 0.3 * np.sin(x * freq * 3.1 + z * freq * 2.2 + seed * 0.7))


def height_to_normal(h, strength=2.0):
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    n = np.stack([-gx, -gy, np.ones_like(h)], axis=-1)
    n /= (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12)
    return n * 0.5 + 0.5


def srgb(arr01):
    return R.Texture(R.srgb_to_linear(np.clip(arr01, 0, 1) * 255))


def make_ground_textures(size=512):
    h = value_noise(size, 5, 4, seed=11)
    h2 = value_noise(size, 4, 8, seed=23)
    deep = np.array([42, 104, 50]) / 255
    light = np.array([112, 202, 82]) / 255
    dirt = np.array([143, 108, 72]) / 255
    img = deep[None, None, :] * (1 - h[..., None]) + light[None, None, :] * h[..., None]
    img += (h2[..., None] - 0.5) * 0.10
    dirt_mask = np.clip((h2 - 0.66) * 6, 0, 1)[..., None]
    img = img * (1 - dirt_mask * 0.7) + dirt[None, None, :] * dirt_mask * 0.7
    speck = value_noise(size, 3, 32, seed=7)
    img += np.clip((speck - 0.72) * 3, 0, 1)[..., None] * 0.25
    # tiny flowers
    r = np.random.default_rng(5)
    cols = [(255, 110, 180), (255, 220, 90), (255, 255, 255), (170, 120, 255)]
    for _ in range(260):
        y, x = r.integers(0, size, 2)
        c = np.array(cols[r.integers(0, 4)]) / 255
        img[y, x] = c
        if x + 1 < size:
            img[y, x + 1] = c * 0.9
    rough = 0.72 + 0.28 * value_noise(size, 4, 4, seed=31)
    rough_tex = R.Texture(np.stack([rough] * 3, -1).astype(np.float32))
    norm = height_to_normal(value_noise(size, 5, 6, seed=41), 2.2)
    return srgb(img), rough_tex, R.Texture(norm.astype(np.float32))


def make_rock_texture(size=256):
    h = value_noise(size, 5, 4, seed=53)
    bands = 0.5 + 0.5 * np.sin(np.linspace(0, 26, size)[:, None] + h * 4)
    base = np.array([128, 104, 92]) / 255
    dark = np.array([88, 70, 76]) / 255
    img = base[None, None, :] * (0.75 + 0.4 * h[..., None]) * (0.9 + 0.18 * bands[..., None])
    img = img * (1 - 0.25 * (1 - h[..., None])) + dark[None, None, :] * 0.25 * (1 - h[..., None])
    rough = 0.8 + 0.2 * value_noise(size, 3, 4, seed=59)
    return srgb(img), R.Texture(np.stack([rough] * 3, -1).astype(np.float32)), \
        R.Texture(height_to_normal(value_noise(size, 5, 6, seed=67), 2.6).astype(np.float32))


def make_wood_texture(size=256):
    h = value_noise(size, 4, 4, seed=71)
    yy, xx = np.mgrid[0:size, 0:size]
    grain = 0.5 + 0.5 * np.sin(xx / size * 40 + h * 9)
    base = np.array([150, 102, 58]) / 255
    dark = np.array([104, 66, 34]) / 255
    img = base[None, None, :] * (0.82 + 0.3 * h[..., None]) * (0.88 + 0.2 * grain[..., None])
    img = img * 0.85 + dark[None, None, :] * 0.15
    return srgb(img)


def make_cloud_texture(w=256, h=128, seed=3):
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    u, v = xx / w, yy / h
    alpha = np.zeros((h, w))
    for _ in range(26):
        cx, cy = r.uniform(0.15, 0.85), r.uniform(0.35, 0.68)
        sx, sy = r.uniform(0.10, 0.26), r.uniform(0.10, 0.20)
        d = ((u - cx) / sx) ** 2 + ((v - cy) / sy) ** 2
        alpha += np.exp(-d * 2.2)
    alpha = np.clip(1 - np.exp(-np.maximum(alpha - 0.22, 0) * 2.1), 0, 1)
    img = np.ones((h, w, 4), np.float32)
    img[..., 3] = alpha
    return R.Texture(img)


def make_glow_texture(size=64):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
    d = np.sqrt(((xx / size - .5) * 2) ** 2 + ((yy / size - .5) * 2) ** 2)
    a = np.clip(1 - d, 0, 1) ** 2.2
    img = np.ones((size, size, 4), np.float32)
    img[..., 3] = a
    return R.Texture(img)


def make_waterfall_texture(w=128, h=256, seed=9):
    r = np.random.default_rng(seed)
    # column streaks: 1D noise across x, stretched vertically
    col_noise = value_noise(w, 2, 24, seed + 1)[0, :]                       # (w,)
    yy = np.linspace(0, 1, h)[:, None]
    slow = _sample_tiled(r.random((6, 6)), np.tile(np.linspace(0, 1, w)[None, :], (h, 1)),
                         np.tile(np.linspace(0, 0.25, h)[:, None], (1, w)), 6)
    a = np.clip(col_noise[None, :] * 0.6 + slow * 0.5, 0, 1)
    a = a * (0.62 + 0.38 * np.sin(yy * 40 + col_noise[None, :] * 18))
    side_fade = np.clip(1 - np.abs(np.linspace(-1, 1, w)) ** 3, 0, 1)[None, :]
    bottom_fade = np.clip((1 - (yy - 0.55) / 0.45), 0, 1)
    alpha = np.clip(a, 0, 1) * side_fade * bottom_fade
    img = np.ones((h, w, 4), np.float32)
    img[..., :3] = np.array([0.75, 0.92, 1.0], np.float32)
    img[..., 3] = np.clip(alpha * 2.2, 0, 1)
    return R.Texture(img)


def make_swirl_texture(size=256):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
    u = xx / size - .5; v = yy / size - .5
    rad = np.sqrt(u * u + v * v) * 2
    ang = np.arctan2(v, u)
    swirl = 0.5 + 0.5 * np.sin(ang * 3 + rad * 9)
    core = np.clip(1 - rad, 0, 1)
    a = np.clip(core ** 0.7 * (0.30 + 0.70 * swirl), 0, 1)
    deep = np.array([0.10, 0.38, 0.75], np.float32)
    bright = np.array([0.62, 0.95, 1.0], np.float32)
    img = np.ones((size, size, 4), np.float32)
    img[..., :3] = deep[None, None, :] * (1 - swirl[..., None]) + bright[None, None, :] * swirl[..., None]
    img[..., 3] = a
    return R.Texture(img)


# ---------------------------------------------------------------- materials --
def build_materials():
    g_map, g_rough, g_norm = make_ground_textures()
    r_map, r_rough, r_norm = make_rock_texture()
    wood = make_wood_texture()
    cloud = make_cloud_texture()
    glow = make_glow_texture()
    fall = make_waterfall_texture()
    swirl = make_swirl_texture()
    M = {}
    M['grass'] = R.Material(color=(255, 255, 255), map=g_map, roughness_map=g_rough,
                            normal_map=g_norm, roughness=1.0, uv_scale=(3, 3))
    M['grass'].normal_strength = 1.1
    M['rock'] = R.Material(color=(255, 255, 255), map=r_map, roughness_map=r_rough,
                           normal_map=r_norm, roughness=1.0, uv_scale=(2, 2))
    M['rock'].normal_strength = 1.0
    M['wood'] = R.Material(color=(255, 255, 255), map=wood, roughness=0.82, uv_scale=(2, 2))
    M['trunk'] = R.Material(color=PALETTE['trunk'], roughness=0.9)
    M['leaf'] = R.Material(color=PALETTE['leaf'], roughness=0.9, flat=True)
    M['leaf_dark'] = R.Material(color=PALETTE['leaf_dark'], roughness=0.9, flat=True)
    M['leaf_light'] = R.Material(color=(140, 220, 110), roughness=0.9, flat=True)
    M['stone'] = R.Material(color=(150, 140, 150), roughness=0.95, flat=True)
    M['mountain'] = R.Material(color=(122, 106, 168), roughness=1.0, flat=True)
    M['mountain2'] = R.Material(color=(146, 120, 180), roughness=1.0, flat=True)
    M['cloud_sea'] = R.Material(color=(250, 205, 170), roughness=1.0)
    M['crystal_cyan'] = R.Material(color=(40, 140, 180), emissive=PALETTE['crystal_cyan'],
                                  emissive_intensity=0.85, roughness=0.22, metalness=0.1, flat=True)
    M['crystal_mag'] = R.Material(color=(180, 60, 160), emissive=PALETTE['crystal_magenta'],
                                 emissive_intensity=0.8, roughness=0.22, metalness=0.1, flat=True)
    M['crystal_hero'] = M['crystal_cyan'].clone()
    M['portal_stone'] = R.Material(color=PALETTE['stone'] if 'stone' in PALETTE else (150, 140, 150),
                                   emissive=(60, 40, 90), emissive_intensity=0.25,
                                   roughness=0.6, metalness=0.3, flat=True)
    M['portal_inner'] = R.Material(color=(190, 235, 255), map=swirl, alpha_map=swirl, alpha=0.8,
                                   emissive=(70, 190, 255), emissive_intensity=0.85, emissive_map=swirl,
                                   transparent=True, additive=False, double_sided=True, roughness=1)
    M['waterfall'] = R.Material(color=(190, 232, 255), map=fall, alpha_map=fall, alpha=0.85,
                                transparent=True, double_sided=True, roughness=0.35, uv_scale=(1, 1))
    M['cloud'] = R.Material(color=(255, 240, 225), map=cloud, alpha_map=cloud, alpha=0.68,
                            transparent=True, roughness=1, wrap=1.0)
    M['glow'] = R.Material(color=(255, 220, 150), map=glow, alpha_map=glow, alpha=0.6,
                           emissive=(255, 200, 120), emissive_intensity=1.2,
                           transparent=True, additive=True, double_sided=True, roughness=1)
    M['glow_cyan'] = M['glow'].clone(color=(120, 230, 255), emissive=(80, 210, 255))
    M['firefly'] = R.Material(color=(255, 225, 150), map=glow, alpha_map=glow, alpha=0.85,
                              emissive=(255, 210, 110), emissive_intensity=2.4,
                              transparent=True, additive=True, double_sided=True, roughness=1)
    # character
    M['teal'] = R.Material(color=PALETTE['robot_teal'], roughness=0.42, metalness=0.35)
    M['teal_dark'] = R.Material(color=PALETTE['robot_dark'], roughness=0.45, metalness=0.5)
    M['cream'] = R.Material(color=PALETTE['cream'], roughness=0.5, metalness=0.05)
    M['visor'] = R.Material(color=PALETTE['visor'], roughness=0.38, metalness=0.12)
    M['eye'] = R.Material(color=(30, 60, 70), emissive=PALETTE['eye_glow'], emissive_intensity=2.6, roughness=0.3)
    M['cheek'] = R.Material(color=PALETTE['cheek'], emissive=(255, 120, 130), emissive_intensity=0.35, roughness=0.7)
    M['orange'] = R.Material(color=PALETTE['orange'], roughness=0.65, metalness=0.05)
    M['gold'] = R.Material(color=PALETTE['gold'], emissive=PALETTE['gold'], emissive_intensity=1.1,
                           roughness=0.3, metalness=0.7)
    M['core'] = R.Material(color=(60, 90, 100), emissive=PALETTE['eye_glow'], emissive_intensity=1.8, roughness=0.3)
    M['white_hi'] = R.Material(color=(255, 255, 255), emissive=(255, 255, 255), emissive_intensity=1.4, roughness=0.4)
    return M


# ------------------------------------------------------------ geom helpers --
def shifted(geom, off):
    v, n, u, t = geom
    return (v + np.array(off, np.float32), n, u, t)


def scaled(geom, s):
    v, n, u, t = geom
    return (v * np.array(s, np.float32), n, u, t)


def placed(geom, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return G.transform(geom, R.compose(pos, rot, scale))


def mesh(geom, mat, cast=True):
    m = R.Mesh(geom, mat)
    m.cast_shadow = cast
    return m


def island_geoms(radius, depth=3.8, seed=0, top_y=0.0):
    """Returns (top_geom, side_geom). Top has gentle bumps away from center."""
    def bumps(x, z):
        d = np.sqrt(x * x + z * z)
        m = np.clip((d - radius * 0.38) / (radius * 0.3), 0, 1)
        return top_y + (0.05 * noise2(x, z, seed, 1.4) + 0.03 * noise2(x, z, seed + 3, 3.0)) * m
    top = G.disc(radius, seg=28, rings=5, y_bumps=bumps)
    # side rings
    r = np.random.default_rng(seed + 100)
    ring_frac = [1.0, 0.94, 0.82, 0.66, 0.48, 0.30, 0.15]
    seg = 28
    verts, uvs = [], []
    for ri, fr in enumerate(ring_frac):
        y = top_y - depth * (ri / (len(ring_frac) - 1)) ** 1.35
        for i in range(seg):
            a = i / seg * 2 * np.pi
            jr = 1 + r.uniform(-0.05, 0.05) * (1 - fr * 0.4)
            x, z = radius * fr * jr * np.cos(a), radius * fr * jr * np.sin(a)
            yy = y + (float(bumps(x, z)) - top_y if ri == 0 else r.uniform(-0.06, 0.06))
            verts.append((x, yy, z))
            uvs.append((i / seg * 3, ri / (len(ring_frac) - 1)))
    verts.append((0, top_y - depth * 1.12, 0))
    uvs.append((0.5, 1.0))
    verts = np.array(verts, np.float32)
    tris = []
    nr = len(ring_frac)
    for ri in range(nr - 1):
        for i in range(seg):
            j = (i + 1) % seg
            a0 = ri * seg + i; b0 = a0 + seg
            tris.append((a0, ri * seg + j, b0))
            tris.append((b0, ri * seg + j, (ri + 1) * seg + j))
    apex = len(verts) - 1
    last = (nr - 1) * seg
    for i in range(seg):
        j = (i + 1) % seg
        tris.append((last + i, last + j, apex))
    dummy_n = np.zeros_like(verts)
    side = G.flat_shade(verts, dummy_n, np.array(uvs, np.float32), np.array(tris, np.int32))
    return top, side


def tree_geoms(r, scale=1.0, leaf_mats=None):
    """Returns dict mat->geom list merged already transformed (local, base y=0)."""
    out = []
    trunk = placed(G.cylinder(0.12, 0.20, 1.15, 9), (0, 0.57, 0), (0.06, 0, 0.04))
    out.append((trunk, 'trunk'))
    blobs = [((0, 1.38, 0), 0.60), ((-0.40, 1.08, 0.12), 0.42), ((0.38, 1.14, -0.1), 0.45),
             ((0.05, 1.0, 0.34), 0.35)]
    for k, (p, rad) in enumerate(blobs):
        g = G.flat_shade(*G.sphere(rad, 12, 9))
        g = scaled(g, (1.08, 0.88, 1.0))
        g = placed(g, p, (k * 0.7, k * 1.3, k * 0.4))
        out.append((g, leaf_mats[k % 3] if leaf_mats else 'leaf'))
    merged = {}
    for g, mk in out:
        merged.setdefault(mk, []).append(g)
    return {mk: placed(G.merge(gs), (0, 0, 0), (0, 0, 0), (scale, scale, scale)) for mk, gs in merged.items()}


def crystal_cluster_geoms(r, seed=0, big=None):
    rr = np.random.default_rng(seed)
    parts_c, parts_m = [], []
    specs = [(0, 0, 0, 1.0, 0.0), (0.3, 0, 0.12, 0.62, 0.3), (-0.26, 0, 0.16, 0.5, -0.35),
             (0.12, 0, -0.24, 0.44, 0.15), (-0.16, 0, -0.1, 0.3, -0.2)]
    for i, (x, y, z, s, tilt) in enumerate(specs):
        h = (big or 1.5) * s
        g = G.crystal(h, 0.16 * s + 0.05)
        g = placed(g, (x, h * 0.28, z), (tilt * 0.6, i * 1.1, tilt))
        (parts_c if i % 2 == 0 else parts_m).append(g)
    return parts_c, parts_m


# ------------------------------------------------------------------- nodes --
class Node:
    def __init__(self, mesh_obj=None, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
        self.mesh = mesh_obj
        self.pos = list(pos); self.rot = list(rot); self.scale = list(scale)
        self.children = []

    def add(self, child):
        self.children.append(child)
        return child

    def evaluate(self, parent_mat, out):
        m = parent_mat @ R.compose(self.pos, self.rot, self.scale)
        if self.mesh is not None:
            out.append((self.mesh, m))
        for c in self.children:
            c.evaluate(m, out)


def build_character(M):
    """Returns dict of nodes for posing. Char faces +Z, feet at y=0 of root."""
    N = {}
    root = Node()
    body = root.add(Node(pos=(0, 0.52, 0)))     # hips pivot; squash applied here
    N['root'] = root; N['body'] = body

    torso_g = scaled(G.sphere(0.5, 20, 14), (0.72, 0.86, 0.62))
    torso_g = shifted(torso_g, (0, 0.34, 0))
    body.add(Node(mesh(torso_g, M['teal']), scale=(1, 1, 1)))
    belly_g = shifted(scaled(G.sphere(0.5, 16, 12), (0.40, 0.48, 0.20)), (0, 0.20, 0.20))
    body.add(Node(mesh(belly_g, M['cream'])))
    # chest core
    core_g = placed(G.cylinder(0.085, 0.085, 0.05, 16), (0, 0.52, 0.34), (np.pi / 2, 0, 0))
    body.add(Node(mesh(core_g, M['core'])))
    # backpack
    pack_g = shifted(G.box(0.46, 0.54, 0.22), (0, 0.36, -0.36))
    body.add(Node(mesh(pack_g, M['teal_dark'])))
    flap_g = shifted(G.box(0.48, 0.16, 0.24), (0, 0.58, -0.36))
    body.add(Node(mesh(flap_g, M['orange'])))
    roll_g = placed(G.cylinder(0.09, 0.09, 0.5, 12), (0, 0.70, -0.36), (0, 0, np.pi / 2))
    body.add(Node(mesh(roll_g, M['cream'])))

    # scarf ring + tail chain
    ring_g = placed(G.torus(0.27, 0.085, 20, 10), (0, 0.72, 0.02), (np.pi / 2, 0, 0))
    body.add(Node(mesh(ring_g, M['orange'])))
    scarf_segs = []
    parent = body.add(Node(pos=(0, 0.68, -0.30)))
    for i in range(5):
        seg_g = shifted(G.box(0.20 - i * 0.012, 0.045, 0.24), (0, -0.01, -0.13))
        seg = parent.add(Node(mesh(seg_g, M['orange'])))
        scarf_segs.append(seg)
        parent = seg.add(Node(pos=(0, -0.015, -0.24)))
    N['scarf'] = scarf_segs
    N['scarf_root'] = scarf_segs[0].parent if hasattr(scarf_segs[0], 'parent') else None

    def make_arm(side):  # side +1 = +X (screen right when facing camera), -1 = -X
        sh = body.add(Node(pos=(side * 0.40, 0.60, 0)))
        up_g = shifted(G.cylinder(0.085, 0.095, 0.34, 12), (0, -0.17, 0))
        sh.add(Node(mesh(up_g, M['teal'])))
        sh.add(Node(mesh(shifted(G.sphere(0.115, 14, 10), (0, 0, 0)), M['teal_dark'])))
        el = sh.add(Node(pos=(0, -0.34, 0)))
        fo_g = shifted(G.cylinder(0.07, 0.08, 0.30, 12), (0, -0.15, 0))
        el.add(Node(mesh(fo_g, M['teal'])))
        hand_g = shifted(G.sphere(0.115, 14, 10), (0, -0.36, 0))
        el.add(Node(mesh(hand_g, M['cream'])))
        return sh, el

    N['shR'], N['elR'] = make_arm(+1)
    N['shL'], N['elL'] = make_arm(-1)

    def make_leg(side):
        hip = body.add(Node(pos=(side * 0.19, -0.02, 0)))
        th_g = shifted(G.cylinder(0.095, 0.105, 0.26, 12), (0, -0.13, 0))
        hip.add(Node(mesh(th_g, M['teal_dark'])))
        knee = hip.add(Node(pos=(0, -0.26, 0)))
        sh_g = shifted(G.cylinder(0.075, 0.085, 0.24, 12), (0, -0.12, 0))
        knee.add(Node(mesh(sh_g, M['teal_dark'])))
        foot = knee.add(Node(pos=(0, -0.24, 0)))
        bt_g = shifted(G.box(0.17, 0.11, 0.32), (0, -0.045, 0.06))
        foot.add(Node(mesh(bt_g, M['orange'])))
        return hip, knee

    N['hipR'], N['kneeR'] = make_leg(+1)
    N['hipL'], N['kneeL'] = make_leg(-1)

    # head
    neck = body.add(Node(pos=(0, 0.78, 0)))
    head = neck.add(Node(pos=(0, 0.10, 0)))
    N['head'] = head
    N['neck'] = neck
    head_g = shifted(G.sphere(0.34, 22, 16), (0, 0.28, 0))
    head.add(Node(mesh(head_g, M['cream'])))
    visor_g = shifted(scaled(G.sphere(0.30, 20, 14), (1.05, 0.85, 0.75)), (0, 0.26, 0.16))
    head.add(Node(mesh(visor_g, M['visor'])))
    eyes = []
    for sgn in (+1, -1):
        eye_g = shifted(scaled(G.sphere(0.058, 12, 10), (1.0, 1.35, 0.45)), (sgn * 0.115, 0.28, 0.355))
        en = head.add(Node(mesh(eye_g, M['eye'])))
        eyes.append(en)
        hi_g = shifted(G.sphere(0.020, 8, 6), (sgn * 0.115 + 0.02, 0.325, 0.385))
        head.add(Node(mesh(hi_g, M['white_hi'])))
        cheek_g = shifted(scaled(G.sphere(0.05, 10, 8), (1.2, 0.7, 0.35)), (sgn * 0.21, 0.175, 0.315))
        head.add(Node(mesh(cheek_g, M['cheek'])))
        ear_g = placed(G.cylinder(0.085, 0.085, 0.07, 14), (sgn * 0.34, 0.30, 0), (0, 0, np.pi / 2))
        head.add(Node(mesh(ear_g, M['teal'])))
    N['eyes'] = eyes
    mouth_g = placed(G.torus(0.055, 0.016, 12, 6, arc=np.pi * 0.85), (0, 0.205, 0.372), (0, 0, np.pi * 1.08))
    head.add(Node(mesh(mouth_g, M['eye'])))
    # antenna (own node for spring lag)
    ant = head.add(Node(pos=(0.05, 0.58, -0.02)))
    stem_g = shifted(G.cylinder(0.022, 0.028, 0.30, 8), (0, 0.15, 0))
    ant.add(Node(mesh(stem_g, M['teal_dark'])))
    ball_g = shifted(G.sphere(0.085, 14, 10), (0, 0.34, 0))
    ant.add(Node(mesh(ball_g, M['gold'])))
    N['antenna'] = ant
    N['all'] = root
    return N


# ------------------------------------------------------------- animation ----
def beat_phase(t):
    return 2 * np.pi * (t * BPM / 60.0)  # one full cycle per beat? beat=quarter; use per-beat


ROOT_KEYS = [
    # (t, pos, arc_to_next, ease_to_next)
    (0.00, (-2.70, 2.45, 1.35), -0.15, 'in'),
    (0.55, (-0.85, 0.00, 0.45), 0.0, 'lin'),
    (1.05, (-0.85, 0.00, 0.45), 0.55, 'out'),
    (1.50, (-0.10, 0.00, 0.15), 0.0, 'io'),
    (6.20, (0.15, 0.00, 0.00), 0.16, 'io'),
    (6.65, (0.70, 0.00, 0.28), 0.0, 'io'),
    (9.00, (0.70, 0.00, 0.28), 0.22, 'io'),
    (9.45, (0.45, 0.00, 0.10), 1.25, 'io'),
    (10.35, (-2.45, 0.55, 0.95), 0.0, 'lin'),
    (11.05, (-2.45, 0.55, 0.95), 0.30, 'out'),
    (11.60, (-2.75, 0.55, 1.05), 1.05, 'io'),
    (12.30, (-0.90, 0.00, 0.50), 0.45, 'io'),
    (12.95, (0.05, 0.00, 0.18), 0.0, 'io'),
    (15.00, (0.05, 0.00, 0.18), 0.0, 'io'),
]
YAW_KEYS = [
    (0.00, (140.0,), 0, 'out'), (0.55, (0.0,), 0, 'lin'), (1.05, (-8.0,), 0, 'io'),
    (1.50, (6.0,), 0, 'io'), (6.20, (14.0,), 0, 'io'), (6.65, (68.0,), 0, 'io'),
    (9.00, (68.0,), 0, 'io'), (9.45, (0.0,), 0, 'io'), (10.35, (-74.0,), 0, 'io'),
    (11.05, (-52.0,), 0, 'io'), (11.60, (-18.0,), 0, 'io'), (12.30, (102.0,), 0, 'io'),
    (12.95, (368.0,), 0, 'io'), (15.0, (368.0,), 0, 'io'),
]
PITCH_KEYS = [
    (0.00, (-16.0,), 0, 'out'), (0.55, (5.0,), 0, 'lin'), (1.05, (9.0,), 0, 'io'),
    (1.50, (0.0,), 0, 'io'), (9.00, (0.0,), 0, 'io'), (9.45, (14.0,), 0, 'io'),
    (10.35, (3.0,), 0, 'io'), (11.60, (10.0,), 0, 'io'), (12.30, (12.0,), 0, 'io'),
    (12.95, (0.0,), 0, 'io'), (15.0, (0.0,), 0, 'io'),
]
LANDS = [(0.55, 1.0), (10.35, 1.0), (12.30, 0.55), (12.95, 1.15)]


def root_pos(t):
    p = track(t, ROOT_KEYS)
    return p


def air_env(t):
    """1 while airborne (leaps + opening fall)."""
    a = 1 - env(t, 0.55, 0.62, 0.05)
    b = env(t, 9.40, 9.55, 0.08) * (1 - env(t, 10.30, 10.42, 0.06))
    c = env(t, 11.55, 11.68, 0.08) * (1 - env(t, 12.25, 12.36, 0.06))
    d = env(t, 12.30, 12.42, 0.08) * (1 - env(t, 12.90, 13.00, 0.06))
    e = env(t, 1.05, 1.18, 0.08) * (1 - env(t, 1.42, 1.52, 0.06))
    return max(a if t < 0.62 else 0.0, b, c, d, e)


def dance_env(t):
    return env(t, 1.35, 6.30, 0.35) * (1 - env(t, 6.30, 6.75, 0.25))


def crystal_pulse(t):
    e = env(t, 6.40, 9.10, 0.3)
    burst = 2.4 * np.exp(-(((t - 8.85) / 0.16) ** 2))
    return 1.0 + e * (0.85 + 0.45 * np.sin(t * 11.0)) + burst


def overlay_squash(t):
    s = 0.0
    for tl, amp in LANDS:
        tau = t - tl
        if 0 <= tau < 0.7:
            s += -0.30 * amp * np.exp(-5.5 * tau) * np.cos(2 * np.pi * 2.6 * tau)
    return s


def camera_pose(t):
    u = ease_in_out_cubic(t / 15.0)
    az = np.radians(-17 + 30 * u + 0.55 * np.sin(t * 1.7) + 0.35 * np.sin(t * 2.9 + 1.3))
    radius = 9.0 - 2.05 * u - 0.40 * ease_out_back(env(t, 12.9, 15.0, 0.4))
    height = 2.90 - 0.78 * u
    p = root_pos(t)
    target = np.array([p[0] * 0.97 + 0.12, 1.12 + p[1] * 0.68, p[2] * 0.90])
    eye = target + np.array([np.sin(az) * radius, height - (1.12 + p[1] * 0.68), np.cos(az) * radius])
    return eye, target


def pose_character(N, M, t):
    ph = beat_phase(t)                     # per-beat phase
    p = root_pos(t).copy()
    de = dance_env(t)
    # dance bounce + sway
    p[1] += de * 0.11 * abs(np.sin(ph * 0.5)) if False else de * 0.10 * (0.5 - 0.5 * np.cos(ph))
    p[0] += de * 0.17 * np.sin(ph * 0.5)
    p[2] += de * 0.05 * np.sin(ph)
    # root velocity (numeric, pure)
    p_a = root_pos(t + 0.02); p_b = root_pos(max(t - 0.02, 0.0))
    vel = (p_a - p_b) / 0.04
    speed_xz = np.hypot(vel[0], vel[2])
    ae = air_env(t)
    yaw = np.radians(float(track(t, YAW_KEYS)[0]) + de * 8 * np.sin(ph * 0.5))
    pitch = np.radians(float(track(t, PITCH_KEYS)[0]))
    N['root'].pos = [p[0], p[1], p[2]]
    N['root'].rot = [pitch, yaw, de * 0.06 * np.sin(ph * 0.5)]

    # squash & stretch
    sq = overlay_squash(t)
    stretch = 0.13 * ae - 0.02 * de * np.cos(ph)
    sy = 1 + stretch + sq
    sxz = 1 - 0.55 * (stretch + sq)
    N['body'].scale = [sxz, sy, sxz]
    body_roll = de * 0.10 * np.sin(ph * 0.5)
    N['body'].rot = [0.0, 0.0, body_roll]

    w_point = env(t, 6.55, 9.05, 0.30)
    w_finale = smootherstep((t - 12.95) / 0.3) if t > 12.95 else 0.0
    w_crouch = 0.0
    for tl, _a in LANDS:
        tau = t - tl
        if 0 <= tau < 0.55:
            w_crouch = max(w_crouch, np.exp(-4.5 * tau))
    # anticipation crouch before big leaps
    w_crouch = max(w_crouch, env(t, 9.05, 9.45, 0.18) * (1 - env(t, 9.45, 9.7, 0.1)),
                   env(t, 11.05, 11.55, 0.18) * (1 - env(t, 11.55, 11.8, 0.1)))

    # ---- arms: [pitchX, rollZ] per side; negative pitch raises forward
    groove = np.sin(ph)                    # alternates each beat
    groove2 = np.sin(ph * 0.5)
    # dance: pump alternately, elbows bent, rolls out
    dR = [-0.55 - 0.75 * (0.5 + 0.5 * groove), 0.68 + 0.20 * groove2]
    dL = [-0.55 - 0.75 * (0.5 - 0.5 * groove), -0.68 - 0.20 * groove2]
    dRe = -0.85 - 0.35 * (0.5 + 0.5 * groove)
    dLe = -0.85 - 0.35 * (0.5 - 0.5 * groove)
    # point (+X arm forward at crystal, -X akimbo)
    pR = [-1.45 + 0.10 * np.sin(t * 9), 0.25]
    pL = [0.15, -0.55]
    pRe, pLe = -0.12, -1.55
    # leap: windmill / trail
    lR = [0.7 + 0.9 * np.sin(t * 9.0), 0.85]
    lL = [0.7 + 0.9 * np.sin(t * 9.0 + np.pi), -0.85]
    lRe = lLe = -0.45
    # finale: both up-out, waving
    fR = [0.15 + 0.18 * np.sin(t * 10), 2.45 + 0.22 * np.sin(t * 10)]
    fL = [0.15 + 0.18 * np.sin(t * 10 + 1.2), -2.45 - 0.22 * np.sin(t * 10 + 1.2)]
    fRe = fLe = -0.25
    # crouch: arms swing back-down or down at sides
    cR = [0.55, 0.30]; cL = [0.55, -0.30]; cRe = cLe = -0.30
    # idle / landing base
    iR = [-0.15 + de * 0, 0.28]; iL = [-0.15, -0.28]; iRe = iLe = -0.45

    def blend(vals):
        # vals: list of (weight, [pitch, roll], elbow)
        tw = sum(w for w, _, _ in vals) or 1e-9
        # normalize-ish: main weights are envelopes that should dominate
        pr = [0.0, 0.0]; el = 0.0
        for w, prr, ee in vals:
            pr[0] += w * prr[0]; pr[1] += w * prr[1]; el += w * ee
        return [pr[0] / max(tw, 1.0) if tw < 1 else pr[0], pr[1] / max(tw, 1.0) if tw < 1 else pr[1], el / max(tw, 1.0) if tw < 1 else el]

    w_idle = max(0.0, 1 - de - w_point - w_finale - ae - w_crouch)
    Rr = blend([(w_idle, iR, iRe), (de, dR, dRe), (w_point, pR, pRe), (ae, lR, lRe), (w_finale, fR, fRe), (w_crouch, cR, cRe)])
    Lr = blend([(w_idle, iL, iLe), (de, dL, dLe), (w_point, pL, pLe), (ae, lL, lLe), (w_finale, fL, fLe), (w_crouch, cL, cLe)])
    N['shR'].rot = [Rr[0], 0, Rr[1]]
    N['elR'].rot = [Rr[2], 0, 0]
    N['shL'].rot = [Lr[0], 0, Lr[1]]
    N['elL'].rot = [Lr[2], 0, 0]

    # ---- legs
    stepR = de * (0.38 * np.sin(ph * 0.5))
    stepL = de * (0.38 * np.sin(ph * 0.5 + np.pi))
    tuck = ae * (-0.75)
    crouch_hip = w_crouch * -0.65
    N['hipR'].rot = [tuck + crouch_hip + stepR + ae * 0.25, 0, 0.05]
    N['hipL'].rot = [tuck + crouch_hip + stepL + ae * 0.25, 0, -0.05]
    knee_dance_R = de * (0.25 + 0.45 * max(0.0, -np.sin(ph * 0.5)))
    knee_dance_L = de * (0.25 + 0.45 * max(0.0, np.sin(ph * 0.5)))
    N['kneeR'].rot = [ae * 0.85 + w_crouch * 0.95 + knee_dance_R + 0.08, 0, 0]
    N['kneeL'].rot = [ae * 0.85 + w_crouch * 0.95 + knee_dance_L + 0.08, 0, 0]

    # ---- head
    head_tilt = de * 0.14 * np.sin(ph * 0.5) + w_finale * 0.10 * np.sin(t * 3.0)
    head_pitch = de * 0.07 * np.sin(ph) - ae * 0.22 - w_finale * 0.22 + w_point * 0.05
    head_yaw = w_point * -0.55 + de * 0.18 * np.sin(ph * 0.25) + ae * 0.2
    N['head'].rot = [head_pitch, head_yaw, head_tilt]
    N['neck'].rot = [w_crouch * 0.25, 0, 0]

    # ---- eyes: blink cycle + happy finale
    cyc = (t % 3.7)
    blink = 1.0
    if cyc < 0.22:
        blink = 0.12 + 0.88 * abs(np.sin(np.pi * cyc / 0.22)) * 0 + 0.88 * (cyc / 0.22) if cyc > 0.11 else 0.12 + 0.88 * (1 - cyc / 0.11) * 0 + 0.12
        blink = 0.12 if 0.04 < cyc < 0.18 else (0.12 + 0.88 * (cyc / 0.04) if cyc <= 0.04 else 0.12 + 0.88 * ((cyc - 0.18) / 0.04))
        blink = min(1.0, max(0.12, blink))
    happy = w_finale
    eye_sy = blink * (1 - happy) + 0.16 * happy
    if w_point > 0.5:
        eye_sy *= 0.75 + 0.25 * np.abs(np.sin(t * 5))
    for en in N['eyes']:
        en.scale = [1.0, eye_sy, 1.0]

    # ---- antenna spring (driven by vertical velocity)
    ant_x = np.clip(-vel[1] * 0.10, -0.5, 0.55) + 0.07 * np.sin(t * 6.3) * (0.3 + ae)
    ant_z = np.clip(-vel[0] * 0.06, -0.3, 0.3) + 0.06 * np.sin(t * 5.1 + 1.0)
    N['antenna'].rot = [ant_x, 0, ant_z]
    M['gold'].emissive_pulse = 1.15 + 0.55 * np.sin(t * 4.2) + 1.6 * np.exp(-(((t - 8.85) / 0.25) ** 2))
    M['core'].emissive_pulse = 1.25 + 0.6 * np.sin(ph) * de + 0.3 * np.sin(t * 7)

    # ---- scarf secondary motion (lagged sine chain)
    excite = 0.35 + 0.65 * max(ae, de, w_finale)
    vback = np.clip(speed_xz * 0.10, 0, 0.5)
    for i, seg in enumerate(N['scarf']):
        seg.rot = [0.30 + vback + excite * 0.34 * np.sin(2 * np.pi * 1.9 * t - i * 0.95),
                   0.10 * np.sin(2 * np.pi * 1.3 * t - i * 0.8) * excite,
                   0.12 * np.sin(2 * np.pi * 2.3 * t - i * 1.1) * excite]
    return p


# ------------------------------------------------------------------ scene --
def build_static(M):
    """Returns (opaque list, helpers dict with animated anchor positions)."""
    out = []
    leaf_mats = ['leaf', 'leaf_dark', 'leaf_light']

    def add_island(center, radius, depth, seed, with_tree=False, tree_scale=1.0):
        top, side = island_geoms(radius, depth, seed)
        top = placed(top, center)
        side = placed(side, center)
        out.append((mesh(top, M['grass']), None))
        out.append((mesh(side, M['rock']), None))
        return center

    # main island (center 0, top y=0)
    add_island((0, 0, 0), 5.4, 3.9, seed=1)
    # mesa platform (leap landing), top y=0.55
    mesa_top, mesa_side = island_geoms(1.30, 1.15, seed=4)
    out.append((mesh(placed(mesa_top, (-2.75, 0.55, 1.05)), M['grass']), None))
    out.append((mesh(placed(mesa_side, (-2.75, 0.55, 1.05)), M['rock']), None))
    # floating islands
    add_island((-6.6, 3.1, -6.2), 1.7, 1.8, seed=7)
    add_island((2.8, 4.6, -6.5), 1.3, 1.3, seed=9)
    add_island((-3.4, 6.6, -13.5), 2.3, 2.3, seed=13)
    add_island((4.6, -2.6, -6.4), 1.15, 1.2, seed=17)
    add_island((-5.8, -1.7, -3.4), 0.95, 1.0, seed=19)

    # distant mountains (ring) rising from cloud sea
    mrng = np.random.default_rng(31)
    for i in range(11):
        ang = i / 11 * 2 * np.pi + mrng.uniform(-0.12, 0.12)
        dist = mrng.uniform(21, 30)
        hgt = mrng.uniform(8, 15)
        rad = mrng.uniform(4.5, 8)
        x, z = np.sin(ang) * dist, np.cos(ang) * dist * 0.92 - 4
        g = G.flat_shade(*G.cone(rad, hgt, 8))
        g = placed(g, (x, -7.5 + hgt / 2, z), (0, mrng.uniform(0, 3), 0))
        out.append((mesh(g, M['mountain'] if i % 2 else M['mountain2'], cast=False), None))
    # cloud sea floor
    sea = placed(G.disc(46, seg=36, rings=2), (0, -7.6, -6))
    out.append((mesh(sea, M['cloud_sea'], cast=False), None))

    # ---- trees on main island
    def add_tree(pos, s, seed):
        tg = tree_geoms(rng, s, leaf_mats)
        for mk, g in tg.items():
            out.append((mesh(placed(g, (pos[0], pos[1] - 0.03, pos[2]), (0, seed * 1.7, 0)), M[mk]), None))

    add_tree((-3.7, 0, -1.5), 1.15, 1)
    add_tree((3.9, 0, -1.7), 0.95, 2)
    add_tree((3.0, 0, 2.4), 0.62, 3)
    add_tree((-1.3, 0, -3.5), 0.85, 4)
    add_tree((-6.6, 3.1, -6.2), 0.8, 5)
    add_tree((2.8, 4.6, -6.5), 0.65, 6)
    add_tree((-3.4, 6.6, -13.5), 1.25, 7)

    # ---- hero crystal cluster (right-front) + small clusters
    def add_cluster(pos, big, seed, hero=False):
        pc, pm = crystal_cluster_geoms(rng, seed, big)
        mc = M['crystal_hero'] if hero else M['crystal_cyan']
        for g in pc:
            out.append((mesh(placed(g, pos), mc), None))
        for g in pm:
            out.append((mesh(placed(g, pos), M['crystal_mag']), None))
        base = placed(G.flat_shade(*G.sphere(0.5, 8, 6)), (pos[0], 0.02, pos[2]), (0, 0, 0), (big * 0.55, big * 0.22, big * 0.55))
        out.append((mesh(base, M['rock']), None))

    add_cluster((1.45, 0, 0.55), 2.1, 21, hero=True)
    add_cluster((-4.1, 0, 1.9), 0.9, 22)
    add_cluster((4.0, 0, 1.5), 0.7, 23)
    add_cluster((2.85, 4.6, -6.05), 0.7, 24)
    add_cluster((-3.3, 0.55, 0.6), 0.55, 25)

    # ---- portal (left-back)
    portal_c = np.array([-2.55, 1.92, -2.35])
    ring = placed(G.torus(1.45, 0.17, 30, 12), portal_c, (0, 0.55, 0.06))
    out.append((mesh(ring, M['portal_stone']), None))
    inner = placed(G.disc(1.34, seg=26, rings=3), portal_c, (np.pi / 2, 0, 0))
    inner = placed(inner, (0, 0, 0), (0, 0.55, 0))
    out.append((mesh(inner, M['portal_inner'], cast=False), None))
    for sgn in (-1, 1):
        pil = placed(G.box(0.34, 1.2, 0.34), (portal_c[0] + sgn * 1.25, 0.55, portal_c[2] + 0.35), (0, 0.4, sgn * 0.05))
        out.append((mesh(pil, M['portal_stone']), None))
        cap = placed(G.sphere(0.16, 10, 8), (portal_c[0] + sgn * 1.25, 1.22, portal_c[2] + 0.35))
        out.append((mesh(cap, M['gold']), None))

    # ---- crates + barrel + signpost
    crate1 = placed(G.box(0.55, 0.55, 0.55), (-3.35, 0.28, -2.85), (0, 0.4, 0))
    crate2 = placed(G.box(0.44, 0.44, 0.44), (-3.28, 0.78, -2.8), (0, 0.9, 0))
    barrel = placed(G.cylinder(0.27, 0.31, 0.72, 14), (-2.72, 0.36, -3.05))
    for g in (crate1, crate2, barrel):
        out.append((mesh(g, M['wood']), None))
    # (signpost removed: read as clutter in frame center)

    # ---- mushroom lamps
    lamp_tips = []
    for (lx, lz, s) in [(1.25, 1.55, 1.0), (-1.75, -0.95, 0.8), (3.1, -2.2, 0.9)]:
        stem = placed(G.cylinder(0.07 * s, 0.10 * s, 0.42 * s, 10), (lx, 0.21 * s, lz))
        cap = placed(G.sphere(0.21 * s, 12, 8), (lx, 0.46 * s, lz), (0, 0, 0), (1, 0.62, 1))
        out.append((mesh(stem, M['cream']), None))
        out.append((mesh(cap, M['gold']), None))
        lamp_tips.append(np.array([lx, 0.52 * s, lz]))

    # ---- rocks + grass tufts + flowers scatter (seeded, avoid center stage)
    r2 = np.random.default_rng(77)
    rock_parts = []
    for _ in range(14):
        ang = r2.uniform(0, 2 * np.pi); rad = r2.uniform(2.4, 4.9)
        x, z = np.sin(ang) * rad, np.cos(ang) * rad
        if z > 1.1 and abs(x) < 1.9:
            continue  # keep the stage front-center clear
        s = r2.uniform(0.16, 0.5)
        g = G.flat_shade(*G.sphere(s, 7, 5))
        rock_parts.append(placed(g, (x, s * 0.35, z), (r2.uniform(0, 3), r2.uniform(0, 3), 0), (1, 0.75, 1)))
    out.append((mesh(G.merge(rock_parts), M['rock']), None))

    tuft_parts = []
    for _ in range(34):
        ang = r2.uniform(0, 2 * np.pi); rad = r2.uniform(1.7, 5.0)
        x, z = np.sin(ang) * rad, np.cos(ang) * rad
        for k in range(3):
            g = G.cone(0.035, r2.uniform(0.16, 0.3), 5)
            g = placed(g, (x + r2.uniform(-.05, .05), 0.10, z + r2.uniform(-.05, .05)),
                       (r2.uniform(-.3, .3), 0, r2.uniform(-.3, .3)))
            tuft_parts.append(g)
    tuft_mesh = mesh(G.merge(tuft_parts), M['leaf'], cast=False)
    out.append((tuft_mesh, None))

    flower_mats = [('cheek', (255, 150, 180)), ('gold', (255, 220, 90))]
    fparts = {0: [], 1: []}
    for _ in range(40):
        ang = r2.uniform(0, 2 * np.pi); rad = r2.uniform(1.9, 5.0)
        x, z = np.sin(ang) * rad, np.cos(ang) * rad
        g = G.sphere(0.045, 8, 6)
        fparts[r2.integers(0, 2)].append(placed(g, (x, 0.10, z)))
    out.append((mesh(G.merge(fparts[0]), M['cheek'], cast=False), None))
    out.append((mesh(G.merge(fparts[1]), M['gold'], cast=False), None))

    # ---- foreground parallax rocks (frame edges, near camera orbit)
    def fg_rock(pos, s, seed):
        g = G.flat_shade(*G.sphere(0.7, 8, 6))
        g = placed(g, pos, (seed, seed * 2, 0), (s * 1.5, s * 0.95, s * 1.15))
        out.append((mesh(g, M['rock']), None))
        cone_g = G.cone(0.62 * s, 1.1 * s, 9)
        cone_g = placed(cone_g, (pos[0], pos[1] - 0.85 * s, pos[2]), (np.pi, seed, 0))
        out.append((mesh(cone_g, M['rock']), None))
        grass_top = placed(G.disc(0.66 * s, seg=12, rings=2), (pos[0], pos[1] + 0.60 * s, pos[2]))
        out.append((mesh(grass_top, M['grass']), None))

    fg_rock((-4.15, -0.75, 4.35), 1.05, 1)
    fg_rock((4.7, -2.4, 3.1), 0.7, 2)
    fg_rock((-5.9, 3.7, 2.0), 0.38, 3)

    anchors = {
        'portal_c': portal_c,
        'crystal_tip': np.array([1.45, 1.85, 0.55]),
        'lamp_tips': lamp_tips,
        'lantern_fg': np.array([-4.15, 0.35, 4.35]),
        'waterfall_top': np.array([2.35, 4.05, -5.55]),
    }
    return out, anchors


# ------------------------------------------------------- dynamic builders --
def billboard_quad(center, right, up, w, h):
    c = np.asarray(center, float)
    r = np.asarray(right, float); u = np.asarray(up, float)
    verts = np.array([c - r * w / 2 - u * h / 2, c + r * w / 2 - u * h / 2,
                      c + r * w / 2 + u * h / 2, c - r * w / 2 + u * h / 2], np.float32)
    norms = np.tile(np.array([[0, 0, 1]], np.float32), (4, 1))
    uvs = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32)
    tris = np.array([[0, 1, 2], [0, 2, 3]], np.int32)
    return verts, norms, uvs, tris


def build_dynamic(M, anchors, cam_right, cam_up, t):
    """Transparent + animated bits for frame time t."""
    trans = []
    opaque_dyn = []

    # waterfall (scrolling)
    M['waterfall'].uv_offset = (0.0, -t * 0.55)
    wt = anchors['waterfall_top']
    fall_g = placed(G.plane(1.15, 7.0, 1), (wt[0], wt[1] - 3.2, wt[2] + 0.55), (0.10, 0.5, 0))
    trans.append((mesh(fall_g, M['waterfall'], cast=False), None))
    # mist at waterfall base
    for i in range(3):
        c = wt + np.array([0.2 * np.sin(t * 0.9 + i * 2.1), -3.3 + 0.1 * np.sin(t * 1.3 + i), 0.7 + 0.2 * np.cos(t * 0.7 + i)])
        s = 2.2 + 0.5 * np.sin(t * 1.8 + i * 2.0)
        trans.append((mesh(billboard_quad(c, cam_right, cam_up, s, s * 0.55), M['cloud'], cast=False), None))

    # clouds: sky drifters + cloud-sea puffs
    for i in range(6):
        base_x = -22 + i * 8.5
        x = ((base_x + t * (0.35 + 0.06 * i) + 26) % 52) - 26
        y = 6.5 + (i % 3) * 2.2 + np.sin(t * 0.11 + i * 1.7) * 0.5
        z = -22 - (i % 2) * 6
        s = 9 + (i % 3) * 3.5
        trans.append((mesh(billboard_quad((x, y, z), cam_right, cam_up, s, s * 0.5), M['cloud'], cast=False), None))
    for i in range(6):
        ang = i / 6 * 2 * np.pi + 0.4
        c = (np.sin(ang) * 13, -6.2 + 0.4 * np.sin(t * 0.2 + i), -10 + np.cos(ang) * 6)
        s = 8 - (i % 3)
        trans.append((mesh(billboard_quad(c, cam_right, cam_up, s, s * 0.48), M['cloud'], cast=False), None))

    # glow sprites: lamps, lantern, hero crystal, portal core
    pulse = crystal_pulse(t)
    glows = [
        (anchors['crystal_tip'], 1.5 * (0.8 + 0.25 * pulse), M['glow_cyan']),
        (anchors['portal_c'], 3.0, M['glow_cyan']),
        (anchors['lantern_fg'], 0.85, M['glow']),
    ]
    for tip in anchors['lamp_tips']:
        glows.append((tip, 0.8, M['glow']))
    for c, s, mm in glows:
        trans.append((mesh(billboard_quad(c, cam_right, cam_up, s, s), mm, cast=False), None))

    # portal orbiting mini-crystals (opaque animated)
    pc = anchors['portal_c']
    rotm = R.mat_rot_y(0.55)
    for i in range(5):
        a = t * 1.15 + i * (2 * np.pi / 5)
        local = np.array([np.cos(a) * 1.45, np.sin(a) * 1.45, 0.0])
        w = (rotm @ np.concatenate([local, [1]]))[:3] + pc
        g = G.crystal(0.34, 0.09)
        m = R.compose(w, (a * 0.7, a, 0.3 * np.sin(t * 2 + i)))
        mm = M['crystal_mag'] if i % 2 else M['crystal_cyan']
        opaque_dyn.append((mesh(g, mm), m))

    # fireflies (additive sprites)
    fr = np.random.default_rng(1234)
    bases = []
    for i in range(85):
        ang = fr.uniform(0, 2 * np.pi); rad = fr.uniform(0.8, 6.2)
        bases.append((np.sin(ang) * rad, fr.uniform(0.3, 3.1), np.cos(ang) * rad,
                      fr.uniform(0, 2 * np.pi), fr.uniform(0.5, 1.3)))
    verts_all, norms_all, uvs_all, tris_all = [], [], [], []
    off = 0
    for (bx, by, bz, ph, sp) in bases:
        c = (bx + 0.55 * np.sin(t * sp + ph), by + 0.35 * np.sin(t * sp * 1.3 + ph * 2), bz + 0.55 * np.cos(t * sp * 0.8 + ph))
        tw = 0.7 + 0.3 * np.sin(t * 3.1 + ph * 3)
        s = 0.052 * tw + 0.014
        q = billboard_quad(c, cam_right, cam_up, s * 2, s * 2)
        verts_all.append(q[0]); norms_all.append(q[1]); uvs_all.append(q[2])
        tris_all.append(q[3] + off)
        off += 4
    if verts_all:
        g = (np.concatenate(verts_all), np.concatenate(norms_all), np.concatenate(uvs_all), np.concatenate(tris_all))
        trans.append((mesh(g, M['firefly'], cast=False), None))

    # crystal sparkle burst at t=8.85
    tau = t - 8.85
    if 0 <= tau < 1.15:
        sr = np.random.default_rng(99)
        verts_all, norms_all, uvs_all, tris_all = [], [], [], []
        off = 0
        tip = anchors['crystal_tip']
        fade = 1 - tau / 1.15
        for i in range(38):
            th = sr.uniform(0, 2 * np.pi); ph2 = sr.uniform(-0.4, 1.1)
            sp = sr.uniform(0.8, 2.1)
            vel = np.array([np.cos(th) * np.cos(ph2), np.sin(ph2) + 0.5, np.sin(th) * np.cos(ph2)]) * sp
            c = tip + vel * tau + np.array([0, -1.1, 0]) * tau * tau
            s = 0.13 * fade * (0.7 + 0.3 * np.sin(t * 17 + i))
            if s <= 0.01:
                continue
            q = billboard_quad(c, cam_right, cam_up, s * 2, s * 2)
            verts_all.append(q[0]); norms_all.append(q[1]); uvs_all.append(q[2])
            tris_all.append(q[3] + off); off += 4
        if verts_all:
            g = (np.concatenate(verts_all), np.concatenate(norms_all), np.concatenate(uvs_all), np.concatenate(tris_all))
            trans.append((mesh(g, M['firefly'], cast=False), None))

    # confetti finale (opaque fluttering quads)
    tau = t - 13.30
    if 0 <= tau < 1.75:
        cr = np.random.default_rng(7)
        cols = [(46, 196, 182), (255, 140, 66), (255, 92, 225), (255, 214, 64), (140, 120, 255)]
        by_mat = {i: [] for i in range(5)}
        for i in range(115):
            th = cr.uniform(0, 2 * np.pi); rr = cr.uniform(0.1, 0.9)
            ox, oz = np.cos(th) * rr, np.sin(th) * rr
            vx, vz = cr.uniform(-0.9, 0.9), cr.uniform(-0.9, 0.9)
            vy = cr.uniform(1.2, 2.6)
            c = np.array([ox + vx * tau + 0.15 * np.sin(t * 6 + i),
                          2.7 + vy * tau - 2.1 * tau * tau,
                          0.18 + oz + vz * tau])
            shrink = 1.0 if tau < 1.35 else max(0.0, 1 - (tau - 1.35) / 0.4)
            if shrink <= 0.02 or c[1] < 0.06:
                continue
            rot = (t * cr.uniform(3, 7) + i, t * cr.uniform(2, 5) + i * 2, cr.uniform(0, 3))
            g = G.plane(0.11 * shrink, 0.16 * shrink)
            g = placed(g, c, rot)
            by_mat[i % 5].append(g)
        for ci, gs in by_mat.items():
            if not gs:
                continue
            mm = R.MaterialDevice if False else None
            mat = CONF[mci] if False else CONFETTI_MATS[ci]
            opaque_dyn.append((mesh(G.merge(gs), mat), None))

    return opaque_dyn, trans


CONFETTI_MATS = []
def init_confetti(M):
    global CONFETTI_MATS
    cols = [(46, 196, 182), (255, 140, 66), (255, 92, 225), (255, 214, 64), (140, 120, 255)]
    CONFETTI_MATS = [R.Material(color=c, roughness=0.55, double_sided=True, flat=True) for c in cols]
    return CONFETTI_MATS


CAPTIONS = [
    (0.15, 1.75, "OI! EU SOU O NIPO!"),
    (2.00, 4.30, "BORA DANÇAR!"),
    (4.55, 6.25, "QUE RITMO BOM!"),
    (6.60, 8.90, "OLHA O CRISTAL!"),
    (9.15, 11.05, "VEM COMIGO!"),
    (11.35, 13.05, "QUASE LÁ!"),
    (13.25, 14.92, "CONSEGUI!"),
]
