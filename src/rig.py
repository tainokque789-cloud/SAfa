"""3D stickman rig: articulated skeleton, beveled volumes, expressive face, squash/stretch.

Local space: y up, character faces -Z, feet at y=0. Poses are plain float dicts so they
can be keyframed and eased. `build()` returns a single merged world-space Mesh.
"""
import numpy as np
from mathutil import (translate, rot_x, rot_y, rot_z, scale, compose, euler, apply,
                      normal_matrix, lerp, ease_in_out_cubic, clamp01, rv)
from mesh import (Mesh, merge, sphere, capsule, box, cylinder, torus, disc_path)

# ---------------------------------------------------------------- proportions
PELVIS_Y = 0.86
HIP_X = 0.095
CHEST_Y = 1.27
NECK_Y = 1.325
HEAD_Y = 1.525
HEAD_R = 0.165
SHOULDER_X = 0.185
SHOULDER_Y = 1.275
UPPER_ARM = 0.30
FOREARM = 0.27
HAND = 0.095
THIGH = 0.385
SHIN = 0.365
ANKLE_Y = 0.052
R_UPPER = 0.052
R_FORE = 0.045
R_THIGH = 0.070
R_SHIN = 0.058

DEFAULT_POSE = dict(
    root_x=0.0, root_y=0.0, root_z=0.0, root_yaw=0.0,
    squash_sy=1.0, squash_sx=1.0,
    spine_pitch=0.0, spine_yaw=0.0, spine_roll=0.0,
    head_pitch=0.0, head_yaw=0.0, head_roll=0.0,
    sh_L_pitch=0.12, sh_L_yaw=0.22, sh_L_roll=0.0,
    sh_R_pitch=0.12, sh_R_yaw=-0.22, sh_R_roll=0.0,
    el_L=0.35, el_R=0.35,
    wr_L=0.0, wr_R=0.0,
    hip_L_pitch=0.0, hip_L_yaw=-0.06, hip_L_roll=0.0,
    hip_R_pitch=0.0, hip_R_yaw=0.06, hip_R_roll=0.0,
    kn_L=0.05, kn_R=0.05,
    an_L=0.0, an_R=0.0,
    eye_open=1.0, eye_wide=0.0,
    brow_lift=0.0, brow_ang_L=0.0, brow_ang_R=0.0,
    mouth_open=0.0, mouth_width=1.0, mouth_smile=0.35,
)

EXPR_NEUTRAL = dict(eye_open=1.0, eye_wide=0.0, brow_lift=0.0, brow_ang_L=0.0,
                    brow_ang_R=0.0, mouth_open=0.0, mouth_width=1.0, mouth_smile=0.3)
EXPR_SHOCK = dict(eye_open=1.45, eye_wide=1.0, brow_lift=0.08, brow_ang_L=-0.34,
                  brow_ang_R=0.34, mouth_open=1.0, mouth_width=0.9, mouth_smile=-0.1)
EXPR_EXCITED = dict(eye_open=1.2, eye_wide=0.7, brow_lift=0.06, brow_ang_L=-0.2,
                    brow_ang_R=0.2, mouth_open=0.65, mouth_width=1.25, mouth_smile=0.8)
EXPR_CONFIDENT = dict(eye_open=0.82, eye_wide=0.0, brow_lift=0.035, brow_ang_L=-0.3,
                      brow_ang_R=0.06, mouth_open=0.0, mouth_width=1.15, mouth_smile=0.95)
EXPR_FOCUS = dict(eye_open=0.7, eye_wide=0.0, brow_lift=-0.02, brow_ang_L=0.28,
                  brow_ang_R=-0.22, mouth_open=0.05, mouth_width=0.95, mouth_smile=0.1)
EXPR_HERO = dict(eye_open=0.95, eye_wide=0.1, brow_lift=0.05, brow_ang_L=-0.42,
                 brow_ang_R=0.1, mouth_open=0.05, mouth_width=1.2, mouth_smile=1.0)
EXPR_WAVE = dict(eye_open=1.05, eye_wide=0.3, brow_lift=0.05, brow_ang_L=-0.1,
                 brow_ang_R=0.1, mouth_open=0.35, mouth_width=1.1, mouth_smile=0.85)

PALETTES = {
    "blue": dict(body=(0.035, 0.14, 0.72), rough=0.30, metal=0.12,
                 trim=(0.10, 0.55, 1.0), eye=(1.0, 1.0, 1.0),
                 pupil=(0.02, 0.03, 0.06), brow=(0.01, 0.03, 0.18),
                 mouth=(0.09, 0.01, 0.03), glow=(0.25, 0.65, 1.0)),
    "orange": dict(body=(0.80, 0.20, 0.015), rough=0.34, metal=0.08,
                   trim=(1.0, 0.62, 0.12), eye=(1.0, 1.0, 1.0),
                   pupil=(0.05, 0.02, 0.02), brow=(0.22, 0.06, 0.01),
                   mouth=(0.10, 0.02, 0.02), glow=(1.0, 0.65, 0.2)),
}


def _limb_dir(pitch, yaw, roll=0.0):
    """Direction pointing 'down' rotated by pitch (forward/back), yaw (spread), roll."""
    d = np.array([0.0, -1.0, 0.0])
    d = rv(rot_x(pitch), d)      # sagittal swing: 0=down, pi/2=forward, pi=up
    d = rv(rot_z(yaw), d)        # lateral spread (mirrored per side)
    d = rv(rot_y(roll), d)
    return d / np.linalg.norm(d)


def _brow(side, pose, pal):
    """Eyebrow: slightly arched capsule; ang>0 lifts the inner tip (determined),
    ang<0 lifts the outer tip (surprised / heroic arch)."""
    cy = HEAD_Y + 0.072 + pose["brow_lift"]
    ang = pose["brow_ang_L"] if side > 0 else pose["brow_ang_R"]
    inner = np.array([side * 0.024, cy + ang * 0.052, -0.148])
    outer = np.array([side * 0.100, cy - ang * 0.046, -0.136])
    mid = (inner + outer) / 2 + np.array([0, 0.011, -0.004])
    m = disc_path([inner, mid, outer], 0.0125, seg=6)
    m.paint(albedo=pal["brow"], rough=0.40, metal=0.0, emi=pal["glow"], emi_strength=0.03)
    return m


def _face(pose, pal):
    parts = []
    open_amt = clamp01(pose["mouth_open"])
    # eyes: white sclera + pupil + specular highlight
    for side in (-1, 1):
        ex = side * 0.062
        ey = HEAD_Y + 0.018
        ez = -0.118
        ey_scale = pose["eye_open"]
        ew = 1.0 + 0.22 * pose["eye_wide"]
        eye = sphere(0.041, 18, 12)
        eye.transform(compose(t=(ex, ey, ez), s=(ew, ey_scale, 1.0)))
        eye.paint(albedo=pal["eye"], rough=0.22, metal=0.0, emi=(1, 1, 1), emi_strength=0.10)
        parts.append(eye)
        pupil = sphere(0.0205, 14, 10)
        pupil.transform(compose(t=(ex + side * 0.004, ey - 0.004, ez - 0.028),
                                s=(1.0, 1.05 * ey_scale, 0.6)))
        pupil.paint(albedo=pal["pupil"], rough=0.12, metal=0.1)
        parts.append(pupil)
        spec = sphere(0.009, 10, 8)
        spec.transform(translate(ex + side * 0.01, ey + 0.014 * ey_scale, ez - 0.043))
        spec.paint(albedo=(1, 1, 1), rough=0.05, emi=(1, 1, 1), emi_strength=2.6)
        parts.append(spec)
        parts.append(_brow(side, pose, pal))

    # mouth: two shapes blended by openness (closed arc vs open ellipsoid)
    width = pose["mouth_width"]
    smile = pose["mouth_smile"]
    if open_amt < 0.22:
        pts = []
        for k in range(9):
            u = k / 8
            x = (u - 0.5) * 0.105 * width
            y = HEAD_Y - 0.088 + (x * x) * (0.9 * smile) * 4.0 - 0.004
            z = -0.146 + abs(x) * 0.10
            pts.append(np.array([x, y, z]))
        mouth = disc_path(pts, 0.0125, seg=6)
        mouth.paint(albedo=pal["mouth"], rough=0.30, metal=0.0)
        parts.append(mouth)
    else:
        mx = 0.052 * width
        my = 0.020 + 0.062 * open_amt
        mouth = sphere(1.0, 20, 14)
        mouth.transform(compose(t=(0, HEAD_Y - 0.082 - my * 0.35 + smile * 0.012, -0.128),
                                s=(mx, my, 0.050)))
        mouth.paint(albedo=pal["mouth"], rough=0.26, metal=0.0)
        parts.append(mouth)
        # tongue hint
        if open_amt > 0.45:
            tg = sphere(0.028, 14, 10)
            tg.transform(compose(t=(0, HEAD_Y - 0.095 - my * 0.45, -0.135),
                                 s=(1.25 * width, 0.55, 0.5)))
            tg.paint(albedo=(0.55, 0.10, 0.14), rough=0.35)
            parts.append(tg)
    return parts


def build(pose, palette="blue", with_face=True, detail=1.0):
    """Forward-kinematics stickman in world space (feet on y=0 before squash)."""
    pal = PALETTES[palette]
    seg = 18 if detail >= 1 else 12
    parts = []

    def body(m):
        m.paint(albedo=pal["body"], rough=pal["rough"], metal=pal["metal"])
        return m

    # joints in local space -------------------------------------------------
    pelvis = np.array([0.0, PELVIS_Y, 0.0])
    spine_rot = euler(pose["spine_pitch"], 0.0, pose["spine_roll"])
    chest = pelvis + rv(spine_rot, np.array([0.0, CHEST_Y - PELVIS_Y, 0.0]))
    neck = pelvis + rv(spine_rot, np.array([0.0, NECK_Y - PELVIS_Y, 0.0]))
    head_c = pelvis + rv(spine_rot, np.array([0.0, HEAD_Y - PELVIS_Y, 0.0]))
    head_rot = euler(pose["head_pitch"], pose["head_yaw"], pose["head_roll"])
    sh = {
        -1: chest + rv(spine_rot, np.array([-SHOULDER_X, SHOULDER_Y - CHEST_Y, 0.0])),
        1: chest + rv(spine_rot, np.array([SHOULDER_X, SHOULDER_Y - CHEST_Y, 0.0])),
    }
    hip = {
        -1: pelvis + rv(spine_rot, np.array([-HIP_X, 0.0, 0.0])),
        1: pelvis + rv(spine_rot, np.array([HIP_X, 0.0, 0.0])),
    }

    # torso: pelvis -> chest capsule + shoulder bar + hip bar
    torso = capsule(pelvis + np.array([0, -0.02, 0]), chest, R_UPPER * 1.55, seg=seg, rings=5)
    mid = (pelvis + chest) / 2.0
    torso.transform(translate(*mid) @ scale(1.45, 1.0, 1.05) @ translate(*(-mid)))
    parts.append(body(torso))
    hips_bar = capsule(hip[-1], hip[1], R_UPPER * 1.05, seg=seg, rings=4)
    hips_bar.transform(translate(*pelvis) @ scale(1.15, 1.0, 1.2) @ translate(*(-pelvis)))
    parts.append(body(hips_bar))
    parts.append(body(capsule(sh[-1] + rv(spine_rot, np.array([0.02, 0, 0])),
                              sh[1] + rv(spine_rot, np.array([-0.02, 0, 0])),
                              R_UPPER * 1.0, seg=seg, rings=4)))
    # chest plate / trim (glowing chest core)
    core = sphere(0.052, 16, 12)
    core.transform(translate(*(chest + rv(spine_rot, np.array([0.0, 0.025, -0.075])))))
    core.paint(albedo=pal["trim"], rough=0.2, metal=0.2, emi=pal["glow"], emi_strength=1.4)
    parts.append(core)

    # neck + head
    parts.append(body(capsule(chest + rv(spine_rot, np.array([0, 0.01, 0])), neck,
                              R_UPPER * 0.75, seg=seg, rings=3)))
    head = sphere(HEAD_R, seg + 6, seg + 2, exponent=0.92, y_scale=1.06)
    head.transform(compose(t=tuple(head_c), r=(pose["head_pitch"], pose["head_yaw"],
                                               pose["head_roll"])))
    parts.append(body(head))

    # arms
    for side in (-1, 1):
        pitch = pose["sh_L_pitch"] if side < 0 else pose["sh_R_pitch"]
        yaw = pose["sh_L_yaw"] if side < 0 else pose["sh_R_yaw"]
        roll = pose["sh_L_roll"] if side < 0 else pose["sh_R_roll"]
        el = pose["el_L"] if side < 0 else pose["el_R"]
        wr = pose["wr_L"] if side < 0 else pose["wr_R"]
        yaw = yaw * side          # pose yaw = outward spread (positive = away from body)
        upper_dir = _limb_dir(pitch, yaw, roll)
        elbow = sh[side] + upper_dir * UPPER_ARM
        fore_dir = _limb_dir(pitch + el, yaw, roll)
        wrist = elbow + fore_dir * FOREARM
        hand_end = wrist + fore_dir * HAND
        parts.append(body(capsule(sh[side], elbow, R_UPPER, seg=seg, rings=4)))
        parts.append(body(capsule(elbow, wrist, R_FORE, seg=seg, rings=4)))
        j = sphere(R_UPPER * 1.25, 14, 10); j.transform(translate(*sh[side]))
        parts.append(body(j))
        j = sphere(R_FORE * 1.3, 14, 10); j.transform(translate(*elbow))
        parts.append(body(j))
        j = sphere(R_FORE * 1.15, 14, 10); j.transform(translate(*wrist))
        parts.append(body(j))
        # hand: flattened volume + thumb
        hd = sphere(0.062, 14, 10)
        hand_m = compose(t=tuple(wrist + fore_dir * (HAND * 0.55)),
                         s=(1.0, 1.25, 0.55))
        hd.transform(hand_m)
        parts.append(body(hd))
        thumb = capsule(wrist + fore_dir * 0.02 + np.array([side * 0.03, 0, 0]),
                        wrist + fore_dir * 0.055 + np.array([side * 0.055, 0.01, 0]),
                        0.019, seg=8, rings=3)
        parts.append(body(thumb))

    # legs
    for side in (-1, 1):
        pitch = pose["hip_L_pitch"] if side < 0 else pose["hip_R_pitch"]
        yaw = pose["hip_L_yaw"] if side < 0 else pose["hip_R_yaw"]
        kn = pose["kn_L"] if side < 0 else pose["kn_R"]
        an = pose["an_L"] if side < 0 else pose["an_R"]
        yaw = yaw * side
        d1 = _limb_dir(pitch, yaw)
        knee = hip[side] + d1 * THIGH
        d2 = _limb_dir(pitch - kn, yaw)
        ankle = knee + d2 * SHIN
        ankle = np.array([ankle[0], max(ankle[1], 0.055), ankle[2]])
        parts.append(body(capsule(hip[side], knee, R_THIGH, seg=seg, rings=4)))
        parts.append(body(capsule(knee, ankle, R_SHIN, seg=seg, rings=4)))
        j = sphere(R_SHIN * 1.25, 14, 10); j.transform(translate(*knee))
        parts.append(body(j))
        j = sphere(R_SHIN * 1.1, 14, 10); j.transform(translate(*ankle))
        parts.append(body(j))
        # foot: beveled slab + toe roll
        foot = box((0.115, 0.075, 0.235), bevel=0.3, seg=3)
        foot.transform(compose(t=(ankle[0], 0.038, ankle[2] - 0.055),
                               r=(an + 0.0, 0.0, 0.0)))
        parts.append(body(foot))

    mesh = merge(parts)

    if with_face:
        face = merge(_face(pose, pal))
        # face plates: rotate about the HEAD CENTRE, then move to the head position
        face.transform(translate(*head_c)
                       @ euler(pose["head_pitch"], pose["head_yaw"], pose["head_roll"])
                       @ translate(0.0, -HEAD_Y, 0.0))
        mesh = merge([mesh, face])

    # root placement + squash/stretch around the ground pivot
    sy = pose["squash_sy"]
    sx = pose["squash_sx"]
    root = compose(t=(pose["root_x"], pose["root_y"], pose["root_z"]),
                   r=(0.0, pose["root_yaw"], 0.0))
    squash = np.diag([sx, sy, sx, 1.0]).astype(np.float64)
    mesh.transform(root @ squash)
    return mesh
