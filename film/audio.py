"""Trilha do mini-filme: SFX sintetizados (passos na pedra molhada, respiração,
zumbido grave, vidro, metal, vento) + narração pt-BR, mixados em 48 kHz.

O ciclo de passada (0,52 s) divide exatamente os 20 s, então o loop de áudio
fecha: o clique do primeiro passo do quadro 1 é o mesmo do último segundo.
"""
import os
import subprocess
import numpy as np

SR = 48000
DUR = 20.0
N = int(SR * DUR)
TC = 0.52
FPS = 30


def _t(dur):
    return np.arange(int(round(dur * SR))) / SR


def env_ad(n, a=0.005, d=0.1, curve=3.0):
    t = np.arange(n) / SR
    e = np.minimum(t / max(a, 1e-6), 1.0) * np.exp(-np.maximum(t - a, 0) / max(d, 1e-6))
    return e ** (1.0 / curve)


def noise(n, seed=0):
    return np.random.default_rng(seed).normal(0, 1, n)


def lowpass(x, fc):
    """Passa-baixa por FFT (rápido e estável para uso offline)."""
    if len(x) < 8:
        return x
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    k = 1.0 / (1.0 + (f / max(fc, 1e-6)) ** 4)
    return np.fft.irfft(X * k, n=n)


def bandpass_fast(x, fc, bw=0.7):
    """Passa-banda por subtração de passa-baixa (evita laço duplo pesado)."""
    hp = x - lowpass(x, max(fc - bw * fc, 20))
    return hp - lowpass(hp, fc + bw * fc)


def add(buf, sig, t0, gain=1.0, pan=0.0):
    i0 = int(t0 * SR)
    if i0 >= N:
        return
    n = min(len(sig), N - i0)
    if n <= 0:
        return
    s = sig[:n] * gain
    l = np.sqrt(0.5 * (1 - pan))
    r = np.sqrt(0.5 * (1 + pan))
    buf[i0:i0 + n, 0] += s * l * 1.414
    buf[i0:i0 + n, 1] += s * r * 1.414


# ------------------------------------------------------------------ SFX
def footstep_wet(seed=0, hard=1.0):
    n = int(0.26 * SR)
    nz = noise(n, seed)
    slap = bandpass_fast(nz, 2400, 0.55) * env_ad(n, 0.002, 0.035, 2.0)
    body = np.sin(2 * np.pi * 82 * _t(0.26)) * env_ad(n, 0.001, 0.045, 2.5)
    splash = bandpass_fast(noise(n, seed + 7), 5200, 0.5) * env_ad(n, 0.004, 0.10, 2.0) * 0.35
    grit = bandpass_fast(noise(n, seed + 3), 900, 0.8) * env_ad(n, 0.001, 0.02, 1.5) * 0.5
    s = slap * 0.9 + body * 0.75 + splash + grit * hard
    return s / (np.max(np.abs(s)) + 1e-9)


def breath(seed=0, dur=0.42):
    n = int(dur * SR)
    b = bandpass_fast(noise(n, seed), 780, 0.6) * env_ad(n, 0.05, 0.16, 1.6)
    b += bandpass_fast(noise(n, seed + 1), 1900, 0.4) * env_ad(n, 0.02, 0.09, 1.5) * 0.5
    return b / (np.max(np.abs(b)) + 1e-9)


def hum(t0, t1, f0=48.0, f1=72.0, gain=1.0):
    dur = t1 - t0
    t = _t(dur)
    f = np.linspace(f0, f1, len(t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = (np.sin(ph) * 0.6 + np.sin(ph * 2.01) * 0.22 + np.sin(ph * 3.03) * 0.10 +
         np.sin(ph * 0.5) * 0.18)
    trem = 1.0 + 0.10 * np.sin(2 * np.pi * 2.0 * t)
    fade = np.minimum(np.minimum(t / 0.35, (dur - t) / 0.35), 1.0)
    return s * trem * np.clip(fade, 0, 1) * gain


def glass_crack(seed=11):
    n = int(1.5 * SR)
    t = _t(1.5)
    nz = noise(n, seed)
    crack = bandpass_fast(nz, 5200, 0.6) * env_ad(n, 0.0005, 0.05, 1.2)
    crack2 = bandpass_fast(noise(n, seed + 2), 3200, 0.5) * env_ad(n, 0.001, 0.12, 1.4) * 0.6
    shards = np.zeros(n)
    rng = np.random.default_rng(seed)
    for k in range(26):
        f = rng.uniform(2200, 7800)
        d = rng.uniform(0.05, 0.9)
        a = rng.uniform(0.05, 0.35)
        st = int(rng.uniform(0.0, 0.35) * SR)
        m = n - st
        sig = np.sin(2 * np.pi * f * (np.arange(m) / SR)) * env_ad(m, 0.001, d, 2.0) * a
        shards[st:st + len(sig)] += sig[:n - st]
    click = np.sin(2 * np.pi * 1750 * t) * env_ad(n, 0.0005, 0.02, 1.5)
    s = crack * 1.0 + crack2 + shards * 0.35 + click * 0.5
    return s / (np.max(np.abs(s)) + 1e-9)


def metal_click(seed=5, f=2400):
    n = int(0.5 * SR)
    t = _t(0.5)
    s = (np.sin(2 * np.pi * f * t) * env_ad(n, 0.0005, 0.03) +
         np.sin(2 * np.pi * f * 1.51 * t) * env_ad(n, 0.0005, 0.05) * 0.5 +
         np.sin(2 * np.pi * f * 2.33 * t) * env_ad(n, 0.0005, 0.08) * 0.3)
    s += bandpass_fast(noise(n, seed), 4200, 0.7) * env_ad(n, 0.0005, 0.02) * 0.6
    return s / (np.max(np.abs(s)) + 1e-9)


def metal_creak(seed=9, dur=1.5):
    n = int(dur * SR)
    t = _t(dur)
    f = 380 + 260 * np.sin(2 * np.pi * 0.6 * t) + 120 * np.sin(2 * np.pi * 3.1 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * 0.5 + np.sin(ph * 1.5) * 0.25
    s *= (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 7.3 * t))) * env_ad(n, 0.15, dur * 0.5, 1.2)
    s += bandpass_fast(noise(n, seed), 2800, 0.5) * env_ad(n, 0.1, 0.6) * 0.4
    return s / (np.max(np.abs(s)) + 1e-9)


def wind(seed=13, dur=3.0):
    n = int(dur * SR)
    t = _t(dur)
    nz = noise(n, seed)
    s = bandpass_fast(nz, 620, 0.75)
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.7 * t + 0.4)
    s = s * (0.35 + 0.65 * lfo) * np.clip(np.minimum(t / 0.4, (dur - t) / 0.6), 0, 1)
    return s / (np.max(np.abs(s)) + 1e-9)


def dry_hit(seed=17):
    n = int(0.6 * SR)
    t = _t(0.6)
    s = np.sin(2 * np.pi * 62 * t) * env_ad(n, 0.0008, 0.09, 2.4)
    s += bandpass_fast(noise(n, seed), 1300, 0.6) * env_ad(n, 0.0005, 0.03) * 0.7
    s += np.sin(2 * np.pi * 320 * t) * env_ad(n, 0.0005, 0.02) * 0.4
    return s / (np.max(np.abs(s)) + 1e-9)


def sizzle(seed=19, dur=0.7):
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    s = bandpass_fast(noise(n, seed), 6000, 0.5) * env_ad(n, 0.02, 0.35, 1.6)
    pops = np.zeros(n)
    for _ in range(40):
        i = rng.integers(0, n)
        pops[i] = rng.uniform(0.2, 1.0) * (1 if rng.random() > 0.5 else -1)
    pops = lowpass(pops, 9000)
    return (s * 0.7 + pops) / (np.max(np.abs(s * 0.7 + pops)) + 1e-9)


# ------------------------------------------------------------------ narração
def load_vo(path, ffmpeg):
    """Decodifica mp3 -> mono float32 48 kHz, corta silêncio das pontas."""
    raw = subprocess.run([ffmpeg, "-v", "quiet", "-i", path, "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).copy()
    if len(x) == 0:
        return x
    w = int(0.02 * SR)
    nz = np.array([np.abs(x[i:i + w]).max() for i in range(0, max(len(x) - w, 1), w)])
    thr = max(nz.max() * 0.02, 1e-4)
    idx = np.where(nz > thr)[0]
    if len(idx) == 0:
        return x
    a = max(idx[0] - 1, 0) * w
    b = min((idx[-1] + 2) * w, len(x))
    return x[a:b]


def timestretch(x, rate):
    """Muda a duração por reamostragem em blocos com crossfade (leve)."""
    if abs(rate - 1.0) < 1e-3:
        return x
    idx = np.arange(0, len(x) - 1, rate)
    i0 = np.floor(idx).astype(int)
    fr = idx - i0
    y = x[i0] * (1 - fr) + x[np.minimum(i0 + 1, len(x) - 1)] * fr
    # sem suavização: filtro de média destruiria a inteligibilidade da fala
    return y


# ------------------------------------------------------------------ mix
def footstep_times(t0, t1, phase=0.0):
    """Contatos do pé (esquerdo em k*TC, direito em k*TC + TC/2)."""
    out = []
    k0 = int(np.floor((t0 - phase) / TC))
    k = k0
    while True:
        for off, side in ((0.0, -0.35), (TC * 0.5, 0.35)):
            tt = phase + k * TC + off
            if t0 - 1e-6 <= tt <= t1:
                out.append((tt, side))
        k += 1
        if phase + k * TC > t1 + TC:
            break
    return out


def build(vo_paths, ffmpeg, out_wav, root=".", vo_gain=1.0, bed_gain=1.0):
    bed = np.zeros((N, 2), dtype=np.float64)

    # ---- ambiência grave contínua (loop-safe: período divide 20 s)
    t = _t(DUR)
    ph = 2 * np.pi * np.cumsum(np.linspace(46, 52, N)) / SR
    base = (np.sin(ph) * 0.55 + np.sin(ph * 2.0 + 0.7) * 0.18 + np.sin(ph * 3.0) * 0.08)
    lvl = np.interp(t, [0, 4.6, 5.0, 7.6, 8.3, 8.34, 9.9, 10.4, 14.6, 15.2, 18.8, 19.4, 20.0],
                    [0.20, 0.34, 0.28, 0.20, 0.30, 0.02, 0.03, 0.15, 0.18, 0.20, 0.28, 0.23, 0.20])
    base *= lvl * bed_gain
    bed[:, 0] += base * 0.55
    bed[:, 1] += base * 0.55

    # ---- passos (cena 1 e cena 4), sincronizados com os contatos plantados
    for (tt, pan) in footstep_times(0.0, 4.98):
        add(bed, footstep_wet(int(tt * 100)), tt, 0.40, pan)
    for (tt, pan) in footstep_times(15.0, 19.98):
        add(bed, footstep_wet(int(tt * 100) + 1), tt, 0.40, pan)
    # passo seco final que fecha o loop (quadro 600 -> 1)
    add(bed, footstep_wet(999, hard=1.0), 19.47, 0.32, -0.35)
    add(bed, footstep_wet(1000, hard=1.0), 0.0, 0.38, -0.35)

    # ---- respiração curta na cena 1
    for i, tt in enumerate([0.35, 1.05, 1.78, 2.5, 3.2, 3.9]):
        add(bed, breath(i), tt, 0.15, 0.15 * (-1) ** i)

    # ---- zumbido subindo na cena 1
    add(bed, hum(0.0, 5.0, 44, 68, 1.0), 0.0, 0.20)

    # ---- cena 2: clique metálico + estalo de vidro + corte no grave
    add(bed, metal_click(), 5.18, 0.32, -0.2)
    add(bed, glass_crack(), 8.32, 0.85, 0.0)
    add(bed, metal_click(seed=6, f=1850), 8.34, 0.45, 0.25)
    add(bed, sizzle(), 9.06, 0.42, 0.1)
    add(bed, dry_hit(), 9.05, 0.55, 0.0)

    # ---- cena 3: metal estalando, vento curto, batida seca
    add(bed, metal_creak(seed=21, dur=1.6), 10.02, 0.40, -0.3)
    add(bed, wind(seed=23, dur=3.4), 10.6, 0.30, 0.0)
    add(bed, metal_click(seed=24, f=3100), 11.7, 0.28, 0.35)
    add(bed, dry_hit(seed=25), 12.5, 0.62, 0.0)
    add(bed, metal_click(seed=26, f=1450), 14.55, 0.26, -0.3)

    # ---- cena 4: portão abrindo + retorno do zumbido
    add(bed, metal_creak(seed=31, dur=2.0), 17.55, 0.34, 0.25)
    add(bed, metal_click(seed=32, f=2100), 18.35, 0.18, 0.3)
    add(bed, hum(14.6, 19.5, 40, 66, 1.0), 14.6, 0.18)

    # ---- narração
    vo = []
    for i, p in enumerate(vo_paths):
        x = load_vo(p, ffmpeg)
        if len(x) > 0:
            vo.append(x)
    voz = np.zeros((N, 2), dtype=np.float64)
    starts = [0.26, 5.26, 10.26, 15.28]
    fit = [4.35, 4.35, 4.15, 3.95]   # cabem naturais (sem acelerar a voz)
    for i, x in enumerate(vo):
        dur = len(x) / SR
        rate = max(1.0, dur / fit[min(i, len(fit) - 1)])
        y = timestretch(x, rate)
        # normaliza por RMS (loudness consistente entre os quatro clipes)
        r = np.sqrt((y ** 2).mean()) + 1e-9
        y = y / r * 0.185
        if np.abs(y).max() > 0.95:
            y = y / np.abs(y).max() * 0.95
        y = y * vo_gain
        add(voz, y, starts[i], 1.0, 0.0)

    # ---- ducking: o fundo abaixa sob a narração (voz sempre à frente)
    env = np.abs(voz).mean(axis=1)
    w = int(0.13 * SR)
    k = np.hanning(w)
    k /= k.sum()
    env = np.convolve(env, k, mode="same")
    env = np.clip(env / (env.max() + 1e-9) * 2.2, 0.0, 1.0)
    duck = (1.0 - 0.72 * env)[:, None]
    buf = bed * duck + voz

    # ---- master: limitador suave, headroom para o AAC
    buf = np.tanh(buf * 0.85)
    peak = np.max(np.abs(buf))
    if peak > 0:
        buf = buf / peak * 0.62
    # fade de 2 ms nas pontas evita clique no ponto de loop
    f = int(0.002 * SR)
    buf[:f] *= np.linspace(0, 1, f)[:, None]
    buf[-f:] *= np.linspace(1, 0, f)[:, None]
    write_wav(out_wav, buf)
    return out_wav


def write_wav(path, buf):
    import wave
    data = (np.clip(buf, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
