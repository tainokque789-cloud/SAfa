"""SFX procedurais (48 kHz, mono float32 -> WAV): whoosh, impacto, tique, glitch, pouso e cama ambiente."""
import numpy as np, wave, os
SR = 48000
DUR = 15.0
N = int(SR * DUR)
rng = np.random.default_rng(7)
OUT = "tmp/sfx"
os.makedirs(OUT, exist_ok=True)

def env_exp(n, k): return np.exp(-np.arange(n) / SR * k)

def place(buf, sig, t):
    i = int(t * SR)
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i]

def whoosh(dur=0.45, f0=300, f1=3000):
    n = int(dur * SR); t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    # passa-banda com sweep (IIR simples)
    out = np.zeros(n); y1 = y2 = 0.0
    for i in range(n):
        f = f0 + (f1 - f0) * (i / n) ** 2
        a = np.exp(-2 * np.pi * f / SR)
        y1 = (1 - a) * noise[i] + a * y1
        y2 = (1 - a) * y1 + a * y2
        out[i] = y2
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    return out / (np.max(np.abs(out)) + 1e-9) * env * 0.5

def impact(dur=0.6):
    n = int(dur * SR); t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * 880 * t) * np.exp(-t * 9) + 0.5 * np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 14)
    click = rng.standard_normal(n) * np.exp(-t * 80)
    return (0.6 * tone + 0.4 * click) * 0.55

def tick(dur=0.03):
    n = int(dur * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 180) + 0.2 * rng.standard_normal(n) * np.exp(-t * 300)) * 0.22

def glitch(dur=0.35):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.sign(np.sin(2 * np.pi * 70 * t * (1 + 2 * t))) * 0.5 + rng.standard_normal(n) * 0.25
    s = np.round(s * 6) / 6  # bitcrush
    return s * np.exp(-t * 6) * 0.45

def landing(dur=0.9):
    n = int(dur * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 220 * t) * np.exp(-t * 5) * 0.4 + np.sin(2 * np.pi * 623 * t) * np.exp(-t * 9) * 0.25 + rng.standard_normal(n) * np.exp(-t * 40) * 0.2) * 0.8

def bed():
    # pad escuro de cyberpunk: duas senoides lentas + filtro de ruído de chuva
    t = np.arange(N) / SR
    pad = 0.5 * np.sin(2 * np.pi * 55 * t) + 0.35 * np.sin(2 * np.pi * 82.5 * t + 0.6) + 0.2 * np.sin(2 * np.pi * 110.5 * t)
    lfo = 0.6 + 0.4 * np.sin(2 * np.pi * 0.1 * t)
    rain = np.convolve(rng.standard_normal(N), np.ones(64) / 64, mode="same") * 1.5
    return pad * lfo * 0.05 + rain * 0.03

sfx = np.zeros(N)
# gancho: impacto em 0,00 s e whoosh em 0,30 s
place(sfx, impact(), 0.00)
place(sfx, whoosh(), 0.30)
# transições de corte: 2,80 / 6,00 / 9,20 / 12,40 s
for t in [2.80, 6.00, 9.20, 12.40]:
    place(sfx, whoosh(0.35, 500, 4000) * 0.7, t - 0.12)
# tiques de catraca do parafuso 6,0–9,2 s a cada 0,4 s
for t in np.arange(6.4, 9.2, 0.4):
    place(sfx, tick(), t)
# glitch no re-gancho 10,0 s
place(sfx, glitch(), 10.00)
# pouso do drone 14,8 s
place(sfx, landing(), 14.82)
# cama ambiente
music = bed()
mix_sfx = sfx
np.save(f"{OUT}/sfx.npy", mix_sfx.astype(np.float32))
np.save(f"{OUT}/bed.npy", music.astype(np.float32))

def write_wav(path, x):
    x = np.clip(x, -1, 1)
    pcm = (x * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
write_wav(f"{OUT}/sfx.wav", mix_sfx)
write_wav(f"{OUT}/bed.wav", music)
print("SFX OK", N, "samples; peak sfx", float(np.max(np.abs(mix_sfx))), "peak bed", float(np.max(np.abs(music))))
