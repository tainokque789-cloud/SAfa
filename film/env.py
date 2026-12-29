"""Cenário procedural por ray-casting analítico (barato: renderizado em baixa
resolução e reescalado). Beco de concreto úmido com portão, tubos e poças;
na cena 3 o mesmo beco vira tubo de concreto com anéis de aço e anel de luz.
"""
import numpy as np

FAR = 1e9


# ------------------------------------------------------------------ ruído
_NT = None


def _tex():
    global _NT
    if _NT is None:
        rng = np.random.default_rng(11)
        _NT = rng.random((32, 32, 32)).astype(np.float32)
    return _NT


def vnoise(p, seed=0.0):
    """Value noise trilinear a partir de textura 32^3 (gather barato)."""
    T = _tex()
    q = p + seed * 7.31
    i = np.floor(q).astype(np.int64)
    f = (q - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    i &= 31
    x0, y0, z0 = i[..., 0], i[..., 1], i[..., 2]
    x1, y1, z1 = (x0 + 1) & 31, (y0 + 1) & 31, (z0 + 1) & 31
    fx, fy, fz = f[..., 0], f[..., 1], f[..., 2]
    c000 = T[x0, y0, z0]; c100 = T[x1, y0, z0]
    c010 = T[x0, y1, z0]; c110 = T[x1, y1, z0]
    c001 = T[x0, y0, z1]; c101 = T[x1, y0, z1]
    c011 = T[x0, y1, z1]; c111 = T[x1, y1, z1]
    x00 = c000 + (c100 - c000) * fx
    x10 = c010 + (c110 - c010) * fx
    x01 = c001 + (c101 - c001) * fx
    x11 = c011 + (c111 - c011) * fx
    y0v = x00 + (x10 - x00) * fy
    y1v = x01 + (x11 - x01) * fy
    return y0v + (y1v - y0v) * fz


def fbm(p, oct=3, seed=0.0):
    a, s, tot = 1.0, 0.0, 0.0
    q = p.copy()
    for i in range(oct):
        s = s + a * vnoise(q, seed + i * 3.7)
        tot += a
        q = q * 2.03 + 1.7
        a *= 0.5
    return s / tot


# ------------------------------------------------------------------ util
def _plane(o, d, axis, val, eps=1e-6):
    dd = d[..., axis]
    with np.errstate(divide='ignore', invalid='ignore'):
        t = (val - o[..., axis]) / dd
    t = np.where(np.abs(dd) < eps, FAR, t)
    return np.where(t > 1e-3, t, FAR)


def _cyl_y(o, d, cx, cz, r):
    """Cilindro infinito com eixo Y."""
    ox, oz = o[..., 0] - cx, o[..., 2] - cz
    dx, dz = d[..., 0], d[..., 2]
    a = dx * dx + dz * dz
    b = 2 * (ox * dx + oz * dz)
    c = ox * ox + oz * oz - r * r
    disc = b * b - 4 * a * c
    ok = (disc > 0) & (a > 1e-8)
    sq = np.sqrt(np.maximum(disc, 0))
    t1 = (-b - sq) / np.maximum(2 * a, 1e-9)
    t1 = np.where(ok & (t1 > 1e-3), t1, FAR)
    return t1


# ------------------------------------------------------------------ cena
class Env:
    """Parâmetros do beco. Tudo que muda por quadro/frame vive aqui."""

    def __init__(self):
        self.xh = 1.06          # meia largura (beco estreito)
        self.yc = 2.78          # teto
        self.zg = 12.6          # portão
        self.zback = -2.4
        self.gate_open = 0.0    # 0 fechado, 1 aberto
        self.wet = 1.0          # 0 seco, 1 encharcado
        self.fog = 0.075
        self.amber = 1.0        # contorno âmbar (esquerda)
        self.top = 0.0          # luz azul-esverdeada de cima (cena 2)
        self.tube = 0.0         # 1 = tubo de concreto (cena 3)
        self.ring = 0.0         # anel de luz branca
        self.ring_z = 6.0
        self.ring_r = 1.35
        self.ring_cy = 1.38
        self.tube_cy = 1.15
        self.tube_r = 2.05
        self.glow_floor = 0.0
        self.spark_light = 0.0
        self.puddle_boost = 1.0

    # -------------------------------------------------------------- sombreamento
    def shade(self, o, d, box=None):
        """o,d: (R,3). Retorna rgb (R,3) linear e dist (R,)."""
        xh, yc, zg, zb = self.xh, self.yc, self.zg, self.zback
        R = o.shape[0]
        t_best = np.full(R, FAR)
        hit = np.zeros(R, dtype=np.int8)   # 1 chão 2 teto 3 parede 4 fundo 5 portão 6 tubo
        px = np.zeros((R, 3))

        def take(t, code):
            nonlocal t_best, hit, px
            m = t < t_best
            t_best = np.where(m, t, t_best)
            hit = np.where(m, code, hit)

        if self.tube < 0.5:
            # chão / teto
            tf = _plane(o, d, 1, 0.0)
            tc = _plane(o, d, 1, yc)
            pf = o + d * tf[:, None]
            pc = o + d * tc[:, None]
            tf = np.where((np.abs(pf[:, 0]) < xh + 0.02) & (pf[:, 2] > zb) & (pf[:, 2] < zg), tf, FAR)
            tc = np.where((np.abs(pc[:, 0]) < xh + 0.02) & (pc[:, 2] > zb) & (pc[:, 2] < zg), tc, FAR)
            take(tf, 1)
            take(tc, 2)
            # paredes laterais
            for sgn in (-1, 1):
                tw = _plane(o, d, 0, sgn * xh)
                pw = o + d * tw[:, None]
                tw = np.where((pw[:, 1] > 0) & (pw[:, 1] < yc) & (pw[:, 2] > zb) & (pw[:, 2] < zg), tw, FAR)
                take(tw, 3)
        else:
            # tubo de concreto: piso reto + parede cilíndrica (câmera dentro)
            tf = _plane(o, d, 1, 0.0)
            pf = o + d * tf[:, None]
            tf = np.where((np.abs(pf[:, 0]) < self.tube_r) & (pf[:, 2] > zb) & (pf[:, 2] < zg), tf, FAR)
            take(tf, 1)
            ox, oy = o[..., 0], o[..., 1] - self.tube_cy
            dx, dy = d[..., 0], d[..., 1]
            a = dx * dx + dy * dy
            b = 2 * (ox * dx + oy * dy)
            c = ox * ox + oy * oy - self.tube_r ** 2
            disc = b * b - 4 * a * c
            ok = (disc > 0) & (a > 1e-8)
            sq = np.sqrt(np.maximum(disc, 0))
            t1 = np.where(ok, (-b - sq) / np.maximum(2 * a, 1e-9), FAR)
            t2 = np.where(ok, (-b + sq) / np.maximum(2 * a, 1e-9), FAR)
            t_in = np.where(t1 > 1e-3, t1, t2)
            take(np.where(t_in > 1e-3, t_in, FAR), 6)

        # parede do fundo do beco (z = zback) - evita ver "através" do cenário
        tk = _plane(o, d, 2, zb)
        pk = o + d * tk[:, None]
        tk = np.where((np.abs(pk[:, 0]) < xh) & (pk[:, 1] > 0) & (pk[:, 1] < yc), tk, FAR)
        take(tk, 4)
        # fundo (parede do fundo, além do portão); no tubo fica muito longe
        tb = _plane(o, d, 2, zg if self.tube < 0.5 else zg + 60.0)
        pb = o + d * tb[:, None]
        tb = np.where((np.abs(pb[:, 0]) < xh) & (pb[:, 1] > 0) & (pb[:, 1] < yc), tb, FAR)
        # portão: se fechado, o plano do portão intercepta; barras por máscara
        gate_t = tb
        take(tb, 4)

        px = o + d * np.minimum(t_best, 200.0)[:, None]
        rgb = np.zeros((R, 3), dtype=np.float64)
        dist = np.minimum(t_best, 200.0)

        # ---------------- materiais por tipo de acerto
        base = np.zeros((R, 3))
        nrm = np.zeros((R, 3))
        rough = np.full(R, 0.6)
        emis = np.zeros((R, 3))

        # concreto: cor base com variação
        gray = fbm(px * 2.7, 3, 1.0)[:, None]
        gray2 = fbm(px * 11.0, 2, 7.0)[:, None]
        conc = 0.082 + 0.062 * gray + 0.042 * gray2

        h1 = hit == 1
        # ---- chão: concreto úmido + poças
        if h1.any():
            p = px[h1]
            wet_n = fbm(p * np.array([0.9, 1.0, 0.9]) * 2.2, 3, 3.0)
            puddle = np.clip((wet_n - 0.46) * 4.2, 0, 1) * self.wet * self.puddle_boost
            streak = 0.5 + 0.5 * np.sin(p[:, 0] * 5.0 + fbm(p * 3.0, 2, 9.0) * 6.0)
            base[h1] = np.stack([conc[h1, 0] * (1.0 - 0.55 * puddle) + 0.02 * streak * puddle,
                                 conc[h1, 0] * (1.0 - 0.6 * puddle) + 0.03 * streak * puddle,
                                 conc[h1, 0] * (1.0 - 0.45 * puddle) + 0.05 * streak * puddle], axis=1)
            nrm[h1] = np.array([0.0, 1.0, 0.0])
            rough[h1] = 0.75 - 0.5 * puddle
            # reflexo vertical do contorno âmbar nas poças
            refl2 = puddle * self.amber * 0.9 * np.exp(-((p[:, 2] - 3.0) ** 2) / 40.0)
            emis[h1] += (refl2 * 0.25)[:, None] * np.array([0.55, 0.30, 0.10])
            # brilho âmbar refletido nas poças
            refl = puddle * self.amber * 0.55 * np.exp(-((p[:, 0] + 1.1) ** 2) / 1.6)
            emis[h1] += np.stack([refl * 1.0, refl * 0.55, refl * 0.18], axis=1)
            # luz de topo
            emis[h1] += 0.0
        # ---- teto
        h2 = hit == 2
        if h2.any():
            base[h2] = np.stack([conc[h2, 0] * 0.42] * 3, axis=1) * np.array([0.8, 0.95, 1.15])
            nrm[h2] = np.array([0.0, -1.0, 0.0])
            # tubulação aparente: faixas escuras periódicas
            p = px[h2]
            band = (np.abs(((p[:, 2] * 0.9) % 1.0) - 0.5) < 0.06) & (p[:, 0] > -0.4) & (p[:, 0] < 0.5)
            base[h2] = np.where(band[:, None], base[h2] * 0.55 + np.array([0.05, 0.045, 0.04]), base[h2])
        # ---- paredes: concreto com manchas e tubos
        h3 = hit == 3
        if h3.any():
            p = px[h3]
            side = np.sign(p[:, 0] + 1e-9)
            base[h3] = np.stack([conc[h3, 0]] * 3, axis=1) * np.array([0.85, 0.95, 1.1])
            nrm[h3] = np.stack([-side, np.zeros_like(side), np.zeros_like(side)], axis=1)
            # rodapé escuro e infiltração
            low = np.clip(1.0 - p[:, 1] / 0.8, 0, 1)
            base[h3] *= (1.0 - 0.45 * low)[:, None]
            grime = fbm(np.stack([p[:, 1] * 3.0, p[:, 2] * 1.4, p[:, 2] * 0.3], axis=1), 3, 5.0)
            base[h3] *= (0.55 + 0.75 * grime)[:, None]
            # escorridos verticais de umidade
            streak = fbm(np.stack([p[:, 2] * 9.0, p[:, 1] * 0.35, p[:, 2] * 0.2], axis=1), 2, 13.0)
            base[h3] *= (0.55 + 0.8 * np.clip(streak, 0, 1))[:, None]
            base[h3] += (np.clip(streak - 0.72, 0, 1) * 0.06)[:, None] * np.array([0.5, 0.62, 0.8])
            rough[h3] = 0.8
            # tubos horizontais na parede (2 canos) -> sombreamento cilíndrico
            for (cy, cr, cz0) in ((2.18, 0.052, 0.0), (1.94, 0.032, 0.35), (0.48, 0.042, 0.2)):
                m = np.abs(p[:, 1] - cy) < cr
                if m.any():
                    idxm = np.where(h3)[0][m]
                    u = (p[m, 1] - cy) / cr
                    nx = -side[m] * np.sqrt(np.maximum(1 - u * u, 0))
                    ny = u
                    shade = 0.35 + 0.65 * np.clip(ny * 0.5 + 0.55, 0, 1)
                    col = np.stack([0.10 * shade, 0.085 * shade, 0.075 * shade], axis=1)
                    col = np.where((fbm(np.stack([p[m, 2] * 6, p[m, 1] * 20, 0 * p[m, 1]], axis=1), 2, 11.0) > 0.55)[:, None],
                                   col * 1.5 + np.array([0.06, 0.035, 0.012]), col)
                    base[idxm] = col
                    nrm[idxm] = np.stack([nx * 0.9 + nrm[idxm, 0] * 0.1, ny, np.zeros(len(idxm))], axis=1)
                    rough[idxm] = 0.55
        # ---- fundo: escuridão com névoa e brilho do portão
        h4 = hit == 4
        if h4.any():
            p = px[h4]
            base[h4] = np.array([0.045, 0.055, 0.075])
            nrm[h4] = np.array([0.0, 0.0, -1.0])
            d2 = np.abs(p[:, 0])
            # grade: barras verticais + travessas horizontais (máscara procedural)
            bar = (np.abs(((p[:, 0] * 6.2) % 1.0) - 0.5) < 0.09)
            hb = np.zeros_like(bar)
            for yy in (0.35, 1.02, 1.70, 2.35, 2.75):
                hb |= np.abs(p[:, 1] - yy) < 0.035
            bars = bar | hb
            frame = (np.abs(p[:, 0]) > self.xh - 0.10)
            rust = fbm(p * 9.0, 3, 21.0)
            gcol = np.stack([0.030 + 0.11 * rust, 0.020 + 0.055 * rust, 0.016 + 0.026 * rust], axis=1)
            night = base[h4]
            base[h4] = np.where((bars | frame)[:, None], gcol, night)
            nrm[h4] = np.where(bars[:, None], np.array([0.0, 0.0, -1.0]), nrm[h4])
            # vazamento de luz além do portão (neblina quente)
            leak = np.exp(-((p[:, 0] - 0.15) ** 2) / 0.9) * np.exp(-((p[:, 1] - 1.25) ** 2) / 1.6)
            emis[h4] += (leak * (1.0 - self.gate_open * 0.4))[:, None] * np.array([0.46, 0.28, 0.13]) * (1 + 0.5 * self.gate_open)
        # ---- tubo (cena 3)
        h6 = hit == 6
        if h6.any():
            p = px[h6]
            ang = np.arctan2(p[:, 0], p[:, 1] - self.tube_cy)
            base[h6] = np.stack([conc[h6, 0] * 1.1] * 3, axis=1) * np.array([0.9, 0.95, 1.05])
            n = np.stack([p[:, 0], p[:, 1] - self.tube_cy, np.zeros(len(p))], axis=1)
            nrm[h6] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
            # anéis de aço
            ringband = np.abs(((p[:, 2] * 0.55) % 1.0) - 0.5) > 0.44
            steel = np.stack([0.16 * (0.6 + 0.4 * fbm(p * 6, 2, 31.0))] * 3, axis=1)
            base[h6] = np.where(ringband[:, None], steel * np.array([0.85, 0.9, 1.0]), base[h6])
            rough[h6] = np.where(ringband, 0.35, 0.8)
            seam = np.abs((p[:, 2] * 0.55) % 1.0 - 0.5) > 0.49
            emis[h6] += (seam[:, None] * 0.03) * np.array([0.6, 0.75, 1.0])

        # ---------------- iluminação ambiente do beco (sem sombra: é fundo)
        n = nrm
        amb = np.array([0.085, 0.110, 0.165]) * (0.55 + 0.45 * np.clip(n[:, 1], 0, 1)[:, None])
        key = np.clip(-n[:, 0] * 0.8 + 0.22, 0, 1)[:, None] * self.amber * np.array([0.42, 0.21, 0.075])
        top = np.clip(n[:, 1], 0, 1)[:, None] * self.top * np.array([0.12, 0.34, 0.34])
        back = np.clip(-n[:, 2], 0, 1)[:, None] * 0.09 * np.array([0.09, 0.12, 0.18])
        rgb = base * (amb + key + top + back) * 1.25 + emis
        # brilho especular das poças / metal
        spec = (1.0 - rough) ** 2
        rgb += (spec * self.amber * 0.10)[:, None] * np.array([0.9, 0.55, 0.2])

        # ---------------- anel de luz branca (cena 3, recorte duro)
        if self.ring > 0.01:
            t_ring = _plane(o, d, 2, self.ring_z)
            p_r = o + d * t_ring[:, None]
            rr = np.linalg.norm(p_r[:, :2] - np.array([0.0, self.ring_cy]), axis=1)
            inner = self.ring_r
            band = (rr < inner + 0.16) & (rr > inner - 0.05)
            disk = (rr <= inner + 0.001)
            m = (t_ring > 1e-3) & (t_ring < t_best)
            ring_col = np.zeros((R, 3))
            ring_col[band] = np.array([1.0, 0.98, 0.95])
            # interior do anel: penumbra fria (recorte duro na borda)
            inside = np.clip(1.15 - rr / max(inner, 1e-6), 0, 1)[:, None]
            ring_col = np.where(disk[:, None], ring_col + inside * np.array([0.30, 0.34, 0.40]), ring_col)
            w = m[:, None] * self.ring
            rgb = rgb * (1 - w) + (rgb * 0.15 + ring_col * 1.9) * w
            dist = np.where(m, t_ring, dist)

        # ---------------- neblina volumétrica
        f = np.exp(-dist * self.fog)
        fog_col = np.array([0.016, 0.024, 0.038]) + self.top * np.array([0.02, 0.06, 0.06])
        # feixe de luz do portão
        beam = np.exp(-dist * self.fog * 0.7)[:, None] * np.array([0.022, 0.017, 0.012]) * self.amber
        rgb = rgb * f[:, None] + (1 - f)[:, None] * fog_col + beam
        return np.clip(rgb, 0, 8), dist
