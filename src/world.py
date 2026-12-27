"""Neon night plaza: 3 depth layers (foreground props / mid stage / architectural backdrop),
modular reflective floor, >= 12 distinct 3D object types, animated props and dust."""
import numpy as np
from mathutil import (translate, rot_x, rot_y, rot_z, scale, compose, rv, lerp, clamp01,
                      ease_in_out_cubic)
from mesh import (Mesh, merge, sphere, capsule, box, cylinder, torus, plane, quad, disc_path)

CYAN = (0.10, 0.80, 1.00)
MAGENTA = (1.00, 0.18, 0.62)
VIOLET = (0.55, 0.30, 1.00)
AMBER = (1.00, 0.66, 0.22)
MINT = (0.25, 1.00, 0.72)


def _rng(seed):
    return np.random.default_rng(seed)


def rotate_point(p, yaw):
    c, s_ = np.cos(yaw), np.sin(yaw)
    x, y, z = p
    return np.array([c * x + s_ * z, y, -s_ * x + c * z])


# ---------------------------------------------------------------------------
# static set (built once)
# ---------------------------------------------------------------------------
def build_static():
    """Returns dict with pre-merged meshes: floor (alpha), reflection backdrop,
    opaque scenery, additive glow, plus the list of neon meshes for pulsing."""
    rng = _rng(20)
    opaque, alpha, glow = [], [], []

    # --- modular floor: tiles with per-tile gloss variation + seam base
    tiles = []
    n = 20
    size = 1.0
    gap = 0.055
    for i in range(-n // 2, n // 2):
        for j in range(-n // 2, n // 2):
            cx = (i + 0.5) * size
            cz = (j + 0.5) * size
            t = plane(size - gap, size - gap, 1, 1)
            t.shift(cx, 0.0, cz)
            gloss = 0.05 + 0.22 * rng.random()
            base = 0.055 + 0.05 * rng.random()
            tint = np.array([base * 0.85, base * 0.95, base * 1.35])
            if rng.random() < 0.10:      # wet patch -> mirror-like
                gloss = 0.02
                tint = tint * 1.15
            t.paint(albedo=tuple(tint), rough=gloss, metal=0.55)
            tiles.append(t)
    floor_tiles = merge(tiles)
    base_floor = plane(n * size, n * size, 1, 1)
    base_floor.shift(0, -0.035, 0)
    base_floor.paint(albedo=(0.012, 0.014, 0.022), rough=0.5, metal=0.2)
    alpha.append(base_floor)
    alpha.append(floor_tiles)

    # --- reflection backdrop (drawn first, under the semi-transparent tiles)
    refl_base = plane(n * size, n * size, 1, 1)
    refl_base.shift(0, -0.08, 0)
    refl_base.paint(albedo=(0.02, 0.03, 0.05), rough=0.6, metal=0.1)

    # --- pillars with neon rings (mid layer)
    pillar_parts = []
    for k in range(6):
        a = k * np.pi / 3 + 0.22
        x, z = np.cos(a) * 6.4, np.sin(a) * 6.4 + 0.6
        h = 5.4
        p = cylinder((x, 0, z), (x, h, z), 0.26, 0.22, seg=18)
        p.paint(albedo=(0.055, 0.06, 0.075), rough=0.28, metal=0.85)
        pillar_parts.append(p)
        cap = cylinder((x, h, z), (x, h + 0.12, z), 0.30, 0.28, seg=18)
        cap.paint(albedo=(0.08, 0.09, 0.11), rough=0.35, metal=0.9)
        pillar_parts.append(cap)
        for ry in (1.1, 2.9, 4.55):
            ring = torus(0.285, 0.035, seg=24, sides=8)
            ring.transform(translate(x, ry, z))
            ring.paint(emi=CYAN if k % 2 == 0 else MAGENTA, emi_strength=3.4,
                       albedo=(0.2, 0.4, 0.5), rough=0.3)
            pillar_parts.append(ring)
        glow_disc = sphere(0.09, 12, 8)
        glow_disc.transform(translate(x, h + 0.16, z))
        glow_disc.paint(emi=CYAN, emi_strength=6.0, albedo=(0.3, 0.6, 0.7))
        pillar_parts.append(glow_disc)
    opaque.append(merge(pillar_parts))

    # --- architectural backdrop: building slabs with lit window grids
    bpos = [(-6.2, 4.6, 13.0, 5.6, 9.2, 2.4),
            (2.6, 5.6, 15.5, 6.8, 11.2, 2.6),
            (8.2, 3.2, 11.0, 4.2, 6.4, 2.2),
            (-1.6, 2.4, 9.6, 3.2, 4.8, 1.8),
            (5.9, 2.2, 9.4, 2.6, 4.2, 1.6),
            (-9.0, 2.6, 7.4, 3.0, 5.2, 1.8)]
    bparts, windows = [], []
    for (x, y, z, w, h, d) in bpos:
        b = box((w, h, d), bevel=0.05, seg=5)
        b.transform(translate(x, y, z))
        b.paint(albedo=(0.018, 0.021, 0.030), rough=0.82, metal=0.10)
        bparts.append(b)
        # window grid on the face pointing at the stage (-z)
        cols = int(w / 0.55)
        rows = int(h / 0.72)
        for c in range(cols):
            for r in range(rows):
                if rng.random() < 0.42:
                    continue
                wx = x - w / 2 + 0.34 + c * 0.55
                wy = y - h / 2 + 0.42 + r * 0.72
                wz = z - d / 2 - 0.02
                q = quad(0.26, 0.40, facing=(0, 0, -1))
                q.transform(translate(wx, wy, wz))
                col = CYAN if rng.random() < 0.62 else AMBER
                strength = 0.75 + 1.05 * rng.random()
                q.paint(albedo=(0.05, 0.06, 0.08), rough=0.3, metal=0.0,
                        emi=col, emi_strength=strength)
                windows.append(q)
    opaque.append(merge(bparts))
    glow.append(merge(windows))

    # --- surrounding tower ring so every camera azimuth has architecture
    ring_parts, ring_windows = [], []
    towers = [(-13.5, 5.0, -2.0, 5.0, 10.0, 4.0), (11.8, 4.2, -4.5, 4.4, 8.4, 3.6),
              (-11.0, 3.4, 8.0, 4.0, 6.8, 3.2), (13.0, 5.6, 4.0, 4.8, 11.2, 4.2),
              (-3.0, 4.0, -13.0, 6.0, 8.0, 4.0), (4.5, 3.0, -11.5, 4.0, 6.0, 3.0),
              (0.5, 5.5, 17.5, 7.5, 11.0, 4.5), (-8.5, 3.0, -9.5, 3.6, 6.0, 3.0),
              (8.5, 2.6, -9.0, 3.2, 5.2, 2.8)]
    for (x, y, z, w, h, d) in towers:
        yaw = np.arctan2(-x, -z)
        b = box((w, h, d), bevel=0.04, seg=5)
        b.transform(compose(t=(x, y, z), r=(0.0, yaw, 0.0)))
        b.paint(albedo=(0.016, 0.019, 0.028), rough=0.82, metal=0.10)
        ring_parts.append(b)
        # a few lit windows per tower, facing the plaza
        for k in range(14):
            if rng.random() < 0.35:
                continue
            lx = (rng.random() - 0.5) * w * 0.8
            ly = y + (rng.random() - 0.5) * h * 0.75
            loc = np.array([lx, ly, -d / 2 - 0.02])
            rot = rot_y(yaw)
            wp = rotate_point(loc, yaw) + np.array([x, 0.0, z])
            q = quad(0.30, 0.44, facing=(0, 0, -1))
            q.transform(compose(t=tuple(wp), r=(0.0, yaw, 0.0)))
            col = CYAN if rng.random() < 0.55 else (AMBER if rng.random() < 0.6 else MAGENTA)
            q.paint(albedo=(0.04, 0.05, 0.07), rough=0.3, emi=col,
                    emi_strength=0.70 + 0.95 * rng.random())
            ring_windows.append(q)
    opaque.append(merge(ring_parts))
    glow.append(merge(ring_windows))

    # --- neon signage tubes (back layer)
    tubes = []
    for k, (x0, x1, y, z, col, r) in enumerate([
            (-7.5, 7.5, 4.30, 9.0, CYAN, 0.035),
            (-6.0, 6.0, 3.55, 8.2, MAGENTA, 0.030),
            (-8.5, -2.0, 5.05, 10.5, VIOLET, 0.028),
            (1.5, 8.0, 5.35, 11.0, MINT, 0.026),
            (-4.0, 4.5, 2.35, 7.4, AMBER, 0.024)]):
        t = capsule((x0, y, z), (x1, y, z), r, seg=10, rings=3)
        t.paint(emi=col, emi_strength=4.2, albedo=(0.15, 0.15, 0.18), rough=0.3)
        tubes.append(t)
    # vertical neon bars on the backdrop
    for (bx, bz, h, col) in [(-4.2, 11.8, 6.5, MAGENTA), (4.9, 14.2, 8.0, CYAN),
                             (7.6, 9.9, 4.8, VIOLET), (-0.4, 8.7, 3.6, MINT)]:
        t = capsule((bx, 0.2, bz), (bx, h, bz), 0.035, seg=8, rings=3)
        t.paint(emi=col, emi_strength=3.6, albedo=(0.12, 0.12, 0.15), rough=0.3)
        tubes.append(t)
    glow.append(merge(tubes))

    # --- lamp posts (foreground layer)
    lamps = []
    for (lx, lz, h) in [(-4.4, -1.2, 3.5), (4.3, -2.0, 3.3)]:
        pole = cylinder((lx, 0, lz), (lx, h, lz), 0.075, 0.055, seg=12)
        pole.paint(albedo=(0.07, 0.075, 0.09), rough=0.35, metal=0.85)
        lamps.append(pole)
        arm = capsule((lx, h - 0.1, lz), (lx + (0.45 if lx > 0 else -0.45), h - 0.02, lz + 0.25),
                      0.05, seg=10, rings=3)
        arm.paint(albedo=(0.07, 0.075, 0.09), rough=0.35, metal=0.85)
        lamps.append(arm)
        bulb = sphere(0.15, 16, 12)
        bulb.transform(translate(lx + (0.55 if lx > 0 else -0.55), h - 0.06, lz + 0.32))
        bulb.paint(albedo=(1.0, 0.9, 0.7), rough=0.1, emi=AMBER, emi_strength=6.5)
        lamps.append(bulb)
        shade = cylinder((lx + (0.55 if lx > 0 else -0.55), h + 0.03, lz + 0.32),
                         (lx + (0.55 if lx > 0 else -0.55), h + 0.18, lz + 0.32),
                         0.19, 0.06, seg=14)
        shade.paint(albedo=(0.06, 0.065, 0.08), rough=0.4, metal=0.8)
        lamps.append(shade)
    opaque.append(merge(lamps))

    # --- stage crates with neon trim
    crates = []
    for (cx, cz, s, rot, col) in [(-2.7, 1.9, 0.85, 0.3, CYAN),
                                  (-2.05, 2.55, 0.62, -0.5, MAGENTA),
                                  (2.95, 1.35, 0.95, 0.15, VIOLET),
                                  (2.15, 2.35, 0.55, 0.7, AMBER)]:
        c = box((s, s, s), bevel=0.10, seg=3)
        c.transform(compose(t=(cx, s / 2, cz), r=(0, rot, 0)))
        c.paint(albedo=(0.06, 0.065, 0.08), rough=0.35, metal=0.4)
        crates.append(c)
        edge = box((s * 1.01, 0.035, s * 1.01), bevel=0.2, seg=2)
        edge.transform(compose(t=(cx, s * 0.62, cz), r=(0, rot, 0)))
        edge.paint(emi=col, emi_strength=2.6, albedo=(0.1, 0.1, 0.12), rough=0.3)
        crates.append(edge)
    opaque.append(merge(crates))

    # --- holographic info panel (rotating grid, mid layer)
    holo_parts = []
    hx, hy, hz = 3.1, 2.05, 4.6
    frame = []
    for (a, b) in [((-0.85, -0.55), (0.85, -0.55)), ((0.85, -0.55), (0.85, 0.55)),
                   ((0.85, 0.55), (-0.85, 0.55)), ((-0.85, 0.55), (-0.85, -0.55))]:
        frame.append((np.array([a[0], a[1], 0.0]), np.array([b[0], b[1], 0.0])))
    for a, b in frame:
        seg = capsule(a, b, 0.012, seg=6, rings=2)
        seg.paint(emi=CYAN, emi_strength=3.8, albedo=(0.2, 0.4, 0.5), rough=0.2)
        holo_parts.append(seg)
    for r in range(4):
        y = -0.40 + r * 0.27
        seg = capsule((np.array([-0.72, y, 0.0])), (np.array([0.72, y, 0.0])), 0.007,
                      seg=6, rings=2)
        seg.paint(emi=CYAN, emi_strength=1.9, albedo=(0.2, 0.4, 0.5), rough=0.2)
        holo_parts.append(seg)
    for c in range(5):
        x = -0.62 + c * 0.31
        seg = capsule((np.array([x, -0.5, 0.0])), (np.array([x, 0.5, 0.0])), 0.005,
                      seg=6, rings=2)
        seg.paint(emi=CYAN, emi_strength=1.4, albedo=(0.2, 0.4, 0.5), rough=0.2)
        holo_parts.append(seg)
    holo = merge(holo_parts)
    holo.transform(compose(t=(hx, hy, hz), r=(0, -0.5, 0)))

    # --- railing + bench (foreground layer)
    fore = [holo]
    rail_parts = []
    for k in range(4):
        px = -5.6 + k * 0.9
        post = cylinder((px, 0, 2.9), (px, 1.0, 2.9), 0.035, 0.032, seg=10)
        post.paint(albedo=(0.09, 0.095, 0.115), rough=0.3, metal=0.9)
        rail_parts.append(post)
    bar = capsule((-5.7, 1.0, 2.9), (-2.9, 1.0, 2.9), 0.04, seg=10, rings=3)
    bar.paint(albedo=(0.09, 0.095, 0.115), rough=0.3, metal=0.9)
    rail_parts.append(bar)
    bench_top = box((1.7, 0.12, 0.55), bevel=0.25, seg=3)
    bench_top.transform(translate(4.35, 0.48, 2.85))
    bench_top.paint(albedo=(0.10, 0.075, 0.06), rough=0.4, metal=0.2)
    rail_parts.append(bench_top)
    for bx in (3.7, 5.0):
        leg = cylinder((bx, 0, 2.85), (bx, 0.45, 2.85), 0.04, 0.04, seg=8)
        leg.paint(albedo=(0.07, 0.07, 0.09), rough=0.3, metal=0.9)
        rail_parts.append(leg)
    fore.append(merge(rail_parts))

    # --- sky / atmospheric backdrop card with vertical gradient
    sky = quad(110, 60, facing=(0, 0, -1))
    sky.transform(translate(0, 16.0, 30.0))
    sky.emi = np.zeros((4, 3))
    sky.emi[0] = (0.02, 0.03, 0.07)   # bottom-left
    sky.emi[1] = (0.02, 0.03, 0.07)   # bottom-right
    sky.emi[2] = (0.10, 0.05, 0.20)   # top-right
    sky.emi[3] = (0.10, 0.05, 0.20)   # top-left
    sky.paint(albedo=(0.0, 0.0, 0.0), rough=1.0, metal=0.0)
    sky.emi = np.array([(0.02, 0.035, 0.08), (0.02, 0.035, 0.08),
                        (0.09, 0.045, 0.19), (0.09, 0.045, 0.19)])

    # thin glowing horizon strip
    horizon = quad(40, 0.10, facing=(0, 0, -1))
    horizon.transform(translate(0, 0.35, 24.0))
    horizon.paint(albedo=(0, 0, 0), rough=1.0, emi=(0.28, 0.38, 1.0), emi_strength=0.55)
    sky_mesh = merge([sky, horizon])

    opaque_all = merge(opaque)
    alpha_all = merge(alpha)
    glow_all = merge(glow)

    return dict(
        sky=sky_mesh,
        refl_base=refl_base,
        floor=alpha_all,
        scenery=opaque_all,
        glow=glow_all,
        holo=holo,
    )


# ---------------------------------------------------------------------------
# dynamic props
# ---------------------------------------------------------------------------
def drones(t):
    parts = []
    for k, (rad, speed, h, ph, col) in enumerate([(2.9, 0.55, 2.75, 0.0, CYAN),
                                                  (3.6, -0.42, 3.25, 2.1, AMBER)]):
        a = t * speed + ph
        x = np.cos(a) * rad
        z = np.sin(a) * rad * 0.55 + 2.4
        y = h + 0.22 * np.sin(t * 2.1 + ph)
        body = sphere(0.115, 16, 12)
        body.transform(translate(x, y, z))
        body.paint(albedo=(0.09, 0.10, 0.12), rough=0.25, metal=0.9)
        parts.append(body)
        for tilt, sp in ((0.4, 1.0), (-0.4, -0.8)):
            ring = torus(0.185, 0.018, seg=22, sides=6)
            ring.transform(compose(t=(x, y, z), r=(tilt, t * 2.2 * sp, 0.0)))
            ring.paint(emi=col, emi_strength=3.2, albedo=(0.2, 0.2, 0.22), rough=0.25)
            parts.append(ring)
        core = sphere(0.045, 12, 8)
        core.transform(translate(x, y - 0.11, z))
        core.paint(emi=col, emi_strength=7.0, albedo=(0.4, 0.5, 0.6))
        parts.append(core)
    return merge(parts)


def energy_orb(t, pos, energy=1.0):
    """Glowing orb + spinning rings, used as the exchanged prop."""
    parts = []
    core = sphere(0.085, 20, 14)
    core.transform(translate(*pos))
    core.paint(emi=(1.0, 0.55, 0.16), emi_strength=2.7 * energy,
               albedo=(1.0, 0.6, 0.2), rough=0.15, metal=0.3)
    parts.append(core)
    shell = sphere(0.135, 20, 14)
    shell.transform(translate(*pos))
    shell.paint(emi=(1.0, 0.35, 0.10), emi_strength=0.55 * energy,
                albedo=(1.0, 0.5, 0.15), rough=0.1, metal=0.6)
    parts.append(shell)
    for k in range(3):
        ring = torus(0.175, 0.012, seg=22, sides=6)
        ring.transform(compose(t=tuple(pos), r=(t * 2.4 + k * 1.1, t * 1.7 + k, 0.0)))
        ring.paint(emi=(1.0, 0.75, 0.30), emi_strength=2.1 * energy,
                   albedo=(1.0, 0.7, 0.3), rough=0.2)
        parts.append(ring)
    return merge(parts)


def particles(t, cam_eye, count=70, seed=5):
    """Camera-facing additive dust motes/sparks."""
    rng = _rng(seed)
    base = rng.random((count, 3))
    phases = rng.random(count) * 6.283
    speeds = 0.25 + 0.55 * rng.random(count)
    parts = []
    eye = np.asarray(cam_eye, dtype=np.float64)
    for i in range(count):
        bx = (base[i, 0] - 0.5) * 14.0
        bz = (base[i, 1] - 0.5) * 10.0 + 1.5
        by = (base[i, 2] * 0.85) + (t * speeds[i] * 0.35 + phases[i] * 0.05) % 3.2
        drift = 0.18 * np.sin(t * 0.9 + phases[i])
        pos = np.array([bx + drift, 0.15 + by, bz + drift * 0.7])
        d = eye - pos
        dist = np.linalg.norm(d)
        if dist > 20:
            continue
        d /= max(dist, 1e-6)
        up = np.array([0.0, 1.0, 0.0])
        right = np.cross(d, up)
        if np.linalg.norm(right) < 1e-4:
            right = np.array([1.0, 0.0, 0.0])
        right /= np.linalg.norm(right)
        upv = np.cross(right, d)
        s = 0.020 + 0.030 * base[i, 0]
        p = [pos - right * s - upv * s, pos + right * s - upv * s,
             pos + right * s + upv * s, pos - right * s + upv * s]
        m = Mesh(np.array(p), np.tile(-d, (4, 1)),
                 np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32))
        flick = 0.5 + 0.5 * np.sin(t * 3.0 + phases[i] * 2.0)
        m.paint(emi=(0.55, 0.75, 1.0), emi_strength=0.55 * flick,
                albedo=(0, 0, 0), rough=1.0)
        parts.append(m)
    return merge(parts)


def sparks(t, pos, count=10, seed=11, spread=0.35, rise=1.0):
    """Short-lived additive spark burst around a point."""
    rng = _rng(seed)
    parts = []
    for i in range(count):
        a = rng.random() * 6.283
        r = spread * (0.3 + rng.random())
        ph = rng.random() * 6.283
        p = np.array(pos) + np.array([np.cos(a) * r, np.sin(t * 3 + ph) * 0.1,
                                      np.sin(a) * r])
        p[1] += (t * rise + ph * 0.1) % 0.9
        size = 0.012 + 0.012 * rng.random()
        s = sphere(size, 8, 6)
        s.transform(translate(*p))
        s.paint(emi=(1.0, 0.62, 0.2), emi_strength=2.2, albedo=(1, 0.6, 0.2), rough=0.3)
        parts.append(s)
    return merge(parts)


def impact_ring(t, t0, center, color=(0.4, 0.9, 1.0), duration=0.45, r0=0.30, r1=1.9):
    """Expanding ground shockwave ring (hook accent on landing)."""
    u = (t - t0) / duration
    if u < 0.0 or u > 1.0:
        return None
    r = r0 + (r1 - r0) * (1 - (1 - u) ** 2)
    parts = []
    ring = torus(r, 0.022 + 0.05 * (1 - u), seg=40, sides=8)
    ring.transform(translate(center[0], 0.035, center[2]))
    ring.paint(emi=color, emi_strength=3.4 * (1 - u) ** 1.5,
               albedo=(0.2, 0.5, 0.6), rough=0.25)
    parts.append(ring)
    flat = torus(r * 0.72, 0.012, seg=36, sides=6)
    flat.transform(translate(center[0], 0.030, center[2]))
    flat.paint(emi=color, emi_strength=1.8 * (1 - u) ** 2, albedo=(0.2, 0.5, 0.6), rough=0.3)
    parts.append(flat)
    return merge(parts)
