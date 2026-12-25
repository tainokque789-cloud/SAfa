"""Mixagem final 15 s, 48 kHz estéreo: voz neural (posicionada por cena) + SFX + cama com ducking (-14 dB sob a voz)."""
import numpy as np, wave, subprocess, os
SR = 48000; N = int(SR * 15.0)
IMG = os.popen("python3 -c \"import imageio_ffmpeg as i;print(i.get_ffmpeg_exe())\"").read().strip()
VO_DIR = "tmp/vo"; SFX = "tmp/sfx"

# acelera a fala final só o necessário para caber em 15 s (atempo 1.08 ~ +1,3 semitons, imperceptível)
subprocess.run([IMG, "-y", "-loglevel", "error", "-i", f"{VO_DIR}/vo_5.wav", "-filter:a", "atempo=1.08", f"{VO_DIR}/vo_5_fast.wav"], check=True)

def read_wav(p):
    with wave.open(p, "rb") as w:
        sr = w.getframerate(); ch = w.getnchannels(); raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32767.0
    if ch > 1: x = x.reshape(-1, ch).mean(1)
    if sr != SR:
        t_old = np.arange(len(x)) / sr; t_new = np.arange(int(len(x) * SR / sr)) / SR
        x = np.interp(t_new, t_old, x).astype(np.float32)
    return x

# início de cada fala (s): gancho em 0,10 s; re-gancho em 10,0 s; final em 11,40 s
clips = [("vo_1.wav", 0.10), ("vo_2.wav", 2.95), ("vo_3.wav", 6.20), ("vo_4.wav", 10.00), ("vo_5_fast.wav", 11.40)]
vo = np.zeros(N, dtype=np.float32)
for name, t0 in clips:
    x = read_wav(f"{VO_DIR}/{name}")
    i = int(t0 * SR); j = min(N, i + len(x))
    vo[i:j] += x[: j - i]
    print(f"{name}: start {t0:.2f}s dur {len(x)/SR:.2f}s end {t0 + len(x)/SR:.2f}s")
peak = np.max(np.abs(vo)); vo = vo / peak * 0.89  # pico de voz -1 dB antes da mixagem

sfx = np.load(f"{SFX}/sfx.npy")[:N]; bed = np.load(f"{SFX}/bed.npy")[:N]
# envelope de voz -> ducking de -14 dB (ganho 0,2) durante a fala, com suavização de ~60 ms
env = np.abs(vo)
k = int(0.06 * SR); env = np.convolve(env, np.ones(k * 4) / (k * 4), mode="same")
env = np.clip(env / (np.max(env) + 1e-9) * 5, 0, 1)  # 1 quando há fala
duck = 1.0 - 0.8 * env
mono = vo + 0.7 * sfx * duck + 0.5 * bed * duck
stereo = np.stack([mono, mono * 0.98])  # leve espacialização estéreo
pcm = (np.clip(stereo.T, -1, 1) * 32767).astype(np.int16)
with wave.open("tmp/mix_48k.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print("mix OK; peak", float(np.max(np.abs(stereo))))
