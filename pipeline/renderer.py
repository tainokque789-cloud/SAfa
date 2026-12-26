"""Software 3D renderer (NumPy) for headless TikTok video generation.

Implements the mandatory visual standard without a GPU:
- perspective camera (FOV configurable), near-plane clipping
- 3-point lighting: Key (shadowed) + Fill (~30%) + Rim, hemisphere ambient
- shadow map (PCF) from the key light
- procedural PBR-ish materials: diffuse/roughness/normal maps, GGX specular
- exponential fog (FogExp2 equivalent)
- gradient sky + sun glow background
- ACES filmic tone mapping + sRGB-ish gamma, vignette
Pure functions of the input geometry; no scene state kept between frames
except buffers reused for speed.
"""
import numpy as np


# ---------------------------------------------------------------- math ----
def mat_identity():
    return np.eye(4, dtype=np.float64)


def mat_translate(p):
    m = np.eye(4)
    m[:3, 3] = p
    return m


def mat_scale(s):
    m = np.eye(4)
    if np.isscalar(s):
        m[0, 0] = m[1, 1] = m[2, 2] = s
    else:
        m[0, 0], m[1, 1], m[2, 2] = s
    return m


def mat_rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], float)


def mat_rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]], float)


def mat_rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float)


def compose(pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """TRS matrix. rot = euler XYZ radians (applied Z*Y*X extrinsically-ish:
    R = Rx * Ry * Rz applied to vector means intrinsic Z then Y then X;
    good enough for character posing)."""
    m = mat_translate(pos) @ mat_rot_x(rot[0]) @ mat_rot_y(rot[1]) @ mat_rot_z(rot[2]) @ mat_scale(scale)
    return m


def look_at(eye, target, up=(0.0, 1.0, 0.0)):
    """Returns (view_matrix world->view, right, upv, fwd) world basis vectors.
    View space: x right, y up, z backward (camera looks along -z)."""
    eye = np.asarray(eye, float)
    target = np.asarray(target, float)
    up = np.asarray(up, float)
    fwd = target - eye
    fwd = fwd / (np.linalg.norm(fwd) + 1e-12)
    right = np.cross(fwd, up)
    right = right / (np.linalg.norm(right) + 1e-12)
    upv = np.cross(right, fwd)
    view = np.eye(4)
    view[0, :3] = right
    view[1, :3] = upv
    view[2, :3] = -fwd
    view[:3, 3] = -view[:3, :3] @ eye
    return view, right, upv, fwd


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64) / 255.0 if np.max(np.abs(c)) > 1.5 else np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# -------------------------------------------------------------- textures ----
class Texture:
    """Float texture (H,W,3|4), linear values. Bilinear sample, repeat wrap."""

    def __init__(self, arr):
        self.arr = np.asarray(arr, dtype=np.float32)
        self.h, self.w = self.arr.shape[:2]
        self.ch = self.arr.shape[2] if self.arr.ndim == 3 else 1

    def sample(self, uv):
        a = self.arr
        x = uv[:, 0] * self.w - 0.5
        y = uv[:, 1] * self.h - 0.5
        x0 = np.floor(x).astype(np.int64)
        y0 = np.floor(y).astype(np.int64)
        fx = (x - x0)[:, None]
        fy = (y - y0)[:, None]
        x0w = x0 % self.w; x1w = (x0 + 1) % self.w
        y0w = y0 % self.h; y1w = (y0 + 1) % self.h
        c00 = a[y0w, x0w]; c10 = a[y0w, x1w]; c01 = a[y1w, x0w]; c11 = a[y1w, x1w]
        top = c00 * (1 - fx) + c10 * fx
        bot = c01 * (1 - fx) + c11 * fx
        return (top * (1 - fy) + bot * fy).astype(np.float32)


# -------------------------------------------------------------- material ----
class Material:
    def __init__(self, color=(1, 1, 1), map=None, roughness_map=None, normal_map=None,
                 roughness=0.85, metalness=0.0, emissive=(0, 0, 0), emissive_intensity=1.0,
                 emissive_map=None, alpha=1.0, alpha_map=None, double_sided=False,
                 transparent=False, additive=False, uv_scale=(1, 1), uv_offset=(0, 0),
                 wrap=0.0, flat=False):
        # color given as sRGB 0..255 ints or 0..1 floats -> stored linear
        self.color = srgb_to_linear(np.array(color, float))
        self.map = map
        self.roughness_map = roughness_map
        self.normal_map = normal_map
        self.normal_strength = 1.0
        self.roughness = float(roughness)
        self.metalness = float(metalness)
        self.emissive = srgb_to_linear(np.array(emissive, float)) * float(emissive_intensity)
        self.emissive_map = emissive_map
        self.alpha = float(alpha)
        self.alpha_map = alpha_map
        self.double_sided = double_sided
        self.transparent = transparent
        self.additive = additive
        self.uv_scale = uv_scale
        self.uv_offset = uv_offset
        self.wrap = float(wrap)          # wrap lighting amount (soft terminator)
        self.flat = flat                 # per-face normals expected, cheap path
        self.emissive_pulse = 1.0

    def clone(self, **kw):
        import copy
        m = copy.copy(self)
        for k, v in kw.items():
            if k == 'color':
                m.color = srgb_to_linear(np.array(v, float))
            elif k == 'emissive':
                m.emissive = srgb_to_linear(np.array(v, float)) * m.emissive_pulse
            else:
                setattr(m, k, v)
        return m


class Mesh:
    def __init__(self, geom, material):
        self.verts, self.normals, self.uvs, self.tris = geom
        self.material = material
        self._v64 = np.asarray(self.verts, dtype=np.float64)
        self._n64 = np.asarray(self.normals, dtype=np.float64)
        self._u64 = np.asarray(self.uvs, dtype=np.float64)


class Light:
    def __init__(self, direction, color, intensity, shadow=False, is_rim=False, wrap=0.0):
        d = np.asarray(direction, float)
        self.dir = d / (np.linalg.norm(d) + 1e-12)   # direction TO the light
        self.color = srgb_to_linear(np.array(color, float)) * float(intensity)
        self.shadow = shadow
        self.is_rim = is_rim
        self.wrap = wrap


_AMB_GND = np.array([0.45, 0.35, 0.28])
_AMB_SKY = np.array([0.55, 0.62, 0.85])


# -------------------------------------------------------------- renderer ----
class Renderer:
    def __init__(self, width, height, fov_deg=42.0, near=0.25, far=120.0,
                 fog_color=(255, 190, 140), fog_density=0.020,
                 sky_top=(96, 84, 168), sky_mid=(255, 156, 118), sky_bot=(255, 205, 150),
                 sun_dir=(-0.5, 0.55, 0.45), sun_color=(255, 190, 120),
                 exposure=1.35, gamma=1.0 / 2.0, shadow_size=1024, shadow_half=8.5,
                 vignette=0.16):
        self.W, self.H = int(width), int(height)
        self.fov = np.radians(fov_deg)
        self.near, self.far = near, far
        self.fx = self.fy = (self.H / 2) / np.tan(self.fov / 2)
        self.cx, self.cy = self.W / 2, self.H / 2
        self.tan_x = (self.W / 2) / self.fx
        self.tan_y = (self.H / 2) / self.fy
        self.fog_color = srgb_to_linear(np.array(fog_color, float))
        self.fog_density = float(fog_density)
        self.sky_top = srgb_to_linear(np.array(sky_top, float))
        self.sky_mid = srgb_to_linear(np.array(sky_mid, float))
        self.sky_bot = srgb_to_linear(np.array(sky_bot, float))
        sd = np.asarray(sun_dir, float); sd = sd / np.linalg.norm(sd)
        self.sun_dir = sd
        self.sun_color = srgb_to_linear(np.array(sun_color, float))
        self.exposure = exposure
        self.gamma = gamma
        self.shadow_size = int(shadow_size)
        self.shadow_half = float(shadow_half)
        self.vignette = float(vignette)
        self.lights = []
        self.color_buf = np.zeros((self.H, self.W, 3), np.float32)
        self.depth_buf = np.full((self.H, self.W), -1e30, np.float32)  # inv-distance key
        self.sm = np.full((self.shadow_size, self.shadow_size), 2.0, np.float32)
        self.sm_depth = np.full((self.shadow_size, self.shadow_size), -1e30, np.float32)
        self.cam_pos = np.zeros(3)
        self.view = np.eye(4)
        self.right = np.array([1., 0, 0]); self.upv = np.array([0., 1, 0]); self.fwd = np.array([0., 0, -1])
        self.key_light_view = None
        self.key_clip = None  # world -> shadow uv/depth

    # ---------------------------------------------------------- camera --
    def set_camera(self, eye, target, up=(0.0, 1.0, 0.0)):
        self.view, self.right, self.upv, self.fwd = look_at(eye, target, up)
        self.cam_pos = np.asarray(eye, float)

    def _setup_shadow(self, key_light):
        # light sits along +dir from scene center (0, 0.4, 0)
        center = np.array([0.0, 0.4, 0.0])
        eye = center + key_light.dir * 18.0
        view, right, upv, fwd = look_at(eye, center)
        self._sm_view = view
        half = self.shadow_half
        S = self.shadow_size
        # ortho projection mapping view -> clip (uv 0..1, depth 0..1), near=6 far=30
        n, f = 6.0, 32.0
        self._sm_near, self._sm_far = n, f
        # clip = world -> (u,v,depth): u = (x/(2half)+.5), v=(y/(2half)+.5), depth=(-z-n)/(f-n)
        P = np.zeros((4, 4))
        P[0, 0] = 1 / (2 * half); P[0, 3] = 0.5
        P[1, 1] = 1 / (2 * half); P[1, 3] = 0.5
        P[2, 2] = -1.0 / (f - n); P[2, 3] = -n / (f - n)
        P[3, 3] = 1.0
        self.key_clip = P @ view

    # ---------------------------------------------------------- background --
    def _render_background(self):
        W, H = self.W, self.H
        xs = (np.arange(W, dtype=np.float32) + 0.5 - self.cx) / self.fx
        ys = (self.cy - (np.arange(H, dtype=np.float32) + 0.5)) / self.fy
        # dir = normalize(fwd + right*x*tanx? ) x already in tan units
        dx = self.fwd[0] + self.right[0] * xs[None, :] + self.upv[0] * ys[:, None]
        dy = self.fwd[1] + self.right[1] * xs[None, :] + self.upv[1] * ys[:, None]
        dz = self.fwd[2] + self.right[2] * xs[None, :] + self.upv[2] * ys[:, None]
        inv = 1.0 / np.sqrt(dx * dx + dy * dy + dz * dz + 1e-12)
        dx *= inv; dy *= inv; dz *= inv
        t = np.clip(dy, -1, 1)  # height factor
        # three-stop gradient
        lo = np.clip(t * 2 + 1, 0, 1)          # 0 bottom -> 1 horizon-ish
        hi = np.clip((t - 0.02) * 2.2, 0, 1)
        col = (self.sky_bot[None, None, :] * (1 - lo[..., None]) + self.sky_mid[None, None, :] * lo[..., None]) * (1 - hi[..., None]) \
            + self.sky_top[None, None, :] * hi[..., None]
        # below horizon: sink toward deep warm haze (cloud sea)
        below = np.clip(-t * 3.0, 0, 1)[..., None]
        deep = self.sky_bot * 0.55 + np.array([0.10, 0.06, 0.12], np.float32)
        col = col * (1 - below) + deep[None, None, :] * below
        # sun glow
        sd = self.sun_dir
        d = np.clip(dx * sd[0] + dy * sd[1] + dz * sd[2], 0, 1)
        glow = (d ** 24) * 0.18 + (d ** 180) * 0.7 + (d ** 600) * 1.3
        col += self.sun_color[None, None, :] * glow[..., None]
        self.color_buf[:] = col.astype(np.float32)
        self.depth_buf[:] = -1e30

    # ---------------------------------------------------------- core draw --
    def _clip_poly(self, poly):
        """Clip one polygon (list of (V,NV,Wpos,UV)) against -z >= near."""
        near = self.near
        clipped = []
        m = len(poly)
        for i in range(m):
            cur = poly[i]; nxt = poly[(i + 1) % m]
            dc = -cur[0][2]; dn = -nxt[0][2]
            cin = dc >= near; nin = dn >= near
            if cin:
                clipped.append(cur)
            if cin != nin:
                f = (dc - near) / (dc - dn + 1e-12)
                clipped.append(tuple(cc + (nn - cc) * f for cc, nn in zip(cur, nxt)))
        return clipped

    def _fill_tri_flat(self, sx, sy, d, WP, NVt, Ut, mat, mode):
        """Fast path for flat-shaded, untextured materials: one scalar shading
        evaluation per triangle, constant fill over the covered pixels.
        Shadow is sampled at the triangle centroid (fine for small tris)."""
        buf = self.color_buf; dbuf = self.depth_buf
        W, H = self.W, self.H
        keys = 1.0 / d
        x0 = int(max(0, np.floor(sx.min())))
        x1 = int(min(W - 1, np.ceil(sx.max())))
        y0 = int(max(0, np.floor(sy.min())))
        y1 = int(min(H - 1, np.ceil(sy.max())))
        if x1 < x0 or y1 < y0:
            return
        D = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sy[1] - sy[0]) * (sx[2] - sx[0])
        if abs(D) < 1e-12:
            return
        ys = np.arange(y0, y1 + 1, dtype=np.float64)
        xs = np.arange(x0, x1 + 1, dtype=np.float64)
        dxg = xs[None, :] - sx[0]
        dyg = ys[:, None] - sy[0]
        l1 = (dxg * (sy[2] - sy[0]) - dyg * (sx[2] - sx[0])) / D
        l2 = ((sx[1] - sx[0]) * dyg - (sy[1] - sy[0]) * dxg) / D
        l0 = 1.0 - l1 - l2
        inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not inside.any():
            return
        key_interp = l0 * keys[0] + l1 * keys[1] + l2 * keys[2]
        db_slice = dbuf[y0:y1 + 1, x0:x1 + 1]
        win = inside & (key_interp > db_slice)
        if not win.any():
            return
        # ---- scalar shading at centroid ----
        Pw = (WP[0] + WP[1] + WP[2]) / 3.0
        E1 = WP[1] - WP[0]; E2 = WP[2] - WP[0]
        Nw = np.cross(E1, E2)
        nl = float(np.sqrt(Nw @ Nw))
        if nl < 1e-12:
            Nw = NVt[0] @ self.view[:3, :3]
            nl = float(np.sqrt(Nw @ Nw))
            if nl < 1e-9:
                return
        Nw = Nw / nl
        if float(Nw @ (self.cam_pos - Pw)) < 0 and not mat.double_sided:
            Nw = -Nw
        base = mat.color
        upf = min(1.0, max(0.0, float(Nw[1]) * 0.5 + 0.5))
        amb = (_AMB_GND * (1 - upf) + _AMB_SKY * upf) * 0.42
        col = base * amb * (1 - mat.metalness * 0.7)
        Vv = self.cam_pos - Pw
        dl = float(np.sqrt(Vv @ Vv)) or 1e-9
        Vv = Vv / dl
        ndv = min(1.0, max(0.0, float(Nw @ Vv)))
        F0 = 0.04 * (1 - mat.metalness) + base * mat.metalness
        for li in self.lights:
            L = li.dir
            ndl_raw = float(Nw @ L)
            if li.wrap > 0:
                ndl = min(1.0, max(0.0, (ndl_raw + li.wrap) / (1 + li.wrap)))
            else:
                ndl = min(1.0, max(0.0, ndl_raw))
            shadow = 1.0
            if li.shadow:
                shadow = float(self._shadow_factor(Pw[None, :], Nw[None, :], np.array([ndl_raw]))[0])
            if li.is_rim:
                att = min(1.0, max(0.0, ndl_raw))
                fres = (1 - ndv) ** 3
                col = col + li.color * (att * 0.5 + fres * 0.95) * shadow * (base * 0.85 + 0.18)
                continue
            col = col + base * (1 - mat.metalness) / np.pi * li.color * ndl * shadow
            if (mat.roughness < 0.8 or mat.metalness > 0.0) and ndl > 0:
                Hv = L + Vv
                hl = float(np.sqrt(Hv @ Hv)) or 1e-9
                Hv = Hv / hl
                ndh = min(1.0, max(0.0, float(Nw @ Hv)))
                a2 = min(1.0, max(1e-4, mat.roughness ** 2))
                Dg = a2 / (np.pi * (ndh ** 2 * (a2 - 1) + 1) ** 2 + 1e-9)
                k = a2 / 2
                G = (ndv / max(ndv * (1 - k) + k, 1e-9)) * (max(ndl_raw, 0.0) / max(max(ndl_raw, 0.0) * (1 - k) + k, 1e-9))
                F = F0 + (1 - F0) * (1 - ndh) ** 5
                col = col + Dg * G * F / max(4 * ndv * max(ndl_raw, 0.0), 1e-6) * li.color * shadow
        col = col + mat.emissive * mat.emissive_pulse
        ff = 1.0 - float(np.exp(-((self.fog_density * dl) ** 2)))
        col = col * (1 - ff) + self.fog_color * ff
        if mode == 'transparent':
            a = mat.alpha
            sl = buf[y0:y1 + 1, x0:x1 + 1]
            if mat.additive:
                sl[win] = sl[win] + col * a
            else:
                sl[win] = col * a + sl[win] * (1 - a)
        else:
            db_slice[win] = key_interp[win]
            buf[y0:y1 + 1, x0:x1 + 1][win] = col

    def _fill_tri(self, sx, sy, d, WP, NVt, Ut, mat, mode):
        if (mode != 'shadow' and mat.flat and mat.map is None and mat.normal_map is None
                and mat.alpha_map is None and mat.roughness_map is None and mat.emissive_map is None):
            self._fill_tri_flat(sx, sy, d, WP, NVt, Ut, mat, mode)
            return
        if mode == 'shadow':
            buf = self.sm; dbuf = self.sm_depth
            W = H = self.shadow_size
            keys = -d
        else:
            buf = self.color_buf; dbuf = self.depth_buf
            W, H = self.W, self.H
            keys = 1.0 / d
        x0 = int(max(0, np.floor(sx.min())))
        x1 = int(min(W - 1, np.ceil(sx.max())))
        y0 = int(max(0, np.floor(sy.min())))
        y1 = int(min(H - 1, np.ceil(sy.max())))
        if x1 < x0 or y1 < y0:
            return
        D = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sy[1] - sy[0]) * (sx[2] - sx[0])
        if abs(D) < 1e-12:
            return
        ys = np.arange(y0, y1 + 1, dtype=np.float64)
        xs = np.arange(x0, x1 + 1, dtype=np.float64)
        dxg = xs[None, :] - sx[0]
        dyg = ys[:, None] - sy[0]
        l1 = (dxg * (sy[2] - sy[0]) - dyg * (sx[2] - sx[0])) / D
        l2 = ((sx[1] - sx[0]) * dyg - (sy[1] - sy[0]) * dxg) / D
        l0 = 1.0 - l1 - l2
        inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not inside.any():
            return
        key_interp = l0 * keys[0] + l1 * keys[1] + l2 * keys[2]
        db_slice = dbuf[y0:y1 + 1, x0:x1 + 1]
        win = inside & (key_interp > db_slice)
        if not win.any():
            return
        if mode == 'shadow':
            dnorm = ((-key_interp) - self._sm_near) / (self._sm_far - self._sm_near)
            db_slice[win] = key_interp[win]
            buf[y0:y1 + 1, x0:x1 + 1][win] = dnorm[win]
            return
        l0w = l0[win]; l1w = l1[win]; l2w = l2[win]
        invw = 1.0 / np.maximum(l0w / d[0] + l1w / d[1] + l2w / d[2], 1e-12)

        def interp(attr):
            return (l0w[:, None] * (attr[0] / d[0]) + l1w[:, None] * (attr[1] / d[1])
                    + l2w[:, None] * (attr[2] / d[2])) * invw[:, None]

        wp = interp(WP); nv = interp(NVt); uv = interp(Ut)
        col = self._shade(wp, nv, uv, mat, WP, Ut)
        if mode == 'transparent':
            a = col[1]; src = col[0]
            sl = buf[y0:y1 + 1, x0:x1 + 1]
            if mat.additive:
                sl[win] = sl[win] + src * a[:, None]
            else:
                sl[win] = src * a[:, None] + sl[win] * (1 - a[:, None])
        else:
            db_slice[win] = key_interp[win]
            buf[y0:y1 + 1, x0:x1 + 1][win] = col[0]

    def _draw(self, mesh, mat4, mode):
        """mode: 'opaque' | 'shadow' | 'transparent' (vectorized fast path)"""
        mat = mesh.material
        verts = mesh._v64; norms = mesh._n64; uvs = mesh._u64
        if mat4 is not None:
            R3 = mat4[:3, :3]
            wpos = verts @ R3.T + mat4[:3, 3]
            wn = norms @ R3.T
            ln = np.sqrt(np.einsum('ij,ij->i', wn, wn)); ln[ln == 0] = 1
            wn = wn / ln[:, None]
        else:
            wpos = verts; wn = norms
        if mode == 'shadow':
            view = self._sm_view
            W = H = self.shadow_size
            fscale = self.shadow_size / (2 * self.shadow_half)
            cx = cy = self.shadow_size / 2
        else:
            view = self.view
            W, H = self.W, self.H
            fscale = None
            cx, cy = self.cx, self.cy
        viewR = view[:3, :3]
        V = wpos @ viewR.T + view[:3, 3]
        NV = wn @ viewR.T
        tris = mesh.tris
        d_all = -V[:, 2]
        d_tri = d_all[tris]
        if mode == 'shadow':
            sx_all = V[:, 0] * fscale + cx
            sy_all = cy - V[:, 1] * fscale
            fast_mask = (d_tri > 0).all(1)
            clip_ids = np.empty(0, np.int64)
        else:
            with np.errstate(divide='ignore', invalid='ignore'):
                sx_all = V[:, 0] / d_all * self.fx + cx
                sy_all = cy - V[:, 1] / d_all * self.fy
            Pv = V[tris]
            fn = np.cross(Pv[:, 1] - Pv[:, 0], Pv[:, 2] - Pv[:, 0])
            cen = Pv.mean(axis=1)
            facing = np.einsum('ij,ij->i', fn, -cen) > 0
            if mat.double_sided:
                facing = np.ones(len(tris), bool)
            fast_mask = facing & (d_tri >= self.near).all(1)
            clip_ids = np.where(facing & ~fast_mask & (d_tri > 0).any(1))[0]
        sx_t = sx_all[tris]; sy_t = sy_all[tris]
        with np.errstate(invalid='ignore'):
            vis = fast_mask & (sx_t.max(1) >= 0) & (sx_t.min(1) < W) & (sy_t.max(1) >= 0) & (sy_t.min(1) < H)
        idxs = np.where(vis)[0]
        if idxs.size:
            W_t = wpos[tris]; N_t = NV[tris]; U_t = uvs[tris]
            for ti in idxs:
                self._fill_tri(sx_t[ti], sy_t[ti], d_tri[ti], W_t[ti], N_t[ti], U_t[ti], mat, mode)
        for ti in clip_ids:
            a, b, c = tris[ti]
            poly = [(V[a], NV[a], wpos[a], uvs[a]),
                    (V[b], NV[b], wpos[b], uvs[b]),
                    (V[c], NV[c], wpos[c], uvs[c])]
            clipped = self._clip_poly(poly)
            for fi in range(1, len(clipped) - 1):
                tri = (clipped[0], clipped[fi], clipped[fi + 1])
                P = np.array([t[0] for t in tri]); d = -P[:, 2]
                if (d <= 1e-6).any():
                    continue
                fn = np.cross(P[1] - P[0], P[2] - P[0])
                if np.dot(fn, -P.mean(0)) <= 0 and not mat.double_sided:
                    continue
                sx = P[:, 0] / d * self.fx + cx
                sy = cy - P[:, 1] / d * self.fy
                self._fill_tri(sx, sy, d, np.array([t[2] for t in tri]),
                               np.array([t[1] for t in tri]), np.array([t[3] for t in tri]), mat, mode)

    # ---------------------------------------------------------- shading --
    def _shade(self, P, N, UV, mat, WP3=None, U3=None):
        """Returns (color Nx3 linear, alpha N). P world pos, N view-space normals."""
        # to world normal
        # view rotation inverse = transpose of 3x3
        Nw = N @ self.view[:3, :3]  # v_world = R^T v_view ; rows: N @ R  (since R rows are basis)
        ln = np.linalg.norm(Nw, axis=1, keepdims=True); ln[ln == 0] = 1
        Nw = Nw / ln
        uv = UV * np.array(mat.uv_scale, float) + np.array(mat.uv_offset, float)
        base = np.tile(mat.color, (len(P), 1)).astype(np.float64)
        if mat.map is not None:
            sampled = mat.map.sample(uv)
            if sampled.shape[1] > 3:
                sampled = sampled[:, :3]
            base = base * sampled
        rough = np.full(len(P), mat.roughness)
        if mat.roughness_map is not None:
            rough = rough * mat.roughness_map.sample(uv)[:, 0]
        rough = np.clip(rough, 0.04, 1.0)
        if mat.normal_map is not None and not mat.flat and WP3 is not None:
            # tangent frame from this triangle (world space)
            Wp = WP3
            U0 = U3
            E1 = Wp[1] - Wp[0]; E2 = Wp[2] - Wp[0]
            d1 = U0[1] - U0[0]; d2 = U0[2] - U0[0]
            det = d1[0] * d2[1] - d2[0] * d1[1]
            if abs(det) > 1e-10:
                T = (E1 * d2[1] - E2 * d1[1]) / det
                B = (E2 * d1[0] - E1 * d2[0]) / det
                tl, bl = np.linalg.norm(T), np.linalg.norm(B)
                if tl > 1e-10 and bl > 1e-10:
                    T = T / tl; B = B / bl
                    nt = mat.normal_map.sample(uv) * 2 - 1
                    nt[:, 2] = np.maximum(nt[:, 2], 0.0)
                    Nw = Nw * nt[:, 2:3] + T[None, :] * (nt[:, 0:1] * mat.normal_strength) \
                        + B[None, :] * (nt[:, 1:2] * mat.normal_strength)
                    ln = np.linalg.norm(Nw, axis=1, keepdims=True); ln[ln == 0] = 1
                    Nw = Nw / ln
        Vv = self.cam_pos[None, :] - P
        dist = np.linalg.norm(Vv, axis=1, keepdims=True)
        Vv = Vv / np.maximum(dist, 1e-9)
        col = np.zeros((len(P), 3))
        # hemisphere ambient
        upf = np.clip(Nw[:, 1] * 0.5 + 0.5, 0, 1)
        amb = (_AMB_GND * (1 - upf[:, None]) + _AMB_SKY * upf[:, None]) * 0.42
        col += base * amb * (1 - mat.metalness * 0.7)
        metal = mat.metalness
        F0 = 0.04 * (1 - metal) + base * metal
        ndv = np.clip(np.sum(Nw * Vv, axis=1), 0, 1)
        for li in self.lights:
            L = li.dir
            ndl_raw = np.sum(Nw * L[None, :], axis=1)
            if li.wrap > 0:
                ndl = np.clip((ndl_raw + li.wrap) / (1 + li.wrap), 0, 1)
            else:
                ndl = np.clip(ndl_raw, 0, 1)
            shadow = np.ones(len(P))
            if li.shadow:
                shadow = self._shadow_factor(P, Nw, ndl_raw)
            if li.is_rim:
                fres = (1 - ndv) ** 3
                att = np.clip(ndl_raw, 0, 1)
                col += li.color[None, :] * (att * 0.5 + fres * 0.95)[:, None] * shadow[:, None] * (base * 0.85 + 0.18)
                continue
            diff = base * (1 - metal) / np.pi * li.color[None, :] * ndl[:, None] * shadow[:, None]
            col += diff
            # GGX specular (skipped for rough dielectrics: negligible there)
            if mat.roughness < 0.8 or metal > 0.0:
                Hv = L[None, :] + Vv
                hl = np.linalg.norm(Hv, axis=1, keepdims=True); hl[hl == 0] = 1
                Hv = Hv / hl
                ndh = np.clip(np.sum(Nw * Hv, axis=1), 0, 1)
                a2 = np.clip(rough ** 2, 1e-4, 1.0)
                D = a2 / (np.pi * (ndh ** 2 * (a2 - 1) + 1) ** 2 + 1e-9)
                def G1(x):
                    k = a2 / 2
                    return x / np.maximum(x * (1 - k) + k, 1e-9)
                G = G1(ndv) * G1(np.clip(ndl_raw, 0, 1))
                F = F0 + (1 - F0) * (1 - ndh[:, None]) ** 5
                spec = D[:, None] * G[:, None] * F / np.maximum(4 * ndv[:, None] * np.clip(ndl_raw, 0, 1)[:, None], 1e-6)
                spec *= (ndl > 0)[:, None] * shadow[:, None]
                col += spec * li.color[None, :]
        # emissive
        em = mat.emissive * mat.emissive_pulse
        if mat.emissive_map is not None:
            ems = mat.emissive_map.sample(uv)
            if ems.shape[1] > 3:
                ems = ems[:, :3]
            col += ems * em[None, :]
        else:
            col += em[None, :]
        # fog (exp2)
        dcam = dist[:, 0]
        ff = 1.0 - np.exp(-((self.fog_density * dcam) ** 2))
        col = col * (1 - ff[:, None]) + self.fog_color[None, :] * ff[:, None]
        # alpha
        alpha = np.full(len(P), mat.alpha)
        if mat.alpha_map is not None:
            atex = mat.alpha_map.sample(UV)  # unscaled uv for alpha maps
            alpha = alpha * atex[:, 3] if atex.shape[1] > 3 else alpha * atex[:, 0]
        return col, alpha

    def _shadow_factor(self, P, Nw, ndl_raw):
        # world -> shadow uv/depth (normal-offset sampling kills acne on curves)
        P = P + Nw * 0.035
        ph = np.concatenate([P, np.ones((len(P), 1))], axis=1)
        c = ph @ self.key_clip.T
        u = c[:, 0]; v = c[:, 1]; dep = c[:, 2]
        S = self.shadow_size
        xi = np.clip((u * S).astype(np.int64), 0, S - 1)
        yi = np.clip(((1 - v) * S).astype(np.int64), 0, S - 1)
        bias = 0.0025 + 0.008 * (1 - ndl_raw.clip(0, 1))
        thr = dep - bias
        lit = np.ones(len(P))
        # 3x3 PCF
        acc = np.zeros(len(P))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                xx = np.clip(xi + dx, 0, S - 1)
                yy = np.clip(yi + dy, 0, S - 1)
                stored = self.sm[yy, xx]
                acc += (thr <= stored).astype(float)
        lit = acc / 9.0
        # outside frustum -> lit
        outside = (u < 0.005) | (u > 0.995) | (v < 0.005) | (v > 0.995) | (dep > 1.0) | (dep < 0.0)
        lit[outside] = 1.0
        return lit

    # ---------------------------------------------------------- frame --
    def render(self, opaque, transparent=(), casters=None):
        """opaque/transparent: list of (Mesh, mat4|None). casters defaults to opaque.
        Returns uint8 sRGB (H,W,3)."""
        self._render_background()
        key = next((l for l in self.lights if l.shadow), None)
        if key is not None:
            self._setup_shadow(key)
            self.sm[:] = 2.0
            self.sm_depth[:] = -1e30
            for mesh, m in (casters if casters is not None else opaque):
                self._draw(mesh, m, 'shadow')
        for mesh, m in opaque:
            self._draw(mesh, m, 'opaque')
        # transparent sorted far->near by centroid view depth
        def depth_of(item):
            mesh, m = item
            v = mesh.verts[:1].astype(float)
            if m is not None:
                v = np.concatenate([v, np.ones((1, 1))], axis=1) @ m.T
                v = v[:, :3]
            vv = np.concatenate([v, np.ones((1, 1))], axis=1) @ self.view.T
            return -vv[0, 2]
        for mesh, m in sorted(transparent, key=lambda it: -depth_of(it)):
            self._draw(mesh, m, 'transparent')
        return self._tonemap()

    def _tonemap(self):
        col = self.color_buf.astype(np.float64) * self.exposure
        # vignette
        if self.vignette > 0:
            ys = np.linspace(-1, 1, self.H)[:, None]
            xs = np.linspace(-1, 1, self.W)[None, :]
            r2 = (xs ** 2 + ys ** 2) / 2
            vig = 1 - self.vignette * np.clip(r2 - 0.25, 0, 1) ** 1.5
            col *= vig[..., None]
        # ACES fitted (Narkowicz)
        col = np.clip(col * (2.51 * col + 0.03) / (col * (2.43 * col + 0.59) + 0.14), 0, 1)
        if self.gamma != 1.0:
            col = col ** self.gamma
        return (np.clip(col, 0, 1) * 255).astype(np.uint8)
