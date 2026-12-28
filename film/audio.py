"""Trilha/efeitos procedurais: 126 BPM = 21 tempos exatos em 10,0 s (loop matemático).
Todo evento escreve no buffer com wrap-around, então caudas e ataques fecham o loop."""
import numpy as np
import wave
import os

SR = 48000
DUR = 10.0
N = int(SR * DUR)
BPM = 126.0
BEAT = 60.0 / BPM          # 0.476190...
BAR = BEAT * 4
RNG = np.random.default_rng(7)


def _add(buf, sig, t0, gain=1.0):
    """Soma `sig` em `buf` começando em t0 segundos, dobrando o excedente no início."""
    i0 = int(round(t0 * SR)) % N
    n = len(sig)
    idx = (i0 + np.arange(n)) % N
    np.add.at(buf, idx, sig * gain)


def _env(n, a=0.005, d=0.2, curve=2.5):
    t = np.arange(n) / SR
    att = np.clip(t / max(a, 1e-4), 0, 1)
    dec = np.exp(-np.clip(t - a, 0, None) / max(d, 1e-4) * curve)
    return att * dec


def kick(gain=1.0):
    n = int(0.34 * SR)
    t = np.arange(n) / SR
    f = 96 * np.exp(-t * 26) + 44
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * _env(n, 0.002, 0.16, 3.0)
    click = RNG.standard_normal(n) * _env(n, 0.0005, 0.006, 6.0) * 0.18
    return (body + click) * gain


def hat(gain=1.0, dur=0.055):
    n = int(dur * SR)
    s = RNG.standard_normal(n)
    s = np.diff(np.concatenate([[0], s]))       # highpass simples
    return s * _env(n, 0.0006, dur * 0.35, 3.0) * gain


def rim(gain=1.0):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    s = RNG.standard_normal(n) * 0.4 + np.sin(2 * np.pi * 420 * t) * 0.6
    return s * _env(n, 0.001, 0.03, 3.5) * gain


def clack(gain=1.0):
    """Estalo metálico do aparelho (ressonâncias curtas)."""
    n = int(0.55 * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for f, a, dec in ((1240, 0.5, 0.09), (1870, 0.35, 0.06), (640, 0.45, 0.13),
                      (2960, 0.22, 0.04), (410, 0.3, 0.19)):
        s += a * np.sin(2 * np.pi * f * t + RNG.uniform(0, 6.3)) * np.exp(-t / dec)
    s += RNG.standard_normal(n) * np.exp(-t / 0.012) * 0.5
    return s * gain * 0.55


def whoosh(dur=1.6, gain=1.0, f0=260, f1=90, rise=0.55):
    """Sopro de ar: ruído com passa-baixa variável (um pólo)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    src = RNG.standard_normal(n)
    out = np.zeros(n)
    fc = f0 * (f1 / f0) ** np.clip(t / dur, 0, 1)
    a = np.exp(-2 * np.pi * fc / SR)
    y = 0.0
    for i in range(n):                    # um pólo (rápido o bastante aqui)
        y = a[i] * y + (1 - a[i]) * src[i]
        out[i] = y
    envl = np.clip(t / (dur * rise), 0, 1) ** 1.5 * np.exp(-np.clip(t - dur * rise, 0, None) / (dur * 0.45))
    return out * envl * gain * 2.4


def shimmer(dur=2.4, gain=1.0, base=880.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k, (f, a) in enumerate(((1.0, 1.0), (1.5, 0.45), (2.0, 0.3), (2.51, 0.18))):
        vib = np.sin(2 * np.pi * (5.2 + k * 0.7) * t + k) * 0.0025
        s += a * np.sin(2 * np.pi * base * f * (t + vib))
    s *= 0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * t)
    return s * _env(n, 0.05, dur * 0.42, 2.2) * gain * 0.20


def blip(freq=1320.0, dur=0.16, gain=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * freq * t) * 0.6 + np.sin(2 * np.pi * freq * 2.01 * t) * 0.25
    return s * _env(n, 0.002, dur * 0.35, 3.0) * gain


def bass_note(freq, dur, gain=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = (np.sin(2 * np.pi * freq * t) * 0.75
         + np.sin(2 * np.pi * freq * 2 * t) * 0.18
         + np.sin(2 * np.pi * freq * 3 * t) * 0.07)
    envl = np.clip(t / 0.02, 0, 1) * np.exp(-t / (dur * 0.9))
    return s * envl * gain


def reverb(x, dur=0.55, wet=0.22, seed=3):
    """Convolução por FFT com IR de ruído decrescente (circular -> mantém o loop)."""
    rng = np.random.default_rng(seed)
    m = int(dur * SR)
    ir = rng.standard_normal(m) * np.exp(-np.arange(m) / (m * 0.28))
    ir[: int(0.008 * SR)] *= np.linspace(0, 1, int(0.008 * SR))
    ir /= np.sqrt(np.sum(ir ** 2))
    L = 1
    while L < N:
        L *= 2
    X = np.fft.rfft(x, L)
    H = np.fft.rfft(ir, L)
    y = np.fft.irfft(X * H, L)[:N]
    return x * (1 - wet) + y * wet


def build_music():
    mus = np.zeros(N)
    bass = np.zeros(N)
    fx = np.zeros(N)

    # bateria seca: 21 tempos (0..20), 42 colcheias
    for b in range(21):
        t = b * BEAT
        _add(mus, kick(0.85 if b % 4 == 0 else 0.55), t)
        if b % 4 == 2:
            _add(mus, rim(0.30), t)
    for h in range(42):
        t = h * BEAT * 0.5
        _add(mus, hat(0.16 if h % 2 else 0.09), t)
    # baixo: 2 tempos por nota (padrão menor, fecha em 20 tempos)
    seq = [55.0, 55.0, 49.0, 49.0, 43.65, 43.65, 49.0, 49.0, 55.0, 55.0]
    for i, f in enumerate(seq):
        _add(bass, bass_note(f, BEAT * 2 * 0.92, 0.42), i * BEAT * 2)

    # ---- efeitos sincronizados com a shot list ----
    _add(fx, clack(1.0), 0.00)             # estalo em 0,0 s (e no fecho do loop em 9,86)
    _add(fx, clack(0.55), 9.86)
    _add(fx, clack(0.30), 0.62)
    _add(fx, whoosh(1.9, 0.85), 0.05)      # sopro grave / névoa caindo (0–2,5)
    _add(fx, whoosh(1.4, 0.35), 2.55)
    _add(fx, blip(660, 0.20, 0.12), 3.10)  # pulso de energia azul
    _add(fx, blip(880, 0.16, 0.09), 3.95)
    # zumbido harmônico curto + sequência de anéis (5,0–7,5)
    _add(fx, shimmer(2.2, 1.0, 660.0), 5.05)
    for i in range(7):
        _add(fx, blip(990 * (1 + 0.09 * i), 0.11, 0.16), 5.25 + i * 0.16)
    _add(fx, whoosh(2.6, 0.75, 180, 70, 0.6), 7.55)   # fluxo frio preenchendo
    _add(fx, shimmer(2.6, 0.8, 520.0), 7.55)

    mix = reverb(mus * 0.9 + bass * 0.8, 0.5, 0.18) + reverb(fx, 0.75, 0.30)
    return mix, mus, bass, fx


def to_stereo(mono, width=0.35):
    n = len(mono)
    d = int(0.008 * SR)
    left = mono
    right = np.roll(mono, d) * 0.96
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * np.arange(n) / N * 2)
    L = left * (1 - width * 0.5) + right * width * 0.5 * (0.5 + 0.5 * lfo)
    R = right * (1 - width * 0.5) + left * width * 0.5 * (1 - 0.5 * lfo)
    return np.stack([L, R], 1)


def soft_limit(x, thresh=0.85, knee=0.25):
    a = np.abs(x)
    lim = np.where(a < thresh, a, thresh + knee * (1 - np.exp(-(a - thresh) / knee)))
    return np.sign(x) * lim


def write_wav(path, data, sr=SR):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    d = np.clip(data, -1, 1)
    pcm = (d * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    mix, mus, bass, fx = build_music()
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 1.15
    mix = soft_limit(mix)
    peak = np.max(np.abs(mix))
    mix = mix / peak * 0.72          # deixa cabeça para a narração
    st = to_stereo(mix)
    write_wav("out/audio/music.wav", st)
    # também exporta só a trilha (sem SFX) para conferência de equilíbrio
    m2 = reverb(mus * 0.9 + bass * 0.8, 0.5, 0.18)
    m2 = m2 / (np.max(np.abs(m2)) + 1e-9) * 0.5
    write_wav("out/audio/bed.wav", to_stereo(m2))
    print("music.wav", st.shape, "peak", round(float(np.max(np.abs(st))), 3),
          "rms", round(float(np.sqrt(np.mean(st ** 2))), 4))
