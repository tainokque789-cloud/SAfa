"""Audio final (Metodo D procedural OU mixagem se TTS neural existir).
Musica orquestral simples (pad+pluck+bass) + SFX por evento. Peak master = -1.5 dB.
Narracao neural FALHA esta declarada em work/tts_log.txt (Metodo D nunca e' PASS de voz)."""
import math, os, wave
import numpy as np

SR = 44100; DUR = 24.0; N = int(SR * DUR)
rng = np.random.default_rng(42)
stereo = np.zeros((N, 2))

def add_tone(freq, t0, dur, amp, kind="sine", pan=0.0, attack=0.01, decay_tau=None):
    i0 = int(t0 * SR); i1 = min(N, int((t0 + dur) * SR))
    if i1 <= i0: return
    t = np.arange(i1 - i0) / SR
    env = np.minimum(1.0, t / max(attack, 1e-4))
    if decay_tau: env *= np.exp(-t / decay_tau)
    if kind == "pluck":
        sig = np.sin(2*np.pi*freq*t) + 0.45*np.sin(4*np.pi*freq*t) + 0.18*np.sin(6*np.pi*freq*t)
    elif kind == "bass":
        sig = np.sin(2*np.pi*freq*t) + 0.25*np.sin(4*np.pi*freq*t)
    else:
        sig = np.sin(2*np.pi*freq*t) + 0.35*np.sin(2*np.pi*freq*t*2.001)
    sig = sig * env * amp
    gl = math.sqrt((1-pan)/2); gr = math.sqrt((1+pan)/2)
    stereo[i0:i1, 0] += sig * gl; stereo[i0:i1, 1] += sig * gr

def add_noise_sweep(t0, dur, amp, f_lo=300, f_hi=1400):
    i0 = int(t0 * SR); i1 = min(N, int((t0+dur)*SR)); L = i1-i0
    t = np.arange(L)/SR
    freq = np.linspace(f_lo, f_hi, L)
    phase = 2*np.pi*np.cumsum(freq)/SR
    env = np.sin(np.pi*np.arange(L)/L)**2
    sig = (np.sin(phase)*0.5 + rng.standard_normal(L)*0.5) * env * amp
    stereo[i0:i1, 0] += sig*0.8; stereo[i0:i1, 1] += sig*0.8

# --- progressao Am - F - C - G (2.143s/compasso a 112bpm), loop volta a Am ---
CHORDS = [("Am", 110.00, [220.00, 261.63, 329.63]), ("F", 87.31, [174.61, 220.00, 261.63]),
          ("C", 130.81, [261.63, 329.63, 392.00]), ("G", 98.00, [196.00, 246.94, 293.66])]
BAR = 60/112*4
melody_steps = [0, 2, 4, 5, 4, 2, 1, 2, 0, 2, 4, 5, 7, 5, 4, 2, 0, 2, 4, 5, 4, 2, 1, 2, 4, 2, 0, 1, 2, -1, -1, -1]
PENTA = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00, 1046.50, 1174.66]
for bar in range(12):
    name, root, triad = CHORDS[bar % 4]
    t0 = bar * BAR
    for f in triad:  # pad
        add_tone(f, t0, BAR*1.05, 0.055, "sine", pan=-0.15, attack=0.35)
    for b in range(8):  # baixo pulsante
        add_tone(root, t0 + b*BAR/8, BAR/8*0.9, 0.11, "bass", attack=0.008)
    for s_idx in range(8):
        step = melody_steps[(bar*8+s_idx) % len(melody_steps)]
        if step >= 0:
            base = root * 4 * 2**0  # regiao aguda relativa
            f = PENTA[step] * (0.5 if bar % 4 == 3 else 1.0)
            add_tone(f, t0 + s_idx*BAR/8, 0.32, 0.075, "pluck", pan=0.18*((s_idx % 3)-1), attack=0.004, decay_tau=0.16)

# --- SFX por evento do roteiro/cenas ---
for tb in (3, 6, 9, 12, 15, 18, 21):   # interrupcoes de padrao a cada 3s
    add_noise_sweep(tb, 0.35, 0.10)
for f, dt in [(1318.5, 0), (1568.0, 0.09), (2093.0, 0.18)]:  # sparkle: bola cai (11s)
    add_tone(f, 11.0 + dt, 0.5, 0.07, "pluck", attack=0.003, decay_tau=0.22)
add_tone(65.0, 21.4, 0.6, 0.28, "bass", attack=0.005, decay_tau=0.18)  # thud: jarro no portao
add_noise_sweep(23.0, 0.5, 0.14, 500, 2400)                              # whoosh do flash-loop
for f in (220.0, 261.63, 329.63):                                       # resolucao p/ Am (loop)
    add_tone(f, 23.45, 0.55, 0.06, "sine", attack=0.05)

# --- voz neural se existir (Metodo B/C) -> mixa por cima com ducking simples ---
voice_path = "work/voice_piper.wav"
if os.path.exists(voice_path):
    import subprocess, json
    ff = subprocess.check_output([".venv/bin/python", "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"]).decode().strip()
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", voice_path, "-ar", "44100", "-ac", "2", "work/voice_norm.wav"], check=True)
    with wave.open("work/voice_norm.wav") as w:
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)/32768.0
        ch = w.getnchannels(); raw = raw.reshape(-1, ch)
        if ch == 1: raw = np.repeat(raw, 2, axis=1)
    L = min(N, len(raw)); stereo[:L] *= 0.35; stereo[:L] += raw[:L]
    print("VOICE MIXED:", voice_path)
else:
    print("VOICE: nenhuma narracao neural (Metodo D) — musica+SFX apenas; legenda carrega o roteiro")

# --- loop: crossfade fim->inicio (0,3s) + master peak -1.5 dB ---
xf = int(0.3*SR)
head = stereo[:xf].copy()
w = np.linspace(0, 1, xf)[:, None]
stereo[:xf] = head*(1-w) + stereo[-xf:]*w
stereo[-xf:] = stereo[-xf:]*(1-w)
peak = np.max(np.abs(stereo))
target = 10**(-1.5/20)
stereo *= (target/peak)
stereo[:int(0.12*SR)] *= np.linspace(0, 1, int(0.12*SR))[:, None]
out = (np.clip(stereo, -1, 1)*32767).astype(np.int16)
with wave.open("work/audio_final.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
print(f"WROTE work/audio_final.wav peak_dB={20*math.log10(float(np.max(np.abs(out)))/32768):.2f} (alvo -1.5)")
