"""Procedural soundtrack for the 10 s test (CPU-only, no samples, no robotic TTS).

Every cue is synthesized from oscillators and filtered noise (whoosh, impact bass,
pop, chime, riser, hits, steps, shaker, sub drone) and mixed with a synthetic
reverb, then loudness-normalised. Written for the MODO_TESTE_10S rule that keeps
the test silent of narration while TTS neural engines are unreachable.
"""
import sys
import numpy as np
from scipy import signal

SR = 48000
DUR = 10.0
N = int(SR * DUR)
rng = np.random.default_rng(1234)


def _t(dur):
    return np.arange(int(SR * dur)) / SR


def env_ad(n, attack, decay, curve=2.0):
    a = max(1, int(attack * SR))
    e = np.ones(n)
    e[:a] = np.linspace(0.0, 1.0, a) ** 0.6
    tail = np.linspace(0.0, 1.0, max(1, n - a))
    e[a:] = np.exp(-curve * 5.0 * tail)
    return e


def bp(x, lo, hi, order=2):
    b, a = signal.butter(order, [lo / (SR / 2), min(hi / (SR / 2), 0.99)], btype="band")
    return signal.lfilter(b, a, x)


def lp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), btype="low")
    return signal.lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), btype="high")
    return signal.lfilter(b, a, x)


# ---------------------------------------------------------------- sound design
def whoosh(dur=0.5, f0=380, f1=1900, gain=1.0, reverse=False, q=1.0):
    n = int(SR * dur)
    noise = rng.standard_normal(n)
    body = bp(noise, 240, 5200, 2)
    # pitch sweep by non-uniform resampling
    u = np.linspace(0, 1, n)
    rate = np.geomspace(f0, f1, n) / 1000.0
    pos = np.cumsum(rate / (SR / 1000.0) * q)
    pos = (pos - pos.min()) / (pos.max() - pos.min() + 1e-9) * (n - 1)
    swept = np.interp(pos, np.arange(n), body)
    e = np.sin(np.pi * u) ** 1.6
    if reverse:
        e = e[::-1].copy()
    s = swept * e * gain
    return s / (np.max(np.abs(s)) + 1e-9)


def impact(dur=0.65, gain=1.0, f0=110, f1=42):
    t = _t(dur)
    f = f0 * (f1 / f0) ** (t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(ph) * np.exp(-3.4 * t / dur)
    sub = np.tanh(sub * 2.6) * 0.9
    click = bp(rng.standard_normal(len(t)), 900, 7000) * np.exp(-90 * t) * 0.35
    s = (sub + click) * gain
    return s / (np.max(np.abs(s)) + 1e-9)


def pop(dur=0.10, gain=1.0):
    t = _t(dur)
    f = 320 * (1100 / 320) ** (t / dur)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-26 * t)
    s += bp(rng.standard_normal(len(t)), 1200, 6000) * np.exp(-70 * t) * 0.18
    s *= gain
    return s / (np.max(np.abs(s)) + 1e-9)


def chime(dur=1.0, base=880.0, gain=1.0, partials=((1, 1.0), (2, 0.45), (3, 0.22), (4.17, 0.12))):
    t = _t(dur)
    s = np.zeros(len(t))
    for mult, amp in partials:
        f = base * mult * (1 + 0.0009 * mult)
        s += amp * np.sin(2 * np.pi * f * t + rng.random()) * np.exp(-(2.0 + mult) * t / dur * 2.2)
    s *= gain
    return s / (np.max(np.abs(s)) + 1e-9)


def riser(dur=1.6, gain=1.0, f0=180, f1=2200):
    n = int(SR * dur)
    t = np.arange(n) / SR
    u = t / dur
    noise = rng.standard_normal(n)
    body = bp(noise, 300, 8000)
    rate = np.geomspace(0.35, 3.4, n)
    pos = np.cumsum(rate) % (n - 1)
    s = np.interp(pos, np.arange(n), body) * (u ** 2.0)
    tone = np.sin(2 * np.pi * np.cumsum(np.geomspace(f0, f1, n)) / SR) * (u ** 2.2) * 0.35
    s = s + tone
    s *= gain
    return s / (np.max(np.abs(s)) + 1e-9)


def hit(dur=0.35, gain=1.0):
    t = _t(dur)
    k = np.sin(2 * np.pi * np.cumsum(70 * (0.55 ** (t / dur))) / SR) * np.exp(-16 * t)
    body = bp(rng.standard_normal(len(t)), 200, 4200) * np.exp(-24 * t) * 0.5
    s = (np.tanh(k * 1.8) + body) * gain
    return s / (np.max(np.abs(s)) + 1e-9)


def step(dur=0.16, gain=1.0, tone=95.0):
    t = _t(dur)
    s = np.sin(2 * np.pi * tone * t) * np.exp(-30 * t) * 0.8
    s += bp(rng.standard_normal(len(t)), 600, 4500) * np.exp(-45 * t) * 0.4
    s *= gain
    return s / (np.max(np.abs(s)) + 1e-9)


def shaker(dur=0.07, gain=1.0):
    t = _t(dur)
    s = hp(rng.standard_normal(len(t)), 5500) * np.exp(-55 * t)
    s *= gain
    return s / (np.max(np.abs(s)) + 1e-9)


def sparkle(dur=0.9, gain=1.0, base=1760.0):
    parts = []
    for k in range(5):
        f = base * (1 + 0.26 * k)
        t = _t(dur)
        parts.append(np.sin(2 * np.pi * f * t) * np.exp(-(3 + k) * t / dur) * (0.6 ** k))
    s = np.sum(parts, axis=0) * gain
    return s / (np.max(np.abs(s)) + 1e-9)


def drone(dur=DUR, gain=0.22):
    t = _t(dur)
    s = np.zeros(len(t))
    for f, a in ((55.0, 1.0), (82.41, 0.55), (110.0, 0.30), (164.8, 0.12)):
        s += a * np.sin(2 * np.pi * f * t + rng.random() * 6.28)
    s *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.09 * t)
    wind = lp(rng.standard_normal(len(t)), 700) * 0.35
    wind *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.13 * t + 1.1)
    s = s + wind
    s *= gain
    return s


# ---------------------------------------------------------------- mixing
class Mix:
    def __init__(self, dur=DUR):
        self.n = int(SR * dur)
        self.l = np.zeros(self.n)
        self.r = np.zeros(self.n)

    def add(self, sig, t, gain=1.0, pan=0.0):
        i = int(t * SR)
        if i >= self.n:
            return
        sig = sig * gain
        m = min(len(sig), self.n - i)
        pl = np.sqrt(0.5 * (1 - pan)) * np.sqrt(2) * 0.7071
        pr = np.sqrt(0.5 * (1 + pan)) * np.sqrt(2) * 0.7071
        self.l[i:i + m] += sig[:m] * pl
        self.r[i:i + m] += sig[:m] * pr

    def stereo(self):
        return np.stack([self.l, self.r], axis=1)


def reverb_stereo(x, dur=1.15, mix=0.28, predelay=0.012):
    """Convolution reverb with a synthetic stereo impulse response."""
    n_ir = int(SR * dur)
    t = np.arange(n_ir) / SR
    irs = []
    for ch in range(2):
        ir = rng.standard_normal(n_ir) * np.exp(-(t / (dur * 0.32)) ** 1.2)
        ir = lp(ir, 6200)
        ir = hp(ir, 180)
        ir[int(predelay * SR):] += 0.0
        ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
        irs.append(ir)
    out = np.stack([signal.fftconvolve(x[:, c], irs[c])[:len(x)] for c in range(2)], axis=1)
    return x * (1 - mix) + out * mix * 1.6


def soft_limit(x, ceiling=0.89):
    x = np.tanh(x * 1.05) * ceiling
    return x


def build():
    m = Mix()
    # ambient bed
    d = drone(gain=0.20)
    m.add(d, 0.0, 0.55, 0.0)
    m.add(lp(rng.standard_normal(int(SR * DUR)), 1200) * 0.010, 0.0, 1.0, 0.25)
    m.add(lp(rng.standard_normal(int(SR * DUR)), 1200) * 0.010, 0.0, 1.0, -0.25)

    # --- shot 1 (hook): reverse whoosh into the anticipation, bass impact on landing
    m.add(whoosh(0.60, 300, 2400, reverse=True), 0.00, 0.55, -0.1)
    m.add(step(0.22, tone=70), 0.30, 0.22, -0.05)
    m.add(impact(0.80), 0.71, 0.95, -0.05)
    m.add(chime(0.9, 1320, partials=((1, 1.0), (2.02, 0.4), (3.1, 0.2))), 0.74, 0.20, 0.1)
    m.add(sparkle(1.1, base=1480), 0.75, 0.16, 0.15)
    m.add(whoosh(0.30, 1400, 600), 0.95, 0.16, 0.05)
    m.add(step(0.18, tone=88), 1.33, 0.13, 0.0)

    # --- shot 2 (exchange): cut whip, footsteps, toss whoosh, catches
    m.add(whoosh(0.34, 2600, 500, reverse=True), 2.00, 0.34, 0.25)
    m.add(pop(0.09), 2.02, 0.30, 0.3)
    for k, tt in enumerate((2.16, 2.40, 2.64)):
        m.add(step(0.14, tone=92 - 6 * k), tt, 0.20, 0.45 - 0.12 * k)
    m.add(whoosh(0.42, 700, 2600), 3.03, 0.30, -0.4)
    m.add(chime(0.75, 1046, partials=((1, 1.0), (1.5, 0.5), (2.5, 0.3), (3.7, 0.15))), 3.44, 0.26, -0.3)
    m.add(whoosh(0.34, 2400, 900, reverse=True), 3.82, 0.18, 0.25)
    m.add(chime(0.6, 1568), 4.18, 0.14, 0.2)

    # --- shot 3 (orbit): riser into the celebration jumps
    m.add(riser(1.25, gain=0.30), 4.42, 0.34, 0.0)
    m.add(hit(), 4.55, 0.42, 0.0)
    m.add(whoosh(0.28, 500, 2100), 5.02, 0.22, -0.2)
    m.add(impact(0.45, f0=90, f1=55), 5.52, 0.40, -0.2)
    m.add(whoosh(0.24, 600, 2400), 5.64, 0.20, 0.1)
    m.add(impact(0.40, f0=95, f1=58), 6.12, 0.34, 0.1)

    # --- shot 4 (hero close): low hit + shimmer
    m.add(hit(0.5), 6.30, 0.30, -0.15)
    m.add(chime(1.2, 660, partials=((1, 1.0), (2, 0.35), (3, 0.2), (5, 0.1))), 6.34, 0.16, -0.1)

    # --- shot 5 (closing loop): reverse swell + pops, ends clean at frame 300
    m.add(pop(0.10), 7.52, 0.26, 0.2)
    m.add(whoosh(0.65, 2100, 380, reverse=True), 7.50, 0.30, 0.15)
    m.add(whoosh(0.55, 400, 1600), 8.35, 0.20, -0.2)
    m.add(sparkle(1.3, base=1320), 9.05, 0.13, 0.0)

    # --- rhythmic pulse (8ths) from the exchange onward, very low in the mix
    beat = 0.5
    t = 2.0
    k = 0
    while t < 9.6:
        g = 0.085 if k % 2 == 0 else 0.05
        m.add(impact(0.20, f0=120, f1=70), t, g, 0.0)
        m.add(shaker(), t + beat / 2, 0.035, 0.35 if k % 2 else -0.35)
        t += beat
        k += 1

    st = m.stereo()
    st = reverb_stereo(st, 1.1, 0.26)
    st = soft_limit(st)
    peak = np.max(np.abs(st))
    st = st / (peak + 1e-9) * 0.86
    return st


def write_wav(path, stereo):
    from scipy.io import wavfile
    pcm = np.clip(stereo, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    wavfile.write(path, SR, pcm16)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "output/sfx.wav"
    st = build()
    write_wav(out, st)
    # quick raw numbers for the report
    print("AUDIO_WRITTEN=%s" % out)
    print("AUDIO_SAMPLES=%d  DURATION_S=%.3f" % (st.shape[0], st.shape[0] / SR))
    print("AUDIO_PEAK_DBFS=%.2f" % (20 * np.log10(np.max(np.abs(st)) + 1e-12)))
    print("AUDIO_RMS_DBFS=%.2f" % (20 * np.log10(np.sqrt(np.mean(st ** 2)) + 1e-12)))
