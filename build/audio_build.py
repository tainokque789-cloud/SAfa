"""audio_build.py — música, SFX e mixagem (tudo sintetizado localmente, sem internet).
Saída: audio/mix.wav (48 kHz estéreo) alinhado ao tempo do filme (22,80 s).
"""
import json, math, os
import numpy as np
import soundfile as sf

ROOT = "/home/user/SAfa"
SR = 48000
DUR = 22.80
N = int(DUR * SR)
rng = np.random.default_rng(7)

# ------------------------------------------------------------------ utilidades
def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def env_ad(n, a=0.005, d=0.2, curve=3.0):
    """envelope ataque/decay exponencial"""
    n = max(1, int(n))
    a = max(1, int(a * SR))
    e = np.exp(-np.linspace(0, curve, n))
    e[:a] *= np.linspace(0, 1, a)
    return e


def noise(n):
    return rng.standard_normal(int(n))


def onepole_lp(x, cutoff):
    """filtro passa-baixa de 1 polo (barato)"""
    a = math.exp(-2 * math.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def lp_fast(x, cutoff):
    """média móvel como passa-baixa (rápido, sem loop python)"""
    k = max(1, int(SR / max(60.0, cutoff)))
    kern = np.ones(k) / k
    return np.convolve(x, kern, mode='same')


def hp_fast(x, cutoff):
    return x - lp_fast(x, cutoff)


def place(buf, sig, t, gain=1.0, pan=0.0):
    """mistura `sig` em `buf` (estéreo) no tempo t, com pan -1..1"""
    i = int(t * SR)
    if i < 0:
        sig = sig[-i:]; i = 0
    n = min(len(sig), buf.shape[0] - i)
    if n <= 0:
        return
    s = sig[:n] * gain
    l = math.sqrt(0.5 * (1 - pan)); r = math.sqrt(0.5 * (1 + pan))
    buf[i:i + n, 0] += s * l
    buf[i:i + n, 1] += s * r


def reverb(x, decay=0.55, mix=0.22):
    n = int(decay * SR)
    ir = rng.standard_normal(n) * np.exp(-np.linspace(0, 7, n))
    ir = lp_fast(ir, 4200)
    ir /= np.abs(ir).sum() / 8
    wet = np.convolve(x, ir, mode='full')[:len(x)]
    return (1 - mix) * x + mix * wet


# ------------------------------------------------------------------ instrumentos
def taiko(freq0=110, freq1=44, dur=0.55, gain=1.0):
    t = t_axis(dur)
    f = freq1 + (freq0 - freq1) * np.exp(-t * 22)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 7.5)
    skin = hp_fast(noise(len(t)), 900) * np.exp(-t * 45) * 0.55
    return (body + skin) * gain


def kick_soft(dur=0.35):
    t = t_axis(dur)
    f = 62 + 40 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def hat(dur=0.09, bright=6000, gain=0.5):
    n = int(dur * SR)
    s = hp_fast(noise(n), bright)
    return s * env_ad(n, 0.001, dur, 5.0) * gain


def drone(dur, base=55.0, gain=1.0):
    t = t_axis(dur)
    w = np.zeros(len(t))
    for k, (mult, amp) in enumerate([(1, 1.0), (1.5, 0.42), (2, 0.30), (3, 0.12)]):
        w += amp * np.sin(2 * np.pi * base * mult * t + k)
    trem = 0.75 + 0.25 * np.sin(2 * np.pi * 0.13 * t)
    return w * trem * gain / 2.0


def string_pad(dur, root=146.83, gain=1.0):
    """cluster de serras filtrado = tensão"""
    t = t_axis(dur)
    w = np.zeros(len(t))
    for i, iv in enumerate([1.0, 1.1892, 1.4983, 2.0]):
        f = root * iv
        saw = 2 * ((t * f) % 1.0) - 1
        w += saw * (0.5 ** i) * 0.35
    w = lp_fast(w, 1500)
    swell = np.minimum(1, t / max(0.4, dur * 0.6)) * np.exp(-np.maximum(0, t - dur * 0.85) * 6)
    return w * swell * gain


def whoosh(dur=0.42, f0=280, f1=2600, gain=1.0):
    n = int(dur * SR)
    x = noise(n)
    # varre o filtro no tempo
    out = np.zeros(n)
    steps = 12
    for i in range(steps):
        a, b = int(i * n / steps), int((i + 1) * n / steps)
        cut = f0 * (f1 / f0) ** (i / max(1, steps - 1))
        seg = x[a:b]
        out[a:b] = hp_fast(seg, cut) if cut > 800 else lp_fast(seg, cut)
    shape = np.sin(np.linspace(0, math.pi, n)) ** 1.6
    return out * shape * gain


def impact(dur=0.75, gain=1.0):
    t = t_axis(dur)
    f = 48 + 70 * np.exp(-t * 26)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6.5)
    crack = hp_fast(noise(len(t)), 1800) * np.exp(-t * 34) * 0.7
    sub = np.sin(2 * np.pi * 38 * t) * np.exp(-t * 3.2) * 0.9
    return (body + crack + sub) * gain


def slap(dur=0.18, gain=1.0):
    n = int(dur * SR)
    s = hp_fast(noise(n), 2200) * env_ad(n, 0.001, dur, 9.0)
    return s * gain


def footstep(dur=0.20, gain=1.0):
    t = t_axis(dur)
    thud = np.sin(2 * np.pi * np.cumsum(70 + 40 * np.exp(-t * 40)) / SR) * np.exp(-t * 26)
    scuff = lp_fast(noise(len(t)), 2600) * np.exp(-t * 30) * 0.5
    return (thud + scuff) * gain


def heartbeat(gain=1.0):
    a = kick_soft(0.30) * gain
    b = kick_soft(0.24) * gain * 0.7
    out = np.zeros(int(0.8 * SR))
    out[:len(a)] += a
    i = int(0.32 * SR)
    out[i:i + len(b)] += b[:max(0, len(out) - i)]
    return out


def riser(dur=1.8, gain=1.0):
    n = int(dur * SR)
    x = noise(n)
    out = np.zeros(n)
    steps = 16
    for i in range(steps):
        a, b = int(i * n / steps), int((i + 1) * n / steps)
        cut = 400 * (16 ** (i / (steps - 1)))
        out[a:b] = hp_fast(x[a:b], cut)
    ramp = np.linspace(0, 1, n) ** 2.2
    tone = np.sin(2 * np.pi * np.cumsum(np.linspace(180, 900, n)) / SR) * ramp * 0.25
    out = (out * ramp + tone) * gain
    out[-int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))
    return out


def glass(dur=1.1, gain=1.0):
    t = t_axis(dur)
    w = np.zeros(len(t))
    for i, f in enumerate([1180, 1770, 2630, 3400]):
        w += np.sin(2 * np.pi * f * t) * (0.6 ** i)
    return w * np.exp(-t * 3.4) * gain * 0.35


def chime(dur=0.9, gain=1.0):
    t = t_axis(dur)
    w = np.sin(2 * np.pi * 880 * t) + 0.5 * np.sin(2 * np.pi * 1320 * t)
    return w * np.exp(-t * 4.5) * gain * 0.25


def cloth(dur=0.30, gain=1.0):
    n = int(dur * SR)
    s = lp_fast(hp_fast(noise(n), 700), 3500)
    return s * env_ad(n, 0.01, dur, 2.5) * gain


# ------------------------------------------------------------------ estrutura
SHOT_BOUNDS = [0.0, 1.90, 3.40, 5.60, 7.90, 9.90, 11.60, 12.80, 14.20, 17.00, 18.60, 21.60, 22.80]


def build_music():
    m = np.zeros((N, 2))
    bpm = 96.0
    beat = 60.0 / bpm
    # drone em três seções com intensidade diferente
    for (t0, t1, g) in [(0.0, 5.6, 0.55), (5.6, 11.6, 0.75), (11.6, 17.0, 0.85), (17.0, 21.6, 0.95)]:
        d = drone(t1 - t0, 55.0, g)
        place(m, reverb(d, 0.4, 0.25), t0)
    # pad tenso entrando no meio
    place(m, string_pad(6.0, 146.83, 0.16), 5.6)
    place(m, string_pad(5.4, 130.81, 0.22), 11.6)
    place(m, string_pad(4.6, 123.47, 0.26), 17.0)
    # pulso: taiko nos acentos
    t = 0.35
    accents = {0: 1.0, 2: 0.55, 4: 0.8, 6: 0.6}
    idx = 0
    while t < 21.4:
        # mais intenso a partir de 11.6
        dens = 1.0 if t < 11.6 else 1.0
        k = accents.get(idx % 8, 0.45) * (0.8 if t < 5.6 else 1.0)
        if t > 17.0:
            k *= 1.15
        place(m, taiko(112, 44, 0.6, k * 0.55), t, 1.0, pan=0.0)
        # contratempo
        if t + beat / 2 < 21.4 and (idx % 2 == 0):
            place(m, hat(0.07, 7000, 0.16), t + beat / 2, 1.0, pan=0.25)
        if idx % 4 == 3:
            place(m, hat(0.05, 8500, 0.10), t + beat / 4, 1.0, pan=-0.3)
        t += beat
        idx += 1
    # sub drop nos impactos
    for th, g in ((10.55, 0.9), (12.35, 0.85), (13.75, 1.0), (20.35, 0.9)):
        place(m, kick_soft(0.55) * g, th)
    return m


def build_sfx():
    a = np.zeros((N, 2))
    # coração (gancho) + no final
    for t in (0.12, 0.52, 21.70):
        place(a, heartbeat(0.55), t)
    # respiração/tecido no close
    place(a, cloth(0.5, 0.22), 0.30, pan=-0.2)
    place(a, cloth(0.4, 0.18), 1.30, pan=0.2)
    # whoosh de corte em cada troca de plano forte
    for t in (1.88, 3.38, 7.88, 9.86, 11.58, 12.78, 16.98, 21.58):
        place(a, whoosh(0.38, 260, 2400, 0.34), t, pan=(-0.2 if int(t * 10) % 2 else 0.2))
    # S03: tecido + sino suave quando a mão abre
    place(a, cloth(0.35, 0.30), 4.05)
    place(a, chime(0.9, 0.32), 4.42)
    # S04: passos em uníssono (peso)
    for i in range(7):
        place(a, footstep(0.22, 0.42), 5.86 + i * 0.012, pan=(-0.5 + i * 0.16))
    place(a, taiko(90, 40, 0.5, 0.5), 5.88)
    # S05: whoosh do jab + slap da palma
    place(a, whoosh(0.22, 700, 3600, 0.45), 8.02, pan=0.3)
    place(a, slap(0.16, 0.55), 8.30, pan=0.1)
    # S06: impacto do soco + queda no tatame
    place(a, impact(0.85, 0.95), 10.55)
    place(a, footstep(0.35, 0.5), 11.05)
    place(a, cloth(0.5, 0.3), 11.15)
    # S07: whoosh longo do chute + impacto metálico
    place(a, whoosh(0.55, 200, 2800, 0.5), 11.72, pan=-0.3)
    place(a, impact(0.8, 0.9), 12.35)
    place(a, glass(0.9, 0.30), 12.40)
    # S08: salto, queda e rachadura
    place(a, whoosh(0.30, 400, 1800, 0.35), 12.86, pan=0.2)
    place(a, impact(1.0, 1.0), 13.75)
    place(a, glass(1.2, 0.42), 13.80)
    # S09: vento + cidade
    wind = lp_fast(noise(int(3.6 * SR)), 900) * 0.10
    wind *= np.sin(np.linspace(0, math.pi, len(wind))) ** 0.8
    place(a, wind, 14.2, pan=0.15)
    place(a, footstep(0.25, 0.22), 15.9)
    # S10: vidro vibrando + coração acelerado + riser
    place(a, glass(1.6, 0.55), 17.02)
    for i in range(4):
        place(a, heartbeat(0.30 + i * 0.03), 17.35 + i * 0.42)
    place(a, riser(1.4, 0.30), 18.55)
    # S11: impacto + riser + silêncio seco
    place(a, impact(0.9, 1.0), 20.35)
    place(a, whoosh(0.3, 900, 4200, 0.4), 20.25, pan=-0.25)
    place(a, riser(0.9, 0.22), 21.05)
    return a


def duck(music, vo_track, thresh=0.02, release=0.35):
    """abaixa a música quando a voz está presente (sidechain suave)"""
    env = np.abs(vo_track).max(axis=1)
    k = int(0.05 * SR)
    env = np.convolve(env, np.ones(k) / k, mode='same')
    norm = env / (env.max() + 1e-9)
    gain = 1 - 0.42 * np.clip(norm * 2.2, 0, 1)
    # suaviza
    k2 = int(release * SR)
    gain = np.convolve(gain, np.ones(k2) / k2, mode='same')
    return music * gain[:, None]


def limiter(x, ceiling=0.94):
    x = np.tanh(x * 1.02)
    peak = np.abs(x).max()
    if peak > ceiling:
        x *= ceiling / peak
    return x


def main():
    with open(f"{ROOT}/audio/vo/timing.json") as f:
        timing = json.load(f)
    vo = np.zeros((N, 2))
    VO_OFFSET = 0.30
    for line in timing["lines"]:
        audio, sr = sf.read(f"{ROOT}/audio/vo/line_{line['id']}.wav", dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        if sr != SR:
            # reamostragem linear (24k -> 48k é exato com fator 2)
            idx = np.linspace(0, len(audio) - 1, int(len(audio) * SR / sr))
            audio = np.interp(idx, np.arange(len(audio)), audio).astype(np.float32)
        # leve EQ: corta grave, dá presença
        a = hp_fast(audio, 95)
        a = a + 0.22 * lp_fast(hp_fast(a, 1800), 4200)
        a = np.tanh(a * 1.25) * 0.9
        # fades curtos
        f = int(0.012 * SR)
        a[:f] *= np.linspace(0, 1, f); a[-f:] *= np.linspace(1, 0, f)
        g = 0.20 / (np.abs(a).max() + 1e-9)
        place(vo, a * g, VO_OFFSET + line["start"], gain=1.0)
    # narração com reverb curto (cola a voz na sala)
    vo = reverb(vo[:, 0], 0.28, 0.10).reshape(-1, 1) * np.array([[1.0, 0.98]])

    music = build_music() * 0.30
    sfx = build_sfx() * 0.40
    music = duck(music, vo)
    mix = vo * 1.0 + music + sfx
    # colchão de silêncio no fim (loop)
    fade_out = int(0.25 * SR)
    mix[-fade_out:] *= np.linspace(1, 0.0, fade_out)[:, None]
    mix = limiter(mix, 0.92)
    sf.write(f"{ROOT}/audio/mix.wav", mix, SR, subtype='PCM_16')
    # relatório de níveis
    def db(x):
        r = np.sqrt((x ** 2).mean()); return 20 * math.log10(r + 1e-12)
    print(f"VO {db(vo):.1f} dBFS | musica {db(duck(build_music()*0.30, vo)):.1f} | sfx {db(sfx):.1f} | mix {db(mix):.1f} dBFS rms, pico {np.abs(mix).max():.3f}")


if __name__ == "__main__":
    main()
