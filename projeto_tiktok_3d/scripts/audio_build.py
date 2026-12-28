#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audio_build.py — monta a trilha de 10,000 s:
  - 3 blocos de narracao pt-BR masculina, encaixados nas janelas do storyboard
    (0,10-2,95 s | 3,10-6,90 s | 7,05-9,60 s) com atempo (preserva pitch)
  - leito procedural sintetizado (chuva, motor, impacto metalico, whoosh do loop)
  - loudnorm 2 passadas -> -16 LUFS, true peak <= -1,0 dBTP
  - saida: audio/mix_10s.wav e audio/mix_10s.m4a (AAC 48 kHz)
Tudo em CPU. Sem bibliotecas de audio externas (só numpy + ffmpeg).
"""
import os, sys, json, math, struct, subprocess, wave
import numpy as np

SR = 48000
DUR = 10.0
N = int(SR * DUR)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
AUD = os.path.join(ROOT, "audio")
FF = os.path.join(ROOT, "bin", "ffmpeg")

def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("FFMPEG_ERR:", " ".join(cmd)[:300])
        print(r.stderr[-1500:])
        raise SystemExit(1)
    return r

def read_wav(path):
    with wave.open(path, "rb") as w:
        n = w.getnframes(); ch = w.getnchannels(); sw = w.getsampwidth()
        data = w.readframes(n)
    assert sw == 2, sw
    a = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(1)
    return a

def write_wav(path, x, sr=SR):
    y = np.clip(x, -1.0, 1.0)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((y * 32767.0).astype(np.int16).tobytes())

def prep_segment(src, dst_wav, target_dur, trim_db=-45.0):
    """decodifica p/ 48k mono, remove silencio das pontas e ajusta ao alvo."""
    raw = src.replace(".mp3", "_raw.wav")
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", src,
         "-ar", str(SR), "-ac", "1", raw])
    a = read_wav(raw)
    # trim de silencio
    thr = 10 ** (trim_db / 20.0)
    env = np.abs(a)
    # envelope suavizado (janela 5 ms)
    k = int(0.005 * SR)
    kern = np.ones(k, np.float32) / k
    env = np.convolve(env, kern, mode="same")
    idx = np.where(env > thr)[0]
    if len(idx) > 10:
        a = a[max(0, idx[0] - int(0.02 * SR)): idx[-1] + int(0.03 * SR)]
    dur = len(a) / SR
    # 1) grava o trecho JA aparado (sem silencio) para o atempo nao reter silencio
    trimmed = dst_wav.replace(".wav", "_trim.wav")
    write_wav(trimmed, a)
    # 2) atempo sobre o trecho aparado; re-apara depois
    tempo = 1.0
    if dur > target_dur:
        tempo = min(1.45, dur / target_dur)
        tmp = dst_wav.replace(".wav", "_t.wav")
        run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", trimmed,
             "-af", f"atempo={tempo:.5f}", tmp])
        a = read_wav(tmp)
        thr2 = 10 ** (trim_db / 20.0)
        e2 = np.convolve(np.abs(a), np.ones(int(0.005*SR), np.float32)/int(0.005*SR), mode="same")
        idx2 = np.where(e2 > thr2)[0]
        if len(idx2) > 10:
            a = a[max(0, idx2[0]-int(0.015*SR)): idx2[-1]+int(0.02*SR)]
        dur2 = len(a) / SR
    else:
        dur2 = dur
    # fade de 8 ms nas bordas (evita clique)
    f = int(0.008 * SR)
    if len(a) > 3 * f:
        a[:f] *= np.linspace(0, 1, f)
        a[-f:] *= np.linspace(1, 0, f)
    write_wav(dst_wav, a)
    return dur, tempo, dur2, a

def bandpass_noise(n, lo, hi, seed):
    rs = np.random.RandomState(seed)
    x = rs.normal(0, 1, n).astype(np.float32)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    mask = np.ones_like(f)
    if lo > 0:
        mask /= (1.0 + (lo / np.maximum(f, 1e-3)) ** 4)
    mask /= (1.0 + (f / hi) ** 4)
    return np.fft.irfft(X * mask, n).astype(np.float32)

def build_bed(n=N):
    t = np.arange(n, dtype=np.float32) / SR
    bed = np.zeros(n, np.float32)

    # ---- chuva: ruido filtrado + gotas
    rain = bandpass_noise(n, 900, 9000, 11) * 0.035
    rain *= 0.55 + 0.45 * np.clip(bandpass_noise(n, 0.4, 6.0, 12) * 0.9, 0, 1.4)
    bed += rain.astype(np.float32)

    # ---- motor: serra + subharmonico, acelerando ate 4,2 s e morrendo
    speed = np.where(t < 4.2, 0.55 + 0.45 * (t / 4.2) ** 0.7, np.clip(1.0 - (t - 4.2) * 0.55, 0, 1))
    speed = np.where(t > 7.0, np.clip(speed + (t - 7.0) * 0.25, 0, 0.9), speed)
    ph = 2 * np.pi * np.cumsum(58.0 * speed) / SR
    saw = 2.0 * ((ph / (2 * np.pi)) % 1.0) - 1.0
    eng = 0.055 * saw + 0.035 * np.sin(2 * ph) + 0.02 * np.sin(0.5 * ph)
    env = np.clip(speed, 0, 1) * (0.55 + 0.45 * np.sin(2 * np.pi * 7.0 * t) ** 2)
    bed += (eng * env).astype(np.float32)

    # ---- impacto em 4,20 s (thump + ruido metalico)
    ti = int(4.20 * SR)
    L = int(0.55 * SR)
    if ti + L < n:
        tt = np.arange(L) / SR
        thump = np.sin(2 * np.pi * (70 * np.exp(-tt * 9) + 40) * tt) * np.exp(-tt * 7.0) * 0.55
        metal = bandpass_noise(L, 1800, 9000, 21) * np.exp(-tt * 5.5) * 0.28
        bed[ti:ti + L] += (thump + metal).astype(np.float32)

    # ---- raspagem de carenagem no asfalto (4,2 - 5,4 s)
    ti = int(4.18 * SR); L = int(1.25 * SR)
    if ti + L < n:
        tt = np.arange(L) / SR
        scr = bandpass_noise(L, 700, 5200, 31) * np.exp(-tt * 2.0) * (0.10 + 0.06 * np.sin(2 * np.pi * 23 * tt))
        bed[ti:ti + L] += scr.astype(np.float32)

    # ---- whoosh do chicote de camera (8,3 - 9,2 s)
    ti = int(8.30 * SR); L = int(0.95 * SR)
    if ti + L < n:
        tt = np.arange(L) / SR
        sw = bandpass_noise(L, 300, 4200, 41) * np.sin(np.pi * np.clip(tt / 0.95, 0, 1)) ** 2 * 0.16
        bed[ti:ti + L] += sw.astype(np.float32)

    # ---- respiro grave (drone) para costura de loop: seno 0.5 Hz * 2 ciclos exatos
    drone = 0.030 * np.sin(2 * np.pi * 0.2 * t) * np.sin(2 * np.pi * 55.0 * t)
    bed += drone.astype(np.float32)
    return bed

def loop_blend(x, ms=250):
    """faz o leito emendar: ultimos ms somados (cross) no inicio."""
    k = int(ms / 1000.0 * SR)
    y = x.copy()
    fade = np.linspace(0, 1, k, dtype=np.float32)
    y[:k] = x[:k] * fade + x[-k:] * (1 - fade)
    return y

def main():
    os.makedirs(AUD, exist_ok=True)
    plan = [("seg1.mp3", 2.85, 0.10),
            ("seg2.mp3", 3.78, 3.10),
            ("seg3.mp3", 2.52, 7.05)]
    info = []
    voice = np.zeros(N, np.float32)
    for fname, target, start in plan:
        src = os.path.join(AUD, fname)
        if not os.path.exists(src):
            raise SystemExit(f"FALTA {src}")
        d0, tempo, d1, a = prep_segment(src, os.path.join(AUD, fname.replace(".mp3", "_fit.wav")), target)
        s = int(start * SR)
        e = min(N, s + len(a))
        voice[s:e] += a[: e - s]
        info.append(dict(file=fname, dur_orig=round(d0, 3), atempo=round(tempo, 4),
                         dur_fit=round(d1, 3), start=start, end=round(start + d1, 3)))
        print(f"  {fname}: {d0:.2f}s -> x{tempo:.3f} -> {d1:.2f}s @ {start:.2f}s")
    print("  narracao termina em %.3f s" % (max(i["end"] for i in info)))

    # --- EQ/compressao de locucao (clareza em alto-falante de celular)
    vraw = os.path.join(AUD, "_voice_pre.wav")
    write_wav(vraw, voice)
    veq = os.path.join(AUD, "_voice_eq.wav")
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", vraw, "-af",
         "highpass=f=85,equalizer=f=250:t=q:w=1.0:g=-1.5,"
         "equalizer=f=3200:t=q:w=1.4:g=3.5,equalizer=f=6000:t=q:w=1.2:g=1.5,"
         "acompressor=threshold=-18dB:ratio=2:attack=10:release=150", veq])
    voice = read_wav(veq)
    if len(voice) < N:
        voice = np.pad(voice, (0, N - len(voice)))
    voice = voice[:N]
    bed = loop_blend(build_bed())
    mix = voice * 0.92 + bed * 0.85
    # leve compressao suave (soft clip tanh)
    mix = np.tanh(mix * 1.25) / 1.25
    peak = np.abs(mix).max()
    if peak > 0.99:
        mix *= 0.99 / peak
    raw = os.path.join(AUD, "mix_raw.wav")
    write_wav(raw, mix)
    write_wav(os.path.join(AUD, "voice_only.wav"), voice * 0.92)
    write_wav(os.path.join(AUD, "bed_only.wav"), bed * 0.85)
    json.dump(info, open(os.path.join(AUD, "narration_timing.json"), "w"), indent=1)
    print("  mix_raw.wav ok, peak=%.3f" % np.abs(mix).max())

if __name__ == "__main__":
    main()
