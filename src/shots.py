"""Shot list, camera keyframes and character animation timelines for the 10 s test."""
import numpy as np
from mathutil import (lerp, ease_in_out_cubic, ease_out_cubic, ease_in_cubic,
                      ease_out_elastic, ease_out_back, clamp01, smooth)
import rig

SHOTS = [
    (0.00, 2.00, "S1_hook"),
    (2.00, 4.50, "S2_exchange"),
    (4.50, 6.30, "S3_orbit"),
    (6.30, 7.50, "S4_hero"),
    (7.50, 10.00, "S5_loop"),
]

CAPTIONS = [
    (0.00, 2.00, ["3D REAL FEITO", "SÓ NA CPU"], (0.35, 0.92, 1.0), 1160),
    (2.00, 4.50, ["EXPRESSÕES E CENÁRIO", "DETALHADO NA CPU"], (1.0, 0.62, 0.18), 1215),
    (4.50, 7.50, ["ZERO GPU • ZERO ERRO", "3D EM TEMPO REAL"], (0.55, 0.95, 1.0), 330),
    (7.50, 10.00, ["PRONTO PRO SEU", "ROTEIRO AGORA"], (1.0, 0.80, 0.25), 1305),
]

EASES = dict(linear=lambda u: u, io=ease_in_out_cubic, out=ease_out_cubic,
             ino=ease_in_cubic, elastic=ease_out_elastic, back=ease_out_back,
             smooth=smooth, out2=lambda u: 1 - (1 - u) ** 2)


def sample_keys(keys, t, base):
    keys = sorted(keys, key=lambda k: k[0])
    if t <= keys[0][0]:
        return {**base, **keys[0][1]}
    if t >= keys[-1][0]:
        return {**base, **keys[-1][1]}
    for i in range(len(keys) - 1):
        t0, a, _ = keys[i]
        t1, b, e = keys[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(t1 - t0, 1e-9)
            u = EASES.get(e, ease_in_out_cubic)(u)
            out = dict(base)
            for k in set(a) | set(b) | set(base):
                va = a.get(k, base.get(k, 0.0))
                vb = b.get(k, base.get(k, 0.0))
                out[k] = lerp(va, vb, u)
            return out
    return {**base, **keys[-1][1]}


# ---------------------------------------------------------------------------
# camera
# ---------------------------------------------------------------------------
def camera(t):
    """Returns (eye, target, fov). One cut roughly every 2.5 s (5 shots, 4 cuts)."""
    if t < 2.0:
        u = clamp01(t / 2.0)
        # whip pan (settled in 0.22 s, action already on screen at frame 1) + dolly-in
        whip = ease_out_cubic(clamp01(t / 0.24))
        # follow the leap: the framing lifts a little while he is in the air
        lift = 0.22 * np.clip(np.sin(np.pi * clamp01((t - 0.26) / 0.38)), 0.0, 1.0)
        eye = np.array([lerp(0.92, 0.62, whip), lerp(1.30, 1.16, whip) + lift * 0.85,
                        lerp(-2.38, -2.62, ease_in_out_cubic(u))])
        sway = 0.045 * np.sin(t * 3.1)
        eye = eye + np.array([sway, 0.01 * np.sin(t * 2.3), 0.0])
        target = np.array([lerp(-0.26, -0.50, whip), 1.20 - 0.06 * u + lift, 0.15])
        dolly = 1.0 - 0.16 * np.sin(np.pi * clamp01(u))    # squeeze in mid-shot
        eye = target + (eye - target) * dolly
        return eye, target, 47.0
    if t < 4.5:
        u = (t - 2.0) / 2.5
        eye = np.array([lerp(3.75, 3.20, ease_in_out_cubic(u)),
                        lerp(1.52, 1.40, u),
                        lerp(-2.95, -2.50, ease_in_out_cubic(u))])
        eye += np.array([0.0, 0.02 * np.sin(t * 2.0), 0.0])
        target = np.array([lerp(0.02, -0.12, u), lerp(1.00, 1.06, u), 0.18])
        return eye, target, 50.0
    if t < 6.3:
        u = (t - 4.5) / 1.8
        a = lerp(-0.78, -2.00, ease_in_out_cubic(u))
        rad = lerp(4.85, 4.45, u)
        eye = np.array([np.cos(a) * rad, lerp(0.50, 0.66, u),
                        np.sin(a) * rad * 0.86 + 0.45])
        target = np.array([0.02, lerp(1.34, 1.44, u), 0.15])
        return eye, target, 50.0
    if t < 7.5:
        u = (t - 6.3) / 1.2
        eye = np.array([lerp(-1.98, -1.80, ease_in_out_cubic(u)), 1.46,
                        lerp(-2.05, -1.88, u)])
        target = np.array([-0.56, 1.36, -0.02])
        return eye, target, 40.0
    # closing shot: dolly-in from wide, ending exactly on the frame-0 camera for a
    # seamless loop
    u = clamp01((t - 7.5) / 2.5)
    e0 = np.array([0.10, 1.30, -3.90])
    t0 = np.array([0.04, 1.04, 0.15])
    k = ease_in_out_cubic(clamp01((u - 0.22) / 0.78))
    eye = e0 + (np.array([0.60, 1.10, -2.26]) - e0) * k
    target = t0 + (np.array([-0.48, 1.15, 0.15]) - t0) * k
    return eye, target, lerp(50.0, 47.0, k)


def shot_at(t):
    for (t0, t1, name) in SHOTS:
        if t0 <= t < t1:
            return name
    return SHOTS[-1][2]


# ---------------------------------------------------------------------------
# BLUE stickman: anticipation -> leap at camera -> squash landing -> gestures ->
# orb exchange -> hero pose -> closing wave that matches frame 0 (loop)
# ---------------------------------------------------------------------------
BASE = rig.DEFAULT_POSE
X_BLUE, Z_BLUE = -0.62, 0.15
X_ORANGE, Z_ORANGE = 0.70, 0.15

BLUE_KEYS = [
    (0.00, dict(root_x=X_BLUE, root_z=Z_BLUE, root_yaw=-0.42, squash_sy=0.90, squash_sx=1.08,
                spine_pitch=0.24, head_pitch=-0.10,
                sh_L_pitch=-0.55, sh_R_pitch=-0.55, el_L=0.75, el_R=0.75,
                hip_L_pitch=0.48, hip_R_pitch=0.44, kn_L=0.95, kn_R=0.90,
                head_yaw=0.05, **rig.EXPR_FOCUS), "io"),
    (0.30, dict(root_x=X_BLUE, root_z=Z_BLUE + 0.06, root_yaw=-0.48, squash_sy=0.86, squash_sx=1.10,
                spine_pitch=0.30, head_pitch=-0.16,
                sh_L_pitch=-0.75, sh_R_pitch=-0.70, el_L=0.95, el_R=0.90,
                hip_L_pitch=0.62, hip_R_pitch=0.58, kn_L=1.15, kn_R=1.10, **rig.EXPR_FOCUS), "in"),
    (0.52, dict(root_x=X_BLUE + 0.05, root_z=Z_BLUE - 0.20, root_y=0.46, root_yaw=-0.34,
                squash_sy=1.16, squash_sx=0.92, spine_pitch=-0.10, head_pitch=0.06,
                sh_L_pitch=2.70, sh_R_pitch=2.55, el_L=0.30, el_R=0.38, sh_L_yaw=0.62, sh_R_yaw=0.55,
                hip_L_pitch=0.85, hip_R_pitch=0.70, kn_L=1.45, kn_R=1.30,
                head_yaw=0.0, **rig.EXPR_EXCITED), "out"),
    (0.74, dict(root_x=X_BLUE + 0.08, root_z=Z_BLUE - 0.44, root_y=0.0, root_yaw=-0.30,
                squash_sy=0.78, squash_sx=1.17, spine_pitch=0.34, head_pitch=-0.22,
                sh_L_pitch=1.30, sh_R_pitch=1.40, el_L=0.55, el_R=0.60, sh_L_yaw=0.70, sh_R_yaw=0.62,
                hip_L_pitch=0.70, hip_R_pitch=0.66, kn_L=1.35, kn_R=1.30,
                **rig.EXPR_SHOCK), "out"),
    (0.98, dict(root_x=X_BLUE + 0.06, root_z=Z_BLUE - 0.38, root_y=0.06, root_yaw=-0.32,
                squash_sy=1.06, squash_sx=0.97, spine_pitch=0.02, head_pitch=0.02,
                sh_L_pitch=1.90, sh_R_pitch=2.00, el_L=0.48, el_R=0.52, sh_L_yaw=0.55, sh_R_yaw=0.48,
                hip_L_pitch=0.24, hip_R_pitch=0.20, kn_L=0.55, kn_R=0.50,
                **rig.EXPR_EXCITED), "out"),
    (1.35, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.24, root_y=0.0, root_yaw=-0.40,
                squash_sy=1.0, squash_sx=1.0, spine_pitch=0.06, head_pitch=-0.05,
                sh_L_pitch=0.55, sh_R_pitch=0.62, el_L=0.60, el_R=0.55,
                hip_L_pitch=0.10, hip_R_pitch=0.08, kn_L=0.18, kn_R=0.16,
                head_yaw=0.12, **rig.EXPR_EXCITED), "io"),
    (1.80, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.30, root_y=0.0, root_yaw=-0.36,
                squash_sy=0.97, squash_sx=1.02, spine_pitch=0.10, head_pitch=-0.06,
                sh_L_pitch=0.85, sh_R_pitch=1.10, el_L=0.85, el_R=0.70,
                hip_L_pitch=0.12, hip_R_pitch=0.10, kn_L=0.22, kn_R=0.18,
                head_yaw=0.18, **rig.EXPR_CONFIDENT), "io"),
    # shot 2: turn to the partner, point, then exchange the orb
    (2.35, dict(root_x=X_BLUE + 0.0, root_z=Z_BLUE - 0.25, root_y=0.0, root_yaw=-0.95,
                squash_sy=1.0, squash_sx=1.0, spine_pitch=0.10, spine_yaw=-0.18,
                head_yaw=-0.35, head_pitch=-0.02,
                sh_L_pitch=0.35, sh_R_pitch=1.45, el_L=0.30, el_R=0.15,
                hip_L_pitch=0.06, hip_R_pitch=0.10, kn_L=0.14, kn_R=0.20,
                **rig.EXPR_CONFIDENT), "io"),
    (2.95, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.22, root_yaw=-1.10, root_y=0.0,
                squash_sy=1.02, squash_sx=0.99, spine_pitch=0.04, spine_yaw=-0.10,
                head_yaw=-0.28, head_pitch=-0.08,
                sh_L_pitch=1.75, sh_R_pitch=0.55, el_L=0.22, el_R=0.45,
                hip_L_pitch=0.05, hip_R_pitch=0.12, kn_L=0.12, kn_R=0.22,
                **rig.EXPR_FOCUS), "io"),
    (3.35, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.24, root_yaw=-1.05, root_y=0.0,
                squash_sy=0.97, squash_sx=1.02, spine_pitch=0.12, spine_yaw=-0.06,
                head_yaw=-0.22, head_pitch=-0.10,
                sh_L_pitch=2.25, sh_R_pitch=0.60, el_L=0.30, el_R=0.50,
                hip_L_pitch=0.08, hip_R_pitch=0.10, kn_L=0.18, kn_R=0.20,
                **rig.EXPR_EXCITED), "out"),
    (3.95, dict(root_x=X_BLUE + 0.0, root_z=Z_BLUE - 0.26, root_yaw=-0.85, root_y=0.02,
                squash_sy=1.03, squash_sx=0.98, spine_pitch=0.06, spine_yaw=0.10,
                head_yaw=-0.15, head_pitch=0.0,
                sh_L_pitch=1.05, sh_R_pitch=1.30, el_L=0.85, el_R=0.80,
                hip_L_pitch=0.10, hip_R_pitch=0.06, kn_L=0.20, kn_R=0.14,
                **rig.EXPR_EXCITED), "io"),
    (4.45, dict(root_x=X_BLUE + 0.0, root_z=Z_BLUE - 0.26, root_yaw=-0.35, root_y=0.0,
                squash_sy=1.0, squash_sx=1.0, spine_pitch=0.04, spine_yaw=0.0,
                head_yaw=-0.05, head_pitch=0.02,
                sh_L_pitch=0.9, sh_R_pitch=1.0, el_L=0.7, el_R=0.7,
                hip_L_pitch=0.08, hip_R_pitch=0.08, kn_L=0.18, kn_R=0.18,
                **rig.EXPR_CONFIDENT), "io"),
    # shot 3: heroic pose, chest out, one arm high (brow arched)
    (5.05, dict(root_x=X_BLUE + 0.0, root_z=Z_BLUE - 0.20, root_yaw=0.30, root_y=0.0,
                squash_sy=1.03, squash_sx=0.98, spine_pitch=-0.12, spine_yaw=0.10,
                head_yaw=0.10, head_pitch=-0.02, head_roll=0.05,
                sh_L_pitch=0.55, sh_R_pitch=2.90, el_L=1.00, el_R=0.22, sh_L_yaw=0.34, sh_R_yaw=0.55,
                hip_L_pitch=0.05, hip_R_pitch=0.12, kn_L=0.10, kn_R=0.22,
                **rig.EXPR_HERO), "out"),
    (5.75, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.18, root_yaw=0.42, root_y=0.03,
                squash_sy=1.0, squash_sx=1.0, spine_pitch=-0.06, spine_yaw=0.16,
                head_yaw=0.16, head_pitch=-0.04, head_roll=-0.06,
                sh_L_pitch=0.50, sh_R_pitch=3.00, el_L=1.05, el_R=0.18, sh_L_yaw=0.30, sh_R_yaw=0.62,
                hip_L_pitch=0.04, hip_R_pitch=0.10, kn_L=0.08, kn_R=0.18,
                **rig.EXPR_HERO), "io"),
    (6.25, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.20, root_yaw=0.36, root_y=0.0,
                squash_sy=0.99, squash_sx=1.01, spine_pitch=-0.04, spine_yaw=0.14,
                head_yaw=0.14, head_pitch=-0.02,
                sh_L_pitch=0.52, sh_R_pitch=2.85, el_L=0.98, el_R=0.26, sh_L_yaw=0.32, sh_R_yaw=0.58,
                hip_L_pitch=0.05, hip_R_pitch=0.10, kn_L=0.10, kn_R=0.18,
                **rig.EXPR_HERO), "io"),
    # shot 4: close-up, cheeky confident smile, weight shift, eyebrow arch
    (6.55, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.18, root_yaw=0.50, root_y=0.0,
                squash_sy=1.0, squash_sx=1.0, spine_pitch=0.02, spine_yaw=-0.10,
                head_yaw=-0.06, head_pitch=-0.04, head_roll=0.08,
                sh_L_pitch=0.55, sh_R_pitch=0.20, el_L=0.75, el_R=0.85,
                hip_L_pitch=0.06, hip_R_pitch=0.06, kn_L=0.14, kn_R=0.14,
                **rig.EXPR_CONFIDENT), "out"),
    (7.15, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.18, root_yaw=0.56, root_y=0.02,
                squash_sy=1.02, squash_sx=0.99, spine_pitch=-0.02, spine_yaw=-0.14,
                head_yaw=-0.10, head_pitch=-0.08, head_roll=-0.05,
                sh_L_pitch=0.42, sh_R_pitch=0.12, el_L=0.85, el_R=0.95,
                hip_L_pitch=0.04, hip_R_pitch=0.08, kn_L=0.12, kn_R=0.16,
                **{**rig.EXPR_CONFIDENT, "brow_lift": 0.06}), "io"),
    # shot 5: wave both arms, then coil back into the frame-0 anticipation pose
    (7.85, dict(root_x=X_BLUE + 0.0, root_z=Z_BLUE - 0.16, root_yaw=-0.30, root_y=0.0,
                squash_sy=1.0, squash_sx=1.0, spine_pitch=0.04, spine_yaw=0.0,
                head_yaw=0.04, head_pitch=0.0, head_roll=0.0,
                sh_L_pitch=2.50, sh_R_pitch=2.40, el_L=0.55, el_R=0.60, sh_L_yaw=0.55, sh_R_yaw=-0.50,
                hip_L_pitch=0.06, hip_R_pitch=0.06, kn_L=0.14, kn_R=0.14,
                **rig.EXPR_WAVE), "out"),
    (8.45, dict(root_x=X_BLUE + 0.0, root_z=Z_BLUE - 0.16, root_yaw=-0.36, root_y=0.02,
                squash_sy=1.02, squash_sx=0.99, spine_pitch=0.02,
                head_yaw=-0.08, head_pitch=-0.02, head_roll=0.05,
                sh_L_pitch=2.30, sh_R_pitch=2.58, el_L=0.75, el_R=0.45, sh_L_yaw=0.62, sh_R_yaw=-0.42,
                hip_L_pitch=0.05, hip_R_pitch=0.05, kn_L=0.12, kn_R=0.12,
                **rig.EXPR_WAVE), "io"),
    (9.20, dict(root_x=X_BLUE + 0.02, root_z=Z_BLUE - 0.10, root_yaw=-0.40, root_y=0.0,
                squash_sy=0.99, squash_sx=1.01, spine_pitch=0.06,
                head_yaw=0.0, head_pitch=-0.04, head_roll=0.02,
                sh_L_pitch=1.9, sh_R_pitch=1.95, el_L=0.85, el_R=0.85,
                hip_L_pitch=0.14, hip_R_pitch=0.12, kn_L=0.30, kn_R=0.28,
                **rig.EXPR_EXCITED), "io"),
    # final frames == frame 0 state (seamless loop)
    (10.00, dict(root_x=X_BLUE, root_z=Z_BLUE, root_yaw=-0.42, squash_sy=0.90, squash_sx=1.08,
                 spine_pitch=0.24, head_pitch=-0.10,
                 sh_L_pitch=-0.55, sh_R_pitch=-0.55, el_L=0.75, el_R=0.75,
                 hip_L_pitch=0.48, hip_R_pitch=0.44, kn_L=0.95, kn_R=0.90,
                 head_yaw=0.05, **rig.EXPR_FOCUS), "io"),
]

ORANGE_KEYS = [
    # waits off-stage (right), out of frame during shot 1
    (0.00, dict(root_x=3.55, root_z=1.05, root_yaw=1.45, squash_sy=1.0, squash_sx=1.0,
                spine_pitch=0.05, head_yaw=0.3,
                sh_L_pitch=0.25, sh_R_pitch=0.30, el_L=0.5, el_R=0.5,
                hip_L_pitch=0.05, hip_R_pitch=0.05, kn_L=0.12, kn_R=0.12,
                **rig.EXPR_CONFIDENT), "io"),
    # steps in during shot 2
    (2.00, dict(root_x=3.30, root_z=0.95, root_yaw=1.20, root_y=0.0,
                squash_sy=0.98, squash_sx=1.02, spine_pitch=0.12, head_yaw=0.2,
                sh_L_pitch=0.75, sh_R_pitch=-0.35, el_L=0.55, el_R=0.65,
                hip_L_pitch=0.45, hip_R_pitch=-0.30, kn_L=0.75, kn_R=0.35,
                **rig.EXPR_CONFIDENT), "out"),
    (2.40, dict(root_x=1.55, root_z=0.40, root_yaw=1.15, root_y=0.06,
                squash_sy=1.04, squash_sx=0.98, spine_pitch=0.14, head_yaw=0.1,
                sh_L_pitch=0.85, sh_R_pitch=-0.45, el_L=0.60, el_R=0.70,
                hip_L_pitch=0.55, hip_R_pitch=-0.35, kn_L=0.85, kn_R=0.40,
                **rig.EXPR_CONFIDENT), "io"),
    (2.75, dict(root_x=0.78, root_z=0.24, root_yaw=1.05, root_y=0.0,
                squash_sy=0.96, squash_sx=1.03, spine_pitch=0.08, head_yaw=-0.05,
                sh_L_pitch=0.55, sh_R_pitch=0.35, el_L=0.55, el_R=0.55,
                hip_L_pitch=0.20, hip_R_pitch=-0.10, kn_L=0.35, kn_R=0.25,
                **rig.EXPR_CONFIDENT), "out"),
    # gestures + orb toss
    (3.10, dict(root_x=0.66, root_z=0.20, root_yaw=1.00, root_y=0.02,
                squash_sy=1.02, squash_sx=0.99, spine_pitch=0.02, spine_yaw=0.12,
                head_yaw=-0.12, head_pitch=-0.06,
                sh_L_pitch=1.85, sh_R_pitch=0.55, el_L=0.35, el_R=0.55,
                hip_L_pitch=0.10, hip_R_pitch=0.05, kn_L=0.18, kn_R=0.14,
                **rig.EXPR_EXCITED), "out"),
    (3.60, dict(root_x=0.62, root_z=0.18, root_yaw=1.02, root_y=0.0,
                squash_sy=0.98, squash_sx=1.02, spine_pitch=0.06, spine_yaw=0.05,
                head_yaw=-0.18, head_pitch=0.0,
                sh_L_pitch=1.15, sh_R_pitch=1.35, el_L=0.75, el_R=0.65,
                hip_L_pitch=0.14, hip_R_pitch=0.10, kn_L=0.26, kn_R=0.20,
                **rig.EXPR_EXCITED), "io"),
    (4.20, dict(root_x=0.58, root_z=0.16, root_yaw=1.05, root_y=0.02,
                squash_sy=1.03, squash_sx=0.98, spine_pitch=-0.02, spine_yaw=0.0,
                head_yaw=-0.10, head_pitch=-0.08,
                sh_L_pitch=2.35, sh_R_pitch=2.20, el_L=0.45, el_R=0.50,
                hip_L_pitch=0.08, hip_R_pitch=0.08, kn_L=0.16, kn_R=0.16,
                **rig.EXPR_EXCITED), "out"),
    # shot 3: double celebration jump
    (4.85, dict(root_x=0.52, root_z=0.14, root_yaw=1.20, root_y=0.0,
                squash_sy=0.86, squash_sx=1.10, spine_pitch=0.26,
                sh_L_pitch=-0.45, sh_R_pitch=-0.45, el_L=0.85, el_R=0.85,
                hip_L_pitch=0.55, hip_R_pitch=0.50, kn_L=1.05, kn_R=1.0,
                **rig.EXPR_EXCITED), "in"),
    (5.25, dict(root_x=0.54, root_z=0.14, root_yaw=1.15, root_y=0.72,
                squash_sy=1.14, squash_sx=0.93, spine_pitch=-0.10, head_pitch=0.10,
                sh_L_pitch=2.95, sh_R_pitch=2.90, el_L=0.30, el_R=0.35,
                hip_L_pitch=0.75, hip_R_pitch=0.55, kn_L=1.35, kn_R=1.15,
                **rig.EXPR_EXCITED), "out"),
    (5.55, dict(root_x=0.56, root_z=0.14, root_yaw=1.10, root_y=0.0,
                squash_sy=0.80, squash_sx=1.16, spine_pitch=0.30,
                sh_L_pitch=1.55, sh_R_pitch=1.65, el_L=0.55, el_R=0.60,
                hip_L_pitch=0.70, hip_R_pitch=0.62, kn_L=1.30, kn_R=1.25,
                **rig.EXPR_SHOCK), "out"),
    (5.85, dict(root_x=0.56, root_z=0.14, root_yaw=1.12, root_y=0.58,
                squash_sy=1.10, squash_sx=0.95, spine_pitch=-0.06,
                sh_L_pitch=2.85, sh_R_pitch=2.75, el_L=0.35, el_R=0.40,
                hip_L_pitch=0.65, hip_R_pitch=0.45, kn_L=1.20, kn_R=1.0,
                **rig.EXPR_EXCITED), "io"),
    (6.15, dict(root_x=0.58, root_z=0.16, root_yaw=1.10, root_y=0.0,
                squash_sy=0.88, squash_sx=1.10, spine_pitch=0.22,
                sh_L_pitch=1.25, sh_R_pitch=1.35, el_L=0.65, el_R=0.70,
                hip_L_pitch=0.55, hip_R_pitch=0.50, kn_L=1.05, kn_R=1.0,
                **rig.EXPR_EXCITED), "out"),
    # shot 4/5: lands, claps once, then waves
    (6.70, dict(root_x=0.58, root_z=0.16, root_yaw=1.25, root_y=0.0,
                squash_sy=1.02, squash_sx=0.99, spine_pitch=0.04,
                sh_L_pitch=1.05, sh_R_pitch=1.15, el_L=0.85, el_R=0.90,
                hip_L_pitch=0.12, hip_R_pitch=0.10, kn_L=0.24, kn_R=0.20,
                **rig.EXPR_CONFIDENT), "io"),
    (7.60, dict(root_x=0.50, root_z=0.16, root_yaw=0.62, root_y=0.0,
                squash_sy=1.0, squash_sx=1.0, spine_pitch=0.02, head_yaw=-0.1,
                sh_L_pitch=2.40, sh_R_pitch=2.50, el_L=0.55, el_R=0.50, sh_L_yaw=0.55, sh_R_yaw=-0.50,
                hip_L_pitch=0.08, hip_R_pitch=0.08, kn_L=0.16, kn_R=0.16,
                **rig.EXPR_WAVE), "out"),
    (8.30, dict(root_x=0.52, root_z=0.14, root_yaw=0.55, root_y=0.03,
                squash_sy=1.02, squash_sx=0.99, spine_pitch=0.0, head_yaw=0.06,
                sh_L_pitch=2.65, sh_R_pitch=2.25, el_L=0.40, el_R=0.70, sh_L_yaw=0.60, sh_R_yaw=-0.40,
                hip_L_pitch=0.06, hip_R_pitch=0.06, kn_L=0.14, kn_R=0.14,
                **rig.EXPR_WAVE), "io"),
    (9.10, dict(root_x=0.52, root_z=0.14, root_yaw=0.60, root_y=0.0,
                squash_sy=0.98, squash_sx=1.02, spine_pitch=0.10, head_yaw=-0.04,
                sh_L_pitch=0.95, sh_R_pitch=1.05, el_L=0.75, el_R=0.75,
                hip_L_pitch=0.22, hip_R_pitch=0.18, kn_L=0.40, kn_R=0.34,
                **rig.EXPR_CONFIDENT), "io"),
    (10.00, dict(root_x=3.55, root_z=1.05, root_yaw=1.45, squash_sy=1.0, squash_sx=1.0,
                 spine_pitch=0.05, head_yaw=0.3,
                 sh_L_pitch=0.25, sh_R_pitch=0.30, el_L=0.5, el_R=0.5,
                 hip_L_pitch=0.05, hip_R_pitch=0.05, kn_L=0.12, kn_R=0.12,
                 **rig.EXPR_CONFIDENT), "smooth"),
]


def blue_pose(t):
    return sample_keys(BLUE_KEYS, t, BASE)


def orange_pose(t):
    return sample_keys(ORANGE_KEYS, t, BASE)


# ---------------------------------------------------------------------------
# energy orb path: handed from orange to blue and back
# ---------------------------------------------------------------------------
def orb_state(t):
    """Returns (position, energy) or None when the orb is not on stage."""
    if t < 2.85 or t > 4.55:
        return None
    blue_hand = np.array([-0.26, 1.62, -0.28])
    orange_hand = np.array([0.30, 1.55, 0.04])
    if t < 3.05:                      # in orange's hand, winding up
        u = (t - 2.85) / 0.20
        return orange_hand + np.array([0, 0.06 * u, 0]), 1.0
    if t < 3.45:                      # travelling to blue (arc)
        u = (t - 3.05) / 0.40
        p = orange_hand + (blue_hand - orange_hand) * u
        p = p + np.array([0, 0.55 * np.sin(np.pi * u), -0.05 * np.sin(np.pi * u)])
        return p, 1.0 + 0.6 * np.sin(np.pi * u)
    if t < 3.85:                      # back to orange
        u = (t - 3.45) / 0.40
        p = blue_hand + (orange_hand - blue_hand) * u
        p = p + np.array([0, 0.45 * np.sin(np.pi * u), 0])
        return p, 1.0 + 0.5 * np.sin(np.pi * u)
    u = (t - 3.85) / 0.70
    p = orange_hand + np.array([0.0, 0.14 * np.sin(np.pi * 2 * u) + 0.10 * u, 0.0])
    return p, 1.0 + 0.3 * np.sin(6 * u)
