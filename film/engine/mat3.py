"""Matemática mínima: vetores, matrizes de rotação, câmera 35 mm e projeção."""
import numpy as np

F32 = np.float32


def norm(v, axis=-1):
    v = np.asarray(v, dtype=F32)
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.maximum(n, 1e-9)


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=F32)


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=F32)


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=F32)


def frame_from_yaw_pitch_roll(yaw, pitch=0.0, roll=0.0):
    return rot_y(yaw) @ rot_x(pitch) @ rot_z(roll)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(e1 - e0, 1e-9), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ease_in_out(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = np.clip(t, 0.0, 1.0)
    return 1 - (1 - t) * (1 - t)


def ease_in(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t


class Cam:
    """Câmera perspectiva. `focal_px` vem de 35 mm equivalente na DIAGONAL do quadro."""

    def __init__(self, eye, target, up=(0.0, 1.0, 0.0), fpx=1782.0, aspect=0.5625,
                 near=0.045, ortho=None):
        self.eye = np.asarray(eye, dtype=F32)
        self.target = np.asarray(target, dtype=F32)
        self.up = np.asarray(up, dtype=F32)
        self.fpx = float(fpx)
        self.near = float(near)
        self.ortho = ortho  # (half_w, half_h) para a luz
        f = norm(self.target - self.eye)
        r = norm(np.cross(f, self.up))
        u = np.cross(r, f)
        self.R = np.stack([r, u, -f]).astype(F32)  # linhas: right, up, -forward
        self.fwd = f

    def clone(self, **kw):
        d = dict(eye=self.eye, target=self.target, up=self.up, fpx=self.fpx,
                 aspect=0.5625, near=self.near, ortho=self.ortho)
        d.update(kw)
        return Cam(d["eye"], d["target"], d["up"], d["fpx"], d["aspect"],
                   d["near"], d["ortho"])

    def to_cam(self, pts):
        return (np.asarray(pts, dtype=F32) - self.eye) @ self.R.T

    def project(self, pc, W, H):
        """pc: (...,3) espaço de câmera -> sx, sy, invd."""
        z = -pc[..., 2]
        invd = 1.0 / np.maximum(z, 1e-4)
        if self.ortho is not None:
            hw, hh = self.ortho
            sx = W * 0.5 + pc[..., 0] * (W * 0.5 / hw)
            sy = H * 0.5 - pc[..., 1] * (H * 0.5 / hh)
        else:
            sx = W * 0.5 + self.fpx * pc[..., 0] * invd
            sy = H * 0.5 - self.fpx * pc[..., 1] * invd
        return sx, sy, invd


def cam_35mm(diag_px=2202.0):
    """Foco em pixels para lente 35 mm equivalente (diagonal 43,266 mm)."""
    fov_diag = 2.0 * np.arctan(43.266 / (2.0 * 35.0))
    return (diag_px * 0.5) / np.tan(fov_diag * 0.5)


def mix_pose(a, b, t):
    """Interpola duas poses de câmera (eye/target) com suavização."""
    return (np.asarray(a[0], F32) * (1 - t) + np.asarray(b[0], F32) * t,
            np.asarray(a[1], F32) * (1 - t) + np.asarray(b[1], F32) * t)
