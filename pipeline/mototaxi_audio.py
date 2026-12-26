"""Audio mix for Mototáxi na chuva (90s): narration clips + procedural
music/SFX following the storyboard cues. Output /tmp/audio_moto.wav."""
import os
import subprocess
import wave

import numpy as np
import imageio_ffmpeg

SR = 44100
DUR = 90.0
N = int(SR * DUR)
SEGMENTS = [0, 5, 14, 23, 31, 38, 48, 58, 68, 77, 85, 90]
NARR_STARTS = [0.0, 14.0, 23.0, 31.0, 38.0, 48.0, 58.0, 68.0, 77.0, 85.0]
rng = np.random.default_rng(1234)


def decode_wav(path):
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw = subprocess.run([ff, '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1',
                          '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def wsola(x, rate):
    """Pitch-preserving time-scale by `rate` (length multiplier)."""
    if abs(rate - 1.0) < 1e-3:
        return x
    win = 2048
    hop_a = 512
    hop_s = max(64, int(hop_a * rate))
    w = np.hanning(win)
    out_len = int(len(x) * rate) + win
    out = np.zeros(out_len)
    norm = np.zeros(out_len)
    pos_a = 0.0
    pos_s = 0
    while pos_a + win < len(x) and pos_s + win < out_len:
        pa = int(pos_a)
        # search +-256 for best correlation with already-synthesized tail
        lo = max(0, pa - 256); hi = min(len(x) - win, pa + 256)
        ref = out[pos_s:pos_s + 512]
        best, bestv = pa, -1e18
        seg = x[lo:hi + 1]
        # vectorized-ish search on the last 512 samples of overlap
        if len(ref) == 512 and hi > lo:
            cands = np.stack([x[lo + i: lo + i + 512] for i in range(0, hi - lo + 1, 8)])
            vals = cands @ ref - 0.5 * (cands * cands).sum(axis=1)
            best = lo + int(np.argmax(vals)) * 8
        out[pos_s:pos_s + win] += x[best:best + win] * w
        norm[pos_s:pos_s + win] += w
        pos_s += hop_s
        pos_a = pos_s / rate
    nz = norm > 1e-6
    out[nz] /= norm[nz]
    return out[:int(len(x) * rate)]


def lp(x, fc, order=4):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    g = 1.0 / np.sqrt(1.0 + (f / max(fc, 1.0)) ** order)
    return np.fft.irfft(X * g, len(x))


def bp(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    g = 1.0 / np.sqrt(1.0 + (f / hi) ** 4) * 1.0 / np.sqrt(1.0 + (lo / np.maximum(f, 1e-6)) ** 4)
    return np.fft.irfft(X * g, len(x))


def seg_gain_table(table, ramp=0.35):
    g = np.empty(N)
    bounds = [0.0] + SEGMENTS[1:]
    for i, (t0, t1) in enumerate(zip(SEGMENTS[:-1], SEGMENTS[1:])):
        v = table[i]
        a, b = int(t0 * SR), int(t1 * SR)
        g[a:b] = v
    # smooth ramps at boundaries
    for tb in SEGMENTS[1:-1]:
        c = int(tb * SR)
        h = int(ramp * SR / 2)
        seg = np.linspace(g[c - h], g[c + h], 2 * h)
        # blend old->new with smootherstep
        u = np.linspace(0, 1, 2 * h)
        s = u * u * u * (u * (u * 6 - 15) + 10)
        g[c - h:c + h] = g[c - h] * (1 - s) + g[c + h] * s
    return g


def place(buf, sig, t0, gain=1.0):
    a = int(t0 * SR)
    b = min(N, a + len(sig))
    if a < N:
        buf[a:b] += sig[:b - a] * gain


def thump(buf, t0, freq=58.0, decay=0.16, gain=0.2):
    ln = int(SR * 0.6)
    tt = np.arange(ln) / SR
    sig = np.sin(2 * np.pi * freq * tt) * np.exp(-tt / decay)
    place(buf, sig, t0, gain)


def noise_burst(buf, t0, dur, gain, fc=800.0, kind='lp'):
    ln = int(SR * dur)
    x = rng.standard_normal(ln) * np.hanning(ln)
    if kind == 'lp':
        # short FFT filter
        X = np.fft.rfft(x); f = np.fft.rfftfreq(ln, 1.0 / SR)
        x = np.fft.irfft(X / np.sqrt(1 + (f / fc) ** 4), ln)
    place(buf, x, t0, gain)


# ------------------------------------------------------------------ narration --
narr = np.zeros(N)
missing = []
for i, st in enumerate(NARR_STARTS, start=1):
    path = f'/tmp/narration/clip{i:02d}.wav'
    if not os.path.exists(path):
        missing.append(i)
        print(f'clip{i:02d} MISSING - leaving gap at {st}s')
        continue
    sig = decode_wav(path)
    if i == 10:
        # must fit 85.0 -> 89.95
        want = 4.95 / (len(sig) / SR)
        if want < 0.98:
            sig = wsola(sig, want)
            print(f'clip10 wsola rate {want:.3f} -> {len(sig)/SR:.2f}s')
    place(narr, sig, st, 0.95)
    print(f'clip{i:02d} @ {st:.0f}s dur {len(sig)/SR:.2f}s peak {np.abs(sig).max():.3f}')

# ------------------------------------------------------------------ music bed --
t = np.arange(N) / SR
music = np.zeros(N)

CHORDS = [  # (root_midi, [intervals]) Am Am F C Dm Am F E Am F C G
    (45, [0, 3, 7, 12]), (45, [0, 3, 7, 12]), (41, [0, 4, 7, 12]), (48, [0, 4, 7, 12]),
    (50, [0, 3, 7, 12]), (45, [0, 3, 7, 12]), (41, [0, 4, 7, 12]), (40, [0, 4, 7, 11]),
    (45, [0, 3, 7, 12]), (41, [0, 4, 7, 12]), (48, [0, 4, 7, 12]), (43, [0, 4, 7, 12]),
]
def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)

chord_len = DUR / len(CHORDS)
for ci, (root, ivs) in enumerate(CHORDS):
    a = int(ci * chord_len * SR); b = int(min(N, (ci + 1) * chord_len * SR))
    tt = t[a:b] - t[a]
    env = np.minimum(tt / 1.8, 1.0) * np.minimum(np.maximum((chord_len - tt) / 1.8, 0.0), 1.0)
    env = np.clip(env, 0, 1) ** 0.7
    sig = np.zeros(b - a)
    for iv in ivs:
        f = mtof(root + iv)
        sig += np.sin(2 * np.pi * f * t[a:b] + ci) * 0.5
        sig += np.sin(2 * np.pi * f * 2 * t[a:b]) * 0.12
    sig += np.sin(2 * np.pi * mtof(root - 12) * t[a:b]) * 0.55
    music[a:b] += sig * env[None].ravel() if sig.ndim > 1 else sig * env
music = lp(music, 1400.0) * 0.30

# sub pulse (1 s beats, accelerating in seg 7 handled by heartbeat below)
pulse = np.zeros(N)
tb = 0.5
while tb < DUR:
    thump(pulse, tb, 55.0, 0.22, 0.10)
    tb += 1.0
music += pulse

# sparse piano plucks
plucks = np.zeros(N)
scale = [69, 72, 74, 76, 79, 81]
tp = 1.2
while tp < 88:
    if not (38 <= tp < 48):
        f = mtof(rng.choice(scale))
        ln = int(SR * 0.9)
        tt2 = np.arange(ln) / SR
        sig = (np.sin(2*np.pi*f*tt2) + 0.35*np.sin(4*np.pi*f*tt2)) * np.exp(-tt2/0.28)
        place(plucks, sig, tp, 0.055)
    tp += rng.uniform(1.1, 2.7)
music += plucks

# ------------------------------------------------------------------ rain bed ---
rain = lp(rng.standard_normal(N), 950.0)
rain = rain / (np.abs(rain).max() + 1e-9)
rain_g = seg_gain_table([0.16, 0.15, 0.13, 0.15, 0.14, 0.07, 0.15, 0.085, 0.08, 0.03, 0.04])
rain *= rain_g

# ------------------------------------------------------------------ SFX --------
sfx = np.zeros(N)
# thunder at 2.8s
noise_burst(sfx, 2.8, 2.6, 0.20, fc=140.0)
noise_burst(sfx, 2.8, 0.18, 0.10, fc=2500.0)
# phone dying blips
for t0, f0 in [(11.4, 880), (12.55, 660)]:
    ln = int(SR * 0.13)
    tt2 = np.arange(ln) / SR
    sig = np.sign(np.sin(2*np.pi*f0*tt2)) * np.hanning(ln)
    place(sfx, sig * 0.5, t0, 0.07)
# visor click + clunk at 15.1
noise_burst(sfx, 15.1, 0.05, 0.16, fc=3200.0)
thump(sfx, 15.13, 175.0, 0.06, 0.12)
# engine seg3 (23-31) ramp + seg6 (48-58) idle + seg7 (58-68) faint
def engine(t0, t1, f_start, f_end, gain):
    a, b = int(t0*SR), int(t1*SR)
    tt = t[a:b]
    f = np.linspace(f_start, f_end, b - a)
    phase = np.cumsum(f) / SR * 2 * np.pi
    sig = np.zeros(b - a)
    for k in range(1, 7):
        sig += np.sin(phase * k) / k
    sig = lp(sig, 750.0)
    env = np.minimum((tt - t0) / 0.4, 1.0) * np.minimum(np.maximum((t1 - tt) / 0.5, 0.0), 1.0)
    sig *= np.clip(env, 0, 1)
    sig *= (0.78 + 0.22 * np.sin(2 * np.pi * 9.0 * (tt - t0)))
    place(sfx, sig, t0, gain)
    # exhaust noise
    nb = lp(rng.standard_normal(b - a), 480.0)
    place(sfx, nb * np.clip(env, 0, 1), t0, gain * 0.35)

engine(23.0, 31.0, 68.0, 118.0, 0.16)
engine(48.0, 58.0, 62.0, 66.0, 0.10)
engine(58.0, 68.0, 55.0, 60.0, 0.05)
# engine lowpass whole-seg smoothing pass is skipped (raw saw already soft via harmonics)
# pass-by whooshes in seg3
for t0 in (25.4, 28.3):
    ln = int(SR * 1.1)
    x = bp(rng.standard_normal(ln), 280.0, 1300.0) * np.hanning(ln)
    place(sfx, x, t0, 0.13)
# intercom crackle seg4 + startle sting
ln = int(SR * 0.5)
tt2 = np.arange(ln) / SR
sting = (np.sin(2*np.pi*110*tt2) + np.sin(2*np.pi*116.5*tt2) + np.sin(2*np.pi*220*tt2)*0.5) * np.exp(-tt2/0.16)
place(sfx, sting, 31.22, 0.16)
tc = 31.4
while tc < 37.6:
    for _ in range(rng.integers(2, 6)):
        noise_burst(sfx, tc + rng.uniform(0, 0.12), 0.012, rng.uniform(0.05, 0.16), fc=5000.0)
        if rng.random() < 0.4:
            f0 = rng.uniform(1100, 1800)
            ln2 = int(SR*0.035); tt3 = np.arange(ln2)/SR
            place(sfx, np.sin(2*np.pi*f0*tt3) * np.hanning(ln2), tc, 0.05)
    tc += rng.uniform(0.5, 1.1)
# heartbeat seg7 accelerating 1.1 -> 2.0 Hz
th = 58.3
while th < 67.8:
    fr = 1.1 + 0.9 * (th - 58.0) / 10.0
    thump(sfx, th, 52.0, 0.14, 0.20)
    th += 1.0 / fr
# digging seg8: alternating shovel thuds ~0.85Hz, two phase-offset diggers
td = 68.35
k = 0
while td < 76.8:
    g = 0.20 if k % 2 == 0 else 0.13
    noise_burst(sfx, td, 0.10, g, fc=420.0)
    thump(sfx, td + 0.01, 72.0, 0.10, g * 0.8)
    noise_burst(sfx, td - 0.22, 0.13, g * 0.35, fc=1800.0)  # scrape before impact
    td += 1.0 / 0.85 / 2.0
    k += 1
# candle crackle seg9
place(sfx, lp(rng.standard_normal(int(SR*8)), 600.0) * 0.012, 77.0, 1.0)
for _ in range(70):
    noise_burst(sfx, rng.uniform(77.2, 84.8), 0.008, rng.uniform(0.03, 0.09), fc=6000.0)
# cheer seg10: swell + claps + bright chord
ln = int(SR * 5.0)
x = bp(rng.standard_normal(ln), 450.0, 1900.0)
env = np.minimum(np.arange(ln) / (SR * 0.9), 1.0) * np.exp(-np.maximum(np.arange(ln)/SR - 2.6, 0) / 1.6)
place(sfx, x * env, 85.0, 0.20)
tc = 85.3
while tc < 89.6:
    for _ in range(3):
        noise_burst(sfx, tc + rng.uniform(0, 0.07), 0.03, rng.uniform(0.06, 0.13), fc=2600.0)
    tc += rng.uniform(0.3, 0.7)
bright = np.zeros(N)
for f0 in [261.6, 329.6, 392.0, 523.3]:
    bright += np.sin(2 * np.pi * f0 * t)
bright = lp(bright, 2200.0) * 0.05
seg_mask = (t >= 85.0).astype(float)
seg_mask = np.convolve(seg_mask, np.ones(int(SR*0.6))/int(SR*0.6), mode='same')
music += bright * seg_mask

# segment music/rain duck extras
mus_g = seg_gain_table([1.0, 1.0, 0.9, 0.9, 0.85, 0.35, 0.85, 0.75, 0.8, 0.9, 1.15])
sfx_g = seg_gain_table([1.0, 1.0, 1.0, 1.1, 1.2, 0.7, 1.0, 1.1, 1.2, 1.0, 1.2])

# narration ducking (moving-average envelope via cumsum)
env = np.abs(narr)
ker = int(SR * 0.35)
cs = np.concatenate([[0.0], np.cumsum(env)])
ma = (cs[ker:] - cs[:-ker]) / ker
ma = np.pad(ma, (ker // 2, len(env) - len(ma) - ker // 2), mode='edge')
duck = 1.0 - 0.58 * np.clip(ma * 3.2, 0.0, 1.0)

mix = narr * 0.95 + (music * mus_g + sfx * sfx_g) * duck + rain * (0.45 + 0.55 * duck)
mix = np.tanh(mix * 0.92)
peak = np.abs(mix).max()
mix *= 0.89 / max(peak, 1e-9)
print(f'mix peak {peak:.3f} -> rms {np.sqrt((mix**2).mean()):.4f} missing clips: {missing}')

pcm = np.clip(mix, -1, 1)
pcm16 = (pcm * 32767).astype(np.int16)
with wave.open('/tmp/audio_moto.wav', 'wb') as wf:
    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes(pcm16.tobytes())
print('wrote /tmp/audio_moto.wav', os.path.getsize('/tmp/audio_moto.wav'))
for i in range(11):
    a, b = int(SEGMENTS[i]*SR), int(SEGMENTS[i+1]*SR)
    segp = mix[a:b]
    print(f'seg{i} [{SEGMENTS[i]}-{SEGMENTS[i+1]}s] rms {np.sqrt((segp**2).mean()):.3f} peak {np.abs(segp).max():.3f}')
