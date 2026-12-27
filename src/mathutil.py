"""Small 4x4 matrix / vector helpers (row-major matrices, column-vector convention)."""
import numpy as np

F = np.float32


def identity():
    return np.eye(4, dtype=np.float64)


def translate(x, y, z):
    m = identity()
    m[0, 3] = x
    m[1, 3] = y
    m[2, 3] = z
    return m


def scale(x, y=None, z=None):
    if y is None:
        y = z = x
    m = identity()
    m[0, 0] = x
    m[1, 1] = y
    m[2, 2] = z
    return m


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    m = identity()
    m[1, 1], m[1, 2] = c, -s
    m[2, 1], m[2, 2] = s, c
    return m


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    m = identity()
    m[0, 0], m[0, 2] = c, s
    m[2, 0], m[2, 2] = -s, c
    return m


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    m = identity()
    m[0, 0], m[0, 1] = c, -s
    m[1, 0], m[1, 1] = s, c
    return m


def euler(rx=0.0, ry=0.0, rz=0.0):
    """Y * X * Z order is convenient for limbs (pitch, twist, swing)."""
    return rot_y(ry) @ rot_x(rx) @ rot_z(rz)


def compose(t=(0, 0, 0), r=(0, 0, 0), s=(1, 1, 1)):
    return translate(*t) @ euler(*r) @ scale(*s)


def look_at(eye, target, up=(0, 1, 0)):
    eye = np.asarray(eye, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    up = np.asarray(up, dtype=np.float64)
    f = target - eye
    f /= np.linalg.norm(f) + 1e-12
    upn = up / (np.linalg.norm(up) + 1e-12)
    if abs(np.dot(f, upn)) > 0.999:
        upn = np.array([0.0, 0.0, 1.0])
    s = np.cross(f, upn)
    s /= np.linalg.norm(s) + 1e-12
    u = np.cross(s, f)
    m = identity()
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -np.dot(s, eye)
    m[1, 3] = -np.dot(u, eye)
    m[2, 3] = np.dot(f, eye)
    return m


def perspective(fov_y_deg, aspect, near, far):
    f = 1.0 / np.tan(np.radians(fov_y_deg) / 2.0)
    m = np.zeros((4, 4), dtype=np.float64)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = (2 * far * near) / (near - far)
    m[3, 2] = -1.0
    return m


def apply(m, pts):
    """Apply row-major matrix to (N,3) points -> (N,3)."""
    pts = np.asarray(pts, dtype=np.float64)
    h = np.concatenate([pts, np.ones((len(pts), 1))], axis=1)
    out = h @ m.T
    return out[:, :3]


def apply_dir(m, dirs):
    dirs = np.asarray(dirs, dtype=np.float64)
    out = dirs @ m[:3, :3].T
    return out


def normal_matrix(m):
    nm = np.linalg.inv(m[:3, :3]).T
    out = identity()
    out[:3, :3] = nm
    return out


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def ease_in_out_cubic(t):
    t = min(max(t, 0.0), 1.0)
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def ease_out_cubic(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - pow(1 - t, 3)


def ease_in_cubic(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * t


def ease_out_elastic(t, amp=1.0, period=0.4):
    t = min(max(t, 0.0), 1.0)
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    c4 = (2 * np.pi) / period
    return pow(2, -10 * t) * np.sin((t * 10 - 0.75) * c4) * amp + 1


def ease_out_back(t, s=1.7):
    t = min(max(t, 0.0), 1.0)
    return 1 + (s + 1) * pow(t - 1, 3) + s * pow(t - 1, 2)


def clamp01(x):
    return min(max(x, 0.0), 1.0)


def rv(m, v):
    """Rotate/scale a 3-vector by a 4x4 matrix (linear part only)."""
    return m[:3, :3] @ np.asarray(v, dtype=np.float64)
