# -*- coding: utf-8 -*-
"""Montagem de audio (48 kHz estereo):
 - narracao (TTS por linha) remontada com pausas -> trilha principal
 - cama musical procedural (pad Am-F-C-G) + SFX (sparkle/dawn/whoosh/chime)
 - mini filme: musica periodica de 20 s com crossfade de 0,25 s na emenda
 - limite final: pico <= -1,2 dBFS (soft-clip + normalizacao), sem clipping
Saidas: work/audio_main.wav, work/audio_mini.wav, work/timeline.json
"""
import os, sys, json, wave
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script_main import LINES

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "..", "work")
SR = 48000
PRE = 0.15      # pre-roll antes da 1a fala
GAP = 0.35      # pausa entre falas
TAIL = 0.9      # cauda apos a ultima fala
rng = np.random.default_rng(7)

def resample_fft(x, sr_from, sr_to):
    x = np.asarray(x, dtype=np.float64)
    n2 = int(round(len(x) * sr_to / sr_from))
    if n2 == len(x):
        return x.copy()
    X = np.fft.rfft(x)
    Y = np.zeros(n2 // 2 + 1, dtype=complex)
    m = min(len(X), len(Y))
    Y[:m] = X[:m]
    return np.fft.irfft(Y, n2) * (n2 / len(x))

def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate(); n = w.getnframes()
        raw = w.readframes(n)
    return np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0, sr

def write_stereo(path, y):
    y = np.clip(y, -1.0, 1.0)
    inter = np.empty((len(y), 2), dtype="<i2")
    inter[:, 0] = (y[:, 0] * 32767).astype("<i2")
    inter[:, 1] = (y[:, 1] * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(inter.tobytes())

def fft_filter(x, kind, fc, q_fc2=None):
    """Filtro na magnitude (LP/HP/banda gaussiano) via FFT."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    if kind == "lp":
        H = 1.0 / (1.0 + (f / fc) ** 2)
    elif kind == "hp":
        H = 1.0 / (1.0 + (fc / np.maximum(f, 1e-6)) ** 2)
    elif kind == "bp":
        H = np.exp(-0.5 * ((np.log2(np.maximum(f, 1e-6) / fc)) / 0.9) ** 2)
    else:
        H = np.ones_like(f)
    return np.fft.irfft(X * H, len(x))

def env_ad(n, sr, attack, release):
    e = np.ones(n)
    a = int(attack * sr); r = int(release * sr)
    if a > 0:
        e[:a] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a))
    if r > 0:
        e[-r:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r))
    return e

CHORDS = {  # raiz, terca, quinta (Hz)
    "Am": [110.00, 130.81, 164.81],
    "F":  [87.31, 110.00, 130.81],
    "C":  [130.81, 164.81, 196.00],
    "G":  [98.00, 123.47, 146.83],
}
PROG = ["Am", "F", "C", "G"]

def pad_chord(name, dur, sr=SR, detune=0.0):
    n = int(dur * sr)
    t = np.arange(n) / sr
    y = np.zeros(n)
    for f in CHORDS[name]:
        ff = f * (1.0 + detune)
        y += np.sin(2 * np.pi * ff * t) + 0.32 * np.sin(2 * np.pi * 2 * ff * t) + 0.10 * np.sin(2 * np.pi * 3 * ff * t)
        y += 0.16 * np.sin(2 * np.pi * 2 * ff * t + 0.7)  # brilho oitava
    y /= len(CHORDS[name])
    y *= env_ad(n, sr, 0.9, 0.9)
    y *= 0.88 + 0.12 * np.sin(2 * np.pi * 0.13 * t + detune * 997.0)
    return y

def music_track(total_dur, chord_dur=4.0):
    """Pad estereo (L/R com detune oposto) em loop de progressao."""
    n = int(np.ceil(total_dur / chord_dur)) + 1
    L = np.zeros(int((n * chord_dur + 2) * SR)); R = np.zeros_like(L)
    for i in range(n):
        name = PROG[i % 4]
        segL = pad_chord(name, chord_dur + 1.2, detune=-0.0012)
        segR = pad_chord(name, chord_dur + 1.2, detune=+0.0012)
        s0 = int(i * chord_dur * SR)
        L[s0:s0 + len(segL)] += segL * 0.5
        R[s0:s0 + len(segR)] += segR * 0.5
    m = lambda y: fft_filter(y[:int(total_dur * SR)], "lp", 2600)
    return m(L), m(R)

def pluck(freq, dur=0.45, sr=SR, gain=1.0):
    n = int(dur * sr); t = np.arange(n) / sr
    y = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * 2 * freq * t)) * np.exp(-t * 9.0)
    return y * gain

def sfx(kind, at, into_L, into_R):
    n0 = int(at * SR)
    def add(sig, gain=1.0, pan=0.0):
        m = len(sig)
        if n0 + m > len(into_L):
            sig = sig[:len(into_L) - n0]; m = len(sig)
        if m <= 0: return
        gL = gain * (1.0 - 0.35 * max(pan, 0)); gR = gain * (1.0 - 0.35 * max(-pan, 0))
        into_L[n0:n0 + m] += sig * gL; into_R[n0:n0 + m] += sig * gR
    if kind == "sparkle":
        dur = 0.5; t = np.arange(int(dur * SR)) / SR
        f = 1300 * np.exp(t * 3.2)
        sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.0)
        add(sig, 0.20)
        add(sig * np.sin(2 * np.pi * 2600 * t), 0.10)
    elif kind == "whoosh":
        dur = 1.5; t = np.arange(int(dur * SR)) / SR
        noise = rng.standard_normal(len(t))
        sig = fft_filter(noise, "bp", 900) * env_ad(len(t), SR, 0.45, 0.5)
        add(sig, 0.55)
    elif kind == "dawn":
        dur = 1.6; t = np.arange(int(dur * SR)) / SR
        noise = rng.standard_normal(len(t))
        sig = fft_filter(noise, "lp", 1400) * env_ad(len(t), SR, 0.7, 0.6)
        add(sig, 0.16)
    elif kind == "chime":
        for j, fr in enumerate([1318.5, 1568.0, 2093.0]):
            s0 = n0  # placeholder (usa add com offset manual abaixo)
            seg = pluck(fr, 0.6, gain=0.16)
            m = min(len(seg), len(into_L) - n0 - int(j * 0.13 * SR))
            o = n0 + int(j * 0.13 * SR)
            into_L[o:o + m] += seg[:m]; into_R[o:o + m] += seg[:m] * 0.9

def finalize(yL, yR, peak_db=-1.2):
    yL = np.tanh(yL * 1.08) / 1.08; yR = np.tanh(yR * 1.08) / 1.08
    pk = max(np.abs(yL).max(), np.abs(yR).max(), 1e-9)
    g = (10 ** (peak_db / 20)) / pk
    return yL * g, yR * g, 20 * np.log10(pk)

def db(x): return 20 * np.log10(max(x, 1e-12))

# ---------------- VIDEO PRINCIPAL ----------------
with open(os.path.join(WORK, "tts", "durations.json"), encoding="utf-8") as f:
    TTS = json.load(f)

timeline = []
t = PRE
for i, rec in enumerate(TTS["lines"]):
    x, sr = read_wav(rec["wav"])
    x48 = resample_fft(x, sr, SR)
    timeline.append(dict(index=i, start=t, end=t + len(x48) / SR, dur=len(x48) / SR, wav=rec["wav"]))
    t += len(x48) / SR + GAP
total_main = timeline[-1]["end"] + TAIL
print(f"[audio] duracao total do video principal: {total_main:.2f}s ({len(timeline)} falas)")

narrL = np.zeros(int(total_main * SR)); narrR = np.zeros_like(narrL)
for tl in timeline:
    x, sr = read_wav(tl["wav"]); x48 = resample_fft(x, sr, SR)
    s0 = int(tl["start"] * SR)
    narrL[s0:s0 + len(x48)] += x48; narrR[s0:s0 + len(x48)] += x48
# ganho da narracao: pico pre-mix em -4 dB
g_narr = (10 ** (-4 / 20)) / max(np.abs(narrL).max(), 1e-9)
narrL *= g_narr; narrR *= g_narr
rms_narr = np.sqrt(np.mean(narrL ** 2))
print(f"[audio] narracao: pico={db(np.abs(narrL).max()):.1f} dBFS rms={db(rms_narr):.1f} dBFS")

musL, musR = music_track(total_main, chord_dur=4.0)
rms_mus = np.sqrt(np.mean(musL ** 2)) + 1e-12
g_mus = (rms_narr * 10 ** (-21 / 20)) / rms_mus  # cama ~21 dB abaixo da narracao (RMS)
musL *= g_mus; musR *= g_mus
print(f"[audio] musica: rms alvo={db(rms_narr)-21:.1f} dBFS ganho={db(g_mus):.1f} dB")

mixL = narrL + musL; mixR = narrR + musR
for tl, line in zip(timeline, LINES):
    if line.get("sfx"):
        sfx(line["sfx"], tl["start"] + (0.45 if line["sfx"] == "sparkle" else 0.0), mixL, mixR)
        print(f"[audio] SFX {line['sfx']} em t={tl['start']:.2f}s")

finL, finR, pk_pre = finalize(mixL, mixR, -1.2)
print(f"[audio] mix principal: pico pre-normalizacao={pk_pre:.1f} dB -> final {db(max(np.abs(finL).max(), np.abs(finR).max())):.2f} dBFS")
write_stereo(os.path.join(WORK, "audio_main.wav"), np.column_stack([finL, finR]))

# ---------------- MINI FILME 20 s EM LOOP ----------------
TOTAL_MINI = 20.25  # 20 s + 0,25 s de material p/ crossfade da emenda
musL, musR = music_track(TOTAL_MINI, chord_dur=5.0)
# arpejo suave (plucks a cada 0,5 s, tons do acorde em 2 oitavas acima)
arpL = np.zeros(int(TOTAL_MINI * SR)); arpR = np.zeros_like(arpL)
pat = [0, 1, 2, 1]
for k in range(int(TOTAL_MINI / 0.5)):
    chord = PROG[(k // 10) % 4]
    fr = CHORDS[chord][pat[k % 4]] * 4.0
    seg = pluck(fr, 0.4, gain=0.10)
    o = int(k * 0.5 * SR); m = min(len(seg), len(arpL) - o)
    arpL[o:o + m] += seg[:m]; arpR[o:o + m] += seg[:m] * 0.92
# brisa: ruido de EXATOS 20 s filtrado circularmente (FFT) + LFO de 20 s ->
# componente exatamente periodica; estendida com copia dos primeiros 0,25 s.
n20 = int(20.0 * SR)
tt20 = np.arange(n20) / SR
noise20 = rng.standard_normal(n20)
breath20 = fft_filter(noise20, "lp", 700) * (0.55 + 0.45 * np.sin(2 * np.pi * tt20 / 20.0))
breath20 *= 0.05 / (np.abs(breath20).max() + 1e-9)
breath = np.concatenate([breath20, breath20[:int(0.25 * SR)]])
miniL = musL * 0.9 + arpL + breath
miniR = musR * 0.9 + arpR + breath * 0.9
# recorta exatos 20 s e aplica crossfade de 0,25 s na emenda (ultimos 0,25 <-> primeiros 0,25)
N20 = int(20.0 * SR); NX = int(0.25 * SR)
yL = miniL[:N20].copy(); yR = miniR[:N20].copy()
w = np.linspace(0, 1, NX)
# crossfade com o material de continuacao x[20s:20.25s]: no loop, o salto vale
# |x[0.25s-] - x[0]| = passo normal (sem clique), pois x e 20s-periodico.
yL[-NX:] = miniL[N20 - NX:N20] * (1 - w) + miniL[N20:N20 + NX] * w
yR[-NX:] = miniR[N20 - NX:N20] * (1 - w) + miniR[N20:N20 + NX] * w
# micro-correcao final: forca y[-1]==y[0] (rampa quadratica nos ultimos 0,25 s,
# amplitude <= |delta| ~0,05 -> inaudivel) => salto circular = 0 por construcao.
for yy in (yL, yR):
    delta = yy[-1] - yy[0]
    yy[-NX:] -= delta * (np.arange(NX) / NX) ** 2
finL, finR, pk_pre = finalize(yL, yR, -1.2)
print(f"[audio] mini: pico final {db(max(np.abs(finL).max(), np.abs(finR).max())):.2f} dBFS (crossfade 0,25s aplicado)")
write_stereo(os.path.join(WORK, "audio_mini.wav"), np.column_stack([finL, finR]))

with open(os.path.join(WORK, "timeline.json"), "w", encoding="utf-8") as f:
    json.dump(dict(pre=PRE, gap=GAP, tail=TAIL, total_main=total_main, lines=timeline), f, ensure_ascii=False, indent=2)
print("[audio] timeline.json gravado; wavs principais prontos")
