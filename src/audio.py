"""Trilha procedural v2 — SFX urbanos limpos, CPU-only, sem TTS neural.

TTS_NEURAL: INDISPONIVEL (edge-tts/piper bloqueados, espeak proibido) => em MODO_TESTE_10S
usa-se SFX procedurais: passos em concreto, ambiência de rua, whoosh de corte,
notificação suave, tap na tela e um sino discreto. Sem apito estridente, sem som
espacial exagerado. Escrito em WAV 48 kHz stereo, 10.000 s, pico <= -1.0 dBFS.
"""
import sys
import wave

import numpy as np
from scipy import signal

SR = 48000
DUR = 10.0
N = int(SR * DUR)
rng = np.random.default_rng(20251227)


def tt(dur):
    return np.arange(int(SR * dur)) / SR


def add(buf, start, sig, gain=1.0):
    i = int(start * SR)
    if i >= len(buf):
        return
    n = min(len(sig), len(buf) - i)
    buf[i:i + n] += sig[:n] * gain


def envelope(n, attack=0.004, decay=0.9):
    e = np.ones(n)
    a = max(1, int(attack * SR))
    e[:a] = np.linspace(0.0, 1.0, a)
    e[a:] = np.exp(-decay * np.linspace(0.0, 1.0, n - a) * 4.0)
    return e


def noise(n):
    return rng.standard_normal(n)


def band(x, lo, hi, order=3):
    sos = signal.butter(order, [lo / (SR / 2), hi / (SR / 2)], btype="band", output="sos")
    return signal.sosfilt(sos, x)


def lowpass(x, fc, order=3):
    sos = signal.butter(order, fc / (SR / 2), btype="low", output="sos")
    return signal.sosfilt(sos, x)


# ---------------------------------------------------------------- camadas
def ambience():
    """Rua ao longe: rumor grave + vento leve + folhagem (sem sirene/apito)."""
    n = N
    rumble = lowpass(noise(n), 120.0, 4) * 0.9
    rumble += lowpass(noise(n), 60.0, 4) * 0.6
    wind = band(noise(n), 260.0, 900.0, 2) * 0.10
    sway = 0.6 + 0.4 * np.sin(2 * np.pi * 0.13 * np.arange(n) / SR)
    leaves = band(noise(n), 1300.0, 3400.0, 2) * 0.030 * sway
    traffic = band(noise(n), 90.0, 240.0, 2) * 0.16 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * np.arange(n) / SR + 1.0))
    mix = rumble * 0.22 + wind + leaves + traffic
    # fade-in/out curtos
    f = int(0.35 * SR)
    mix[:f] *= np.linspace(0.0, 1.0, f)
    mix[-f:] *= np.linspace(1.0, 0.0, f)
    return mix


def footstep(gain=1.0, tap_hard=True):
    """Passo em concreto: transiente filtrado + corpo grave curto."""
    dur = 0.17
    n = int(SR * dur)
    t = tt(dur)
    body = lowpass(noise(n), 420.0, 3) * np.exp(-38.0 * t)
    heel = band(noise(n), 900.0, 4200.0, 2) * np.exp(-70.0 * t) * (0.55 if tap_hard else 0.35)
    thump = np.sin(2 * np.pi * 82.0 * t) * np.exp(-30.0 * t) * 0.5
    return (body * 0.55 + heel + thump) * gain


def whoosh(dur=0.42, gain=1.0):
    """Whoosh de corte de câmera: ruído com varredura de banda e curva suave."""
    n = int(SR * dur)
    t = tt(dur)
    x = noise(n)
    swept = np.zeros(n)
    # 3 bandas com peso cruzado -> sensação de varredura sem ficar "espacial"
    for lo, hi, w in ((200, 700, 1.0), (700, 2000, 0.75), (2000, 5200, 0.35)):
        b = band(x, lo, hi, 2)
        env = np.exp(-((t - dur * 0.45) ** 2) / (2 * (dur * 0.22) ** 2))
        swept += b * env * w
    return swept * 0.20 * gain


def notification(gain=1.0):
    """Notificação discreta de celular: 2 bips curtos e macios."""
    out = np.zeros(int(SR * 0.42))
    for k, (f0, st) in enumerate(((784.0, 0.0), (1046.5, 0.10))):
        t = tt(0.22)
        blip = (np.sin(2 * np.pi * f0 * t) * 0.6 + np.sin(2 * np.pi * f0 * 2 * t) * 0.12)
        blip *= envelope(len(t), 0.005, 1.05)
        add(out, st, blip, 1.0)
    return lowpass(out, 6000.0, 2) * 0.30 * gain


def tap(gain=1.0):
    t = tt(0.09)
    s = band(noise(len(t)), 1500.0, 6000.0, 2) * np.exp(-90.0 * t)
    s += np.sin(2 * np.pi * 1650.0 * t) * np.exp(-70.0 * t) * 0.3
    return s * 0.22 * gain


def chime(gain=1.0):
    """Sino discreto (shot 3): parciais harmônicos suaves, sem brilho agressivo."""
    t = tt(1.35)
    f = 523.25
    s = (np.sin(2 * np.pi * f * t) * 1.0 +
         np.sin(2 * np.pi * f * 2.01 * t) * 0.30 +
         np.sin(2 * np.pi * f * 2.99 * t) * 0.12)
    s *= np.exp(-2.6 * t)
    s[: int(0.006 * SR)] *= np.linspace(0.0, 1.0, int(0.006 * SR))
    return s * 0.16 * gain


def impact(gain=1.0):
    """Impacto seco e macio (freio/parada do Lucas)."""
    t = tt(0.30)
    s = lowpass(noise(len(t)), 260.0, 3) * np.exp(-26.0 * t)
    s += np.sin(2 * np.pi * 62.0 * t) * np.exp(-20.0 * t) * 0.5
    return s * 0.36 * gain


def reverb(x, wet=0.16, decay=0.55):
    """Reverb sintético curto (convolução com IR de ruído decaído)."""
    n_ir = int(SR * decay)
    ir = rng.standard_normal(n_ir) * np.exp(-4.2 * np.linspace(0.0, 1.0, n_ir))
    ir = lowpass(ir, 5200.0, 2)
    ir /= np.abs(ir).sum() / 8.0
    y = signal.fftconvolve(x, ir, mode="full")[: len(x)]
    return x * (1.0 - wet) + y * wet


def main(path="output/sfx.wav"):
    left = np.zeros(N)
    right = np.zeros(N)

    amb = ambience()
    pan = 0.5 + 0.12 * np.sin(2 * np.pi * 0.09 * np.arange(N) / SR)
    left += amb * (1.0 - pan) * 1.35
    right += amb * pan * 1.35

    # --- passos: Lucas caminha 0.00-1.15 s (freq 1.95 -> passo a cada 0.256 s)
    steps = [0.02, 0.278, 0.536, 0.794, 1.052, 1.20, 1.30]
    for k, st in enumerate(steps):
        g = 0.85 if k < 5 else 0.5
        s = footstep(gain=g)
        # alternância suave de panorama (pé esquerdo/direito)
        p = 0.5 + (0.10 if k % 2 == 0 else -0.10)
        add(left, st, s, 1.0 - p)
        add(right, st, s, p)
    # Bia entra e para (2.2-3.3): 4 passos mais leves, panorâmica à direita
    for k, st in enumerate((2.30, 2.62, 2.94, 3.26)):
        s = footstep(gain=0.55, tap_hard=False)
        add(left, st, s, 0.35)
        add(right, st, s, 0.65)

    # --- whoosh discreto em cada corte + entrada
    for (t0, g) in ((0.0, 0.55), (2.20, 0.75), (4.80, 0.75), (7.60, 0.7)):
        w = whoosh(0.42, gain=g)
        add(left, max(0.0, t0 - 0.18), w, 1.0)
        add(right, max(0.0, t0 - 0.18), w, 0.9)

    # --- celular: notificação (ele vê a tela) + tap para apontar
    nb = notification(1.0)
    add(left, 1.62, nb, 0.8)
    add(right, 1.64, nb, 0.9)
    add(left, 3.34, tap(), 0.9)
    add(right, 3.34, tap(), 0.7)
    add(left, 4.10, tap(0.7), 0.6)
    add(right, 4.10, tap(0.7), 0.8)

    # --- impacto seco na freada
    im = impact()
    add(left, 1.14, im, 0.85)
    add(right, 1.15, im, 0.85)

    # --- sino discreto no plano 3
    ch = chime()
    add(left, 5.85, ch, 0.75)
    add(right, 5.90, ch, 0.75)

    left = reverb(left, wet=0.15)
    right = reverb(right, wet=0.17)

    mix = np.stack([left, right], axis=1)
    # normalização: pico em -1.6 dBFS (margem para o AAC)
    peak = np.max(np.abs(mix))
    mix *= (10 ** (-1.6 / 20.0)) / max(peak, 1e-9)
    # fade final curto
    f = int(0.25 * SR)
    mix[-f:] *= np.linspace(1.0, 0.0, f)[:, None]

    data = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    peak_db = 20 * np.log10(max(peak, 1e-9))
    print("WROTE %s  dur=%.3fs  sr=%d  ch=2  peak_raw=%.2f dBFS  peak_norm=-1.60 dBFS"
          % (path, N / SR, SR, peak_db))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "output/sfx.wav"))
