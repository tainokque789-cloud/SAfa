#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v2_audio.py — mix em camadas do filme v2 (10,0 s).

Camadas: VOZ (5 frases, uma por plano) + chuva + vento + motor/giro + atrito de
pneu + impacto grave + whoosh em cada corte. Ducking automático do bed sob a voz.
Saída: voice_only.wav, bed_only.wav, mix_10s.wav + narration_timing.json
Normalização final por loudnorm (I=-16 LUFS, TP=-1.5 dBTP) via ffmpeg.
"""
import json
import math
import os
import subprocess
import sys
import wave

import numpy as np

SR = 48000
DUR = 10.0
N = int(SR * DUR)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "trabalho")
FF = os.path.join(ROOT, "bin", "ffmpeg")

CUTS = [2.00, 4.00, 6.20, 8.20]
# início de cada frase = início do plano + folga (segundos)
PLACE = [
    ("seg1", 0.12, "P1 0,0-2,0 roda dianteira"),
    ("seg2", 2.12, "P2 2,0-4,0 lateral"),
    ("seg3", 4.14, "P3 4,0-6,2 derrapagem"),
    ("seg4", 6.30, "P4 6,2-8,2 impacto"),
    ("seg5", 8.32, "P5 8,2-10,0 retorno"),
]


# ----------------------------------------------------------------- util
def load_audio(path):
    p = subprocess.run([FF, "-v", "error", "-i", path, "-f", "f32le", "-ac", "1",
                        "-ar", str(SR), "-"], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode()[:400])
    return np.frombuffer(p.stdout, dtype=np.float32).astype(np.float64).copy()


def trim(x, rel_thr=0.02, pad=0.025):
    a = np.abs(x)
    if a.size == 0 or a.max() < 1e-7:
        return x
    idx = np.where(a > rel_thr * a.max())[0]
    s = max(0, idx[0] - int(pad * SR))
    e = min(len(x), idx[-1] + int(pad * SR))
    return x[s:e]


def write_wav(path, x, sr=SR):
    x = np.clip(x, -1.0, 1.0)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767.0).astype("<i2").tobytes())


def spectral(x, shape_fn):
    """filtra ruído por forma espectral (rfft)."""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    return np.fft.irfft(X * shape_fn(f), n)


def lp(f, fc, order=2):
    return 1.0 / np.sqrt(1.0 + (f / fc) ** (2 * order))


def hp(f, fc, order=2):
    return 1.0 / np.sqrt(1.0 + (fc / np.maximum(f, 1e-3)) ** (2 * order))


def band(f, lo, hi):
    return hp(f, lo, 2) * lp(f, hi, 2)


def env_from(x, block=48, atk_ms=4.0, rel_ms=180.0):
    """envelope em 1 kHz (max por bloco) + suavização one-pole, devolvido a 48 kHz."""
    m = (len(x) // block) * block
    b = np.abs(x[:m]).reshape(-1, block).max(axis=1)
    ka = math.exp(-1.0 / (1000.0 * atk_ms / 1000.0))
    kr = math.exp(-1.0 / (1000.0 * rel_ms / 1000.0))
    out = np.empty_like(b)
    g = 0.0
    for i in range(len(b)):
        v = b[i]
        c = ka if v > g else kr
        g = c * g + (1.0 - c) * v
        out[i] = g
    up = np.repeat(out, block)
    if len(up) < len(x):
        up = np.concatenate([up, np.full(len(x) - len(up), up[-1] if len(up) else 0.0)])
    return up


def smooth_curve(points, n=N):
    """interpolação suave (cosine) de uma lista [(t, v)] para n amostras."""
    ts = np.array([p[0] for p in points], float)
    vs = np.array([p[1] for p in points], float)
    t = np.linspace(0, DUR, n)
    return np.interp(t, ts, vs)


# ----------------------------------------------------------------- camadas
def layer_voice():
    """5 frases posicionadas; devolve mix + timing."""
    voice = np.zeros(N)
    timing = []
    for name, t0, desc in PLACE:
        x = trim(load_audio(os.path.join(OUT, "vo", name + ".mp3")))
        x = x / max(1e-6, np.abs(x).max())
        i0 = int(t0 * SR)
        i1 = min(N, i0 + len(x))
        voice[i0:i1] += x[: i1 - i0]
        timing.append(dict(seg=name, start=round(t0, 3),
                           dur=round((i1 - i0) / SR, 3), plan=desc))
    # fades de 8 ms para evitar cliques
    f = int(0.008 * SR)
    ramp = np.linspace(0, 1, f)
    for _, t0, _ in PLACE:
        i0 = int(t0 * SR)
        voice[i0:i0 + f] *= ramp
        i1 = min(N, i0 + int(1.6 * SR))
        voice[max(i0, i1 - f):i1] *= ramp[::-1][: max(0, i1 - max(i0, i1 - f))]
    return voice, timing


def layer_rain(rng):
    n = rng.standard_normal(N)
    body = spectral(n, lambda f: band(f, 900.0, 9000.0) * 0.55 + lp(f, 250.0) * 0.10)
    body /= np.abs(body).max() + 1e-9
    # gotas: transientes curtos e esparsos
    drops = np.zeros(N)
    for _ in range(520):
        i = rng.integers(0, N - 900)
        L = int(rng.integers(90, 340))
        t = np.arange(L) / SR
        f0 = rng.uniform(1600, 5200)
        drops[i:i + L] += np.sin(2 * np.pi * f0 * t) * np.exp(-t * rng.uniform(45, 110)) * rng.uniform(0.15, 0.55)
    drops = spectral(drops, lambda f: band(f, 1200.0, 8000.0))
    drops /= np.abs(drops).max() + 1e-9
    gust = 0.72 + 0.28 * np.sin(2 * np.pi * 0.21 * np.arange(N) / SR + 1.1)[:, None].ravel()
    return (body * 0.85 + drops * 0.42) * gust


def layer_wind(rng):
    n = rng.standard_normal(N)
    w = spectral(n, lambda f: lp(f, 420.0, 2) * hp(f, 45.0, 2))
    w /= np.abs(w).max() + 1e-9
    lfo = 0.55 + 0.45 * np.sin(2 * np.pi * 0.13 * np.arange(N) / SR + 0.4)
    return w * lfo


def layer_engine():
    t = np.arange(N) / SR
    # regime: sobe até a derrapagem, cai no impacto, recupera no fim
    spd = smooth_curve([(0.0, 0.42), (1.2, 0.55), (2.4, 0.72), (3.9, 0.94), (5.0, 1.0),
                        (6.15, 0.86), (6.30, 0.12), (7.2, 0.10), (8.2, 0.18), (9.2, 0.34), (10.0, 0.42)])
    f0 = 46.0 + 118.0 * spd
    ph = 2 * np.pi * np.cumsum(f0) / SR
    sig = np.zeros(N)
    for k, amp in ((1, 1.0), (2, 0.55), (3, 0.34), (4, 0.20), (6, 0.11), (9, 0.06)):
        sig += amp * np.sin(k * ph + 0.13 * k)
    sig *= 0.7 + 0.3 * np.sin(2 * np.pi * np.cumsum(f0 / 2.0) / SR)   # modulação de explosões
    sig = spectral(sig, lambda f: lp(f, 1400.0, 2) * hp(f, 28.0, 1))
    sig /= np.abs(sig).max() + 1e-9
    amp = 0.34 + 0.66 * spd
    return sig * amp


def layer_skid(rng):
    n = rng.standard_normal(N)
    s = spectral(n, lambda f: band(f, 700.0, 3800.0))
    s /= np.abs(s).max() + 1e-9
    t = np.arange(N) / SR
    e = smooth_curve([(0.0, 0.0), (3.95, 0.0), (4.25, 0.55), (4.9, 0.95), (5.6, 0.85),
                      (6.1, 0.45), (6.25, 0.0), (10.0, 0.0)])
    wob = 0.75 + 0.25 * np.sin(2 * np.pi * 7.3 * t + 0.6)
    return s * e * wob


def layer_impact(rng):
    out = np.zeros(N)
    for t0, gain, f_hi, f_lo, dec in ((6.20, 1.00, 110.0, 34.0, 5.5), (8.20, 0.42, 90.0, 40.0, 7.5)):
        L = int(1.5 * SR)
        i0 = int(t0 * SR)
        t = np.arange(L) / SR
        f = f_lo + (f_hi - f_lo) * np.exp(-t * 9.0)
        thud = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * dec)
        nz = rng.standard_normal(L) * np.exp(-t * 26.0) * 0.55
        nz = spectral(nz, lambda fr: lp(fr, 2600.0, 2) * hp(fr, 120.0, 2))
        hit = (thud * 0.95 + nz * 0.75) * gain
        i1 = min(N, i0 + L)
        out[i0:i1] += hit[: i1 - i0]
    return out


def layer_whoosh(rng):
    out = np.zeros(N)
    for t0, g in ((2.00, 0.55), (4.00, 0.60), (6.20, 0.75), (8.20, 0.60), (9.94, 0.40)):
        L = int(0.42 * SR)
        i0 = max(0, int((t0 - 0.22) * SR))
        n = rng.standard_normal(L)
        n = spectral(n, lambda f: band(f, 380.0, 5200.0))
        n /= np.abs(n).max() + 1e-9
        t = np.arange(L) / SR
        e = np.exp(-((t - 0.22) ** 2) / (2 * 0.085 ** 2))
        i1 = min(N, i0 + L)
        out[i0:i1] += (n * e)[: i1 - i0] * g
    return out


# ----------------------------------------------------------------- mix
def norm_peak(x, target=0.7):
    m = np.abs(x).max()
    return x * (target / m) if m > 1e-9 else x


def main():
    rng = np.random.default_rng(11)
    voice, timing = layer_voice()

    bed = (norm_peak(layer_rain(rng), 0.55) * 0.42 +
           norm_peak(layer_wind(rng), 0.55) * 0.30 +
           norm_peak(layer_engine(), 0.75) * 0.52 +
           norm_peak(layer_skid(rng), 0.70) * 0.42 +
           norm_peak(layer_impact(rng), 1.00) * 0.80 +
           norm_peak(layer_whoosh(rng), 0.60) * 0.55)

    # ducking: sidechain da voz (até -7.5 dB) com ataque 12 ms / liberação 280 ms
    e = env_from(voice, block=48, atk_ms=12.0, rel_ms=280.0)
    e = e / (e.max() + 1e-9)
    duck = 1.0 - 0.58 * np.clip(e * 1.55, 0, 1) ** 0.8
    bed_ducked = bed * duck

    v = norm_peak(voice, 0.92)
    bedf = norm_peak(bed_ducked, 0.62)
    mix = v * 1.00 + bedf * 0.62
    mix = norm_peak(mix, 0.89)

    write_wav(os.path.join(OUT, "voice_only.wav"), v)
    write_wav(os.path.join(OUT, "bed_only.wav"), bedf)
    raw = os.path.join(OUT, "mix_10s_raw.wav")
    write_wav(raw, mix)

    # loudnorm em DUAS PASSAGENS (medida -> aplicação), I=-15 LUFS, TP=-1.5 dBTP
    out = os.path.join(OUT, "mix_10s.wav")
    p = subprocess.run([FF, "-y", "-hide_banner", "-i", raw, "-af",
                        "loudnorm=I=-15:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True)
    txt = p.stderr.decode()
    j0 = txt.rindex("{"); j1 = txt.rindex("}") + 1
    m = json.loads(txt[j0:j1])
    af = (f"loudnorm=I=-15:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    p = subprocess.run([FF, "-y", "-v", "error", "-i", raw, "-af", af,
                        "-ar", str(SR), "-ac", "1", out], capture_output=True)
    if p.returncode != 0:
        print(p.stderr.decode()[:400]); sys.exit(1)
    print(f"loudnorm 2-pass: in={m['input_i']} LUFS -> I=-15 TP=-1.5")

    total_voice = sum(t["dur"] for t in timing)
    json.dump(dict(voice_segments=timing, voice_total_s=round(total_voice, 3),
                   cuts=CUTS, bed_layers=["rain", "wind", "engine", "skid", "impact", "whoosh"],
                   ducking_db=-7.5, target_lufs=-15.0, true_peak_dbtp=-1.5),
              open(os.path.join(OUT, "narration_timing.json"), "w"), indent=1)
    print(f"VOZ total {total_voice:.2f}s | frases: " +
          ", ".join(f"{t['seg']}@{t['start']:.2f}" for t in timing))
    print("mix ok ->", out)


if __name__ == "__main__":
    main()
