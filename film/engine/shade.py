"""Iluminação diferida (3 direcionais + point lights + ambiente hemisférico),
shadow map com PCF, névoa em camadas e atmosfera."""
import numpy as np
from .mat3 import norm, F32
from .raster import rasterize
from .mat3 import Cam

PI = np.float32(np.pi)

# temperatura -> RGB aproximada (normalizada, faixa 2500-9000 K)
def kelvin_rgb(k):
    """Cor aproximada de corpo negro (Tanner Helland), normalizada em 0..1."""
    t = max(float(k), 1000.0) / 100.0
    if t <= 66:
        r = 255.0
        g = 99.4708025861 * np.log(t) - 161.1195681661
    else:
        r = 329.698727446 * ((t - 60) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60) ** -0.0755148492)
    if t >= 66:
        b = 255.0
    elif t <= 19:
        b = 0.0
    else:
        b = 138.5177312231 * np.log(t - 10.0) - 305.0447927307
    rgb = np.clip(np.array([r, g, b], F32) / 255.0, 0.0, 1.0)
    return rgb.astype(F32)


def shadow_map(meshes, ldir, center, extent=3.2, res=640, dist=6.0):
    """ldir: direção PARA a luz. Retorna (buffer de profundidade linear, cam)."""
    ldir = norm(np.asarray(ldir, F32))
    eye = np.asarray(center, F32) + ldir * dist
    cam = Cam(eye, center, up=(0, 1, 0) if abs(ldir[1]) < 0.9 else (0, 0, 1),
              ortho=(extent, extent), near=0.05)
    r = rasterize(meshes, cam, res, res, full=False)
    if r is None:
        return np.full((res, res), 0.0, F32), cam
    zb = r["zbuf"]
    depth = np.where(zb > 0, 1.0 / np.maximum(zb, 1e-6), 0.0).astype(F32)
    return depth, cam


def _sample(tex, u, v, fill):
    H, W = tex.shape
    x = np.clip((u * W).astype(np.int32), 0, W - 1)
    y = np.clip((v * H).astype(np.int32), 0, H - 1)
    s = tex[y, x]
    return np.where(s > 0, s, fill)


def _pcf(shadow, scam, pos, extent, bias, taps=1):
    """Sombreamento suave: NxN taps ao redor da projeção no light space."""
    pc = scam.to_cam(pos.reshape(-1, 3))
    H, W = shadow.shape
    u = 0.5 + pc[:, 0] / (2 * extent)
    v = 0.5 - pc[:, 1] / (2 * extent)
    dep = -pc[:, 2]
    acc = np.zeros(u.shape, F32)
    n = 0
    off = (np.arange(-taps, taps + 1) * (1.0 / W) * (1.2 if taps > 1 else 1.0))
    for du in off:
        for dv in off:
            s = _sample(shadow, u + du, v + dv, 1e3)
            acc += (dep - bias * (1.0 + 2.0 * taps) <= s).astype(F32)
            n += 1
    return (acc / n).reshape(pos.shape[:-1])


def ggx(N, V, L, rough, f0):
    H = norm(L + V)
    NdL = np.clip(np.einsum("...i,...i->...", N, L), 0, 1)
    NdV = np.clip(np.einsum("...i,...i->...", N, V), 1e-4, 1)
    NdH = np.clip(np.einsum("...i,...i->...", N, H), 0, 1)
    VdH = np.clip(np.einsum("...i,...i->...", V, H), 0, 1)
    a = np.maximum(rough * rough, 1e-3)
    a2 = a * a
    d = NdH * NdH * (a2 - 1.0) + 1.0
    D = a2 / (PI * d * d + 1e-7)
    k = (rough + 1.0) ** 2 * 0.125
    G = (NdL / (NdL * (1 - k) + k + 1e-6)) * (NdV / (NdV * (1 - k) + k + 1e-6))
    F = f0 + (1 - f0) * (1 - VdH)[..., None] ** 5
    spec = (D * G)[..., None] * F / (4 * NdV * NdL + 1e-4)[..., None]
    return spec * NdL[..., None], NdL


def camera_rays(cam, W, H):
    xs = (np.arange(W, dtype=F32) + 0.5 - W * 0.5) / cam.fpx
    ys = -(np.arange(H, dtype=F32) + 0.5 - H * 0.5) / cam.fpx
    r = cam.R[0]; u = cam.R[1]; f = cam.fwd
    D = (r[None, None, :] * xs[None, :, None] + u[None, None, :] * ys[:, None, None]
         + f[None, None, :])
    return norm(D)


def shade(g, cam, W, H, env, shadow=None):
    """env: dict com lights, ambient, air, puddles etc. Retorna HDR (H,W,3)."""
    zb = g["zbuf"]
    valid = zb > 0
    pos = g["pos"]; N = g["nrm"]; alb = g["alb"]; emis = g["emis"]
    rough = g["rough"]; metal = g["metal"]
    V = camera_rays(cam, W, H)
    N = np.where((np.einsum("...i,...i->...", N, V) < 0)[..., None], -N, N)
    N = norm(N)
    NdV = np.clip(np.einsum("...i,...i->...", N, V), 0.0, 1)

    f0 = np.stack([0.04 + (alb[..., c] - 0.04) * metal for c in range(3)], -1)
    f0 = np.clip(f0, 0.02, 0.9).astype(F32)

    diff = np.zeros((H, W, 3), F32)
    spec = np.zeros((H, W, 3), F32)
    occ = np.ones((H, W), F32)

    for i, lt in enumerate(env["dirs"]):
        L = np.asarray(lt["dir"], F32)
        col = np.asarray(lt["color"], F32) * lt["power"]
        if lt.get("shadow"):
            occ = 0.18 + 0.82 * _pcf(shadow["depth"], shadow["cam"], pos, shadow["extent"],
                                     lt.get("bias", 0.035), taps=lt.get("taps", 1))
        NdL = np.clip(np.einsum("...i,i->...", N, L), 0, 1)
        NdL = NdL * (occ if lt.get("shadow") else 1.0)
        diff += (alb * (1 - metal)[..., None]) * NdL[..., None] * col[None, None, :]
        sp, _ = ggx(N, V, np.broadcast_to(L, N.shape), np.clip(rough, 0.05, 1.0), f0)
        oc = occ[..., None] if lt.get("shadow") else 1.0
        s = sp * oc
        spec += s * col[None, None, :]

    for lt in env.get("points", []):
        p = np.asarray(lt["pos"], F32)
        col = np.asarray(lt["color"], F32) * lt["power"]
        Lv = p[None, None, :] - pos
        dist2 = np.einsum("...i,...i->...", Lv, Lv)
        attr = 1.0 / (1.0 + dist2 / (lt.get("radius", 0.8) ** 2))
        L = norm(Lv)
        NdL = np.clip(np.einsum("...i,...i->...", N, L), 0, 1)
        diff += (alb * (1 - metal)[..., None]) * (NdL * attr)[..., None] * col[None, None, :]
        sp, _ = ggx(N, V, L, np.clip(rough, 0.05, 1.0), f0)
        spec += sp * (attr)[..., None] * col[None, None, :]

    # ambiente hemisférico + oclusão aproximada por curvatura (barata)
    amb = env["ambient"]
    sky = np.asarray(amb["sky"], F32) * amb["sky_power"]
    gnd = np.asarray(amb["ground"], F32) * amb["ground_power"]
    h = np.clip(N[..., 1] * 0.5 + 0.5, 0, 1)[..., None]
    ao = np.clip(0.55 + 0.45 * NdV, 0, 1)[..., None]
    ambient = (alb * (1 - metal)[..., None]) * (sky * h + gnd * (1 - h)) * ao

    col_out = diff + spec + ambient + emis
    col_out = np.where(valid[..., None], col_out, np.asarray(env["bg"], F32)[None, None, :])
    return col_out, V, valid, pos


def _fast_noise(a, b, seed=0):
    return (np.sin(a * 2.1 + seed) * np.sin(b * 1.7 - seed * 0.7)
            + 0.5 * np.sin(a * 4.7 - seed * 1.3) * np.sin(b * 3.9 + seed))


def atmosphere(hdr, V, valid, pos, cam, W, H, mist, t):
    """Névoa em 3 camadas de profundidade (frente/meio/fundo) + halo frio."""
    eye = cam.eye
    if not mist:
        return hdr
    geom_d = np.where(valid, np.linalg.norm(pos - eye[None, None, :], axis=-1), 60.0)
    out = hdr
    cool = np.array([0.085, 0.125, 0.185], F32)
    warm = np.array([0.55, 0.42, 0.28], F32)
    for layer in mist["layers"]:
        zp = layer["z"]
        dz = V[..., 2]
        tt = (zp - eye[2]) / np.where(np.abs(dz) < 1e-4, 1e-4, dz)
        ok = (tt > 0.05) & (tt < geom_d)
        p = eye[None, None, :] + V * tt[..., None]
        n = _fast_noise(p[..., 0] * layer["freq"] + layer.get("sx", 0.0) * t * 10,
                        p[..., 1] * layer["freq"] * 1.15 - t * layer.get("sy", 0.35),
                        seed=layer.get("seed", 1.0))
        dens = layer["density"] * np.clip(0.35 + 0.75 * n, 0.0, 2.0)
        dens *= np.exp(-np.maximum(p[..., 1] - 0.02, 0.0) * layer.get("falloff", 2.4))
        dens *= np.clip(1.0 - tt / layer.get("far", 6.0), 0.0, 1.0)
        a = np.clip(dens * ok, 0.0, 0.62)[..., None]
        # cor: frio longe do aparelho, quente perto da parede iluminada pela key
        lit = np.clip(0.45 + 0.55 * n, 0, 1)
        c = (cool * (1.0 - 0.22 * lit)[..., None] * 0.55 + cool * 0.45 * lit[..., None]
             + warm * 0.06 * lit[..., None])
        out = out * (1 - a) + c * a
    if mist.get("halo") is not None:
        hl = mist["halo"]
        p = np.asarray(hl["pos"], F32)
        d2 = np.sum((pos - p[None, None, :]) ** 2, axis=-1)
        sig = hl["sigma"]
        g = np.exp(-d2 / (2 * sig * sig))
        # jato: mais forte do lado da sala (frente da grelha)
        fwd = np.clip((pos[..., 2] - p[2]) / 1.1, -0.2, 1.0)
        g = g * (0.30 + 0.90 * np.clip(fwd, 0, 1))
        g = np.where(valid, g, 0.0) * hl["power"]
        out = out + np.asarray(hl["color"], F32)[None, None, :] * g[..., None]
    return out
