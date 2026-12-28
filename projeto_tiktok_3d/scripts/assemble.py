#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
assemble.py — loudnorm 2 passadas (-16 LUFS / -1,0 dBTP) + mux H.264/AAC
Resultado: out/final_10s.mp4 (1080x1920, 24 fps, 240 quadros, 10,000 s)
"""
import os, json, re, subprocess, wave, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FF = os.path.join(ROOT, "bin", "ffmpeg")
AUD = os.path.join(ROOT, "audio")
OUT = os.path.join(ROOT, "entrega")
VID = os.path.join(ROOT, "trabalho", "video_silent_1080.mp4")

def run(cmd, want_stderr=False):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-2500:]); raise SystemExit(1)
    return r.stderr if want_stderr else r.stdout

def stereo_dup(src, dst):
    with wave.open(src, "rb") as w:
        n = w.getnframes(); sr = w.getframerate()
        a = np.frombuffer(w.readframes(n), dtype=np.int16)
    st = np.repeat(a, 2)
    with wave.open(dst, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(st.tobytes())
    return sr, n

def loudnorm(src, dst):
    st = run([FF, "-y", "-hide_banner", "-nostats", "-i", src,
              "-af", "loudnorm=I=-16:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
             want_stderr=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", st, re.S)
    if not m:
        print(st[-1200:]); raise SystemExit("loudnorm parse fail")
    d = json.loads(m.group(0))
    print(f"  pass1: I={d['input_i']} TP={d['input_tp']} LRA={d['input_lra']} thresh={d['input_thresh']}")
    af = (f"loudnorm=I=-16:TP=-1.5:LRA=9:measured_I={d['input_i']}:measured_TP={d['input_tp']}:"
          f"measured_LRA={d['input_lra']}:measured_thresh={d['input_thresh']}:"
          f"offset={d['target_offset']}:linear=true")
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", src, "-af", af, "-ar", "48000", dst])
    return d

def probe(path):
    r = subprocess.run([FF, "-hide_banner", "-i", path], capture_output=True, text=True)
    st = r.stderr
    dur = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", st)
    secs = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3))
    vs = re.search(r"Video: (\w+) \((\w+)\).*?, (\d+)x(\d+).*?, ([\d.]+) fps", st)
    au = re.search(r"Audio: (\w+).*?, (\d+) Hz", st)
    return dict(duration=secs,
                vcodec=vs.group(1) if vs else None, pix=vs.group(2) if vs else None,
                w=int(vs.group(3)) if vs else 0, h=int(vs.group(4)) if vs else 0,
                fps=float(vs.group(5)) if vs else 0,
                acodec=au.group(1) if au else None, ar=int(au.group(2)) if au else 0,
                raw=st)

def measure_audio(path):
    """decodifica e mede RMS (dBFS), true peak e envelope por janela de 0,5 s."""
    tmp = os.path.join(AUD, "_meas.wav")
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "48000", tmp])
    with wave.open(tmp, "rb") as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    rms = float(np.sqrt(np.mean(a ** 2)) + 1e-12)
    peak = float(np.abs(a).max())
    env = []
    win = int(0.05 * 48000)
    for i in range(0, len(a) - win, win):
        env.append(float(np.sqrt(np.mean(a[i:i + win] ** 2))))
    env = np.array(env)
    return dict(rms_db=20 * np.log10(rms), peak_db=20 * np.log10(peak + 1e-9),
                dur=len(a) / 48000.0, env=env.tolist())

def main():
    raw = os.path.join(AUD, "mix_raw.wav")
    st = os.path.join(AUD, "mix_stereo.wav")
    norm = os.path.join(AUD, "mix_10s.wav")
    sr, n = stereo_dup(raw, st)
    print(f"  estéreo: {n} amostras @ {sr} Hz = {n/sr:.3f}s")
    loudnorm(st, norm)
    out = os.path.join(OUT, "final_10s.mp4")
    run([FF, "-y", "-hide_banner", "-loglevel", "error",
         "-i", VID, "-i", norm,
         "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-shortest", "-t", "10.000", "-movflags", "+faststart", out])
    p = probe(out)
    print(f"  FINAL: {p['duration']}s {p['w']}x{p['h']} {p['fps']}fps {p['vcodec']}/{p['pix']} audio={p['acodec']}@{p['ar']}")
    a = measure_audio(out)
    print(f"  audio: RMS={a['rms_db']:.2f} dBFS  peak={a['peak_db']:.2f} dB  dur={a['dur']:.3f}s")
    json.dump(dict(video=p, audio={k: a[k] for k in ('rms_db', 'peak_db', 'dur')}),
              open(os.path.join(AUD, "final_probe.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
