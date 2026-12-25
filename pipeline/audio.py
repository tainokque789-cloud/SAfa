"""Procedural soundtrack: 15s pop groove at 126 BPM (Am F C G).

Synthesized with NumPy: kick, hats, clap, bass, pluck melody w/ echo, pads,
crystal arp sparkle (6.6-9.0s) and finale impact. Written as stereo WAV.
"""
import sys
import wave
import numpy as np

sys.path.insert(0, __file__.rsplit('/', 1)[0])
from constants import BPM, DURATION

SR = 48000
TWO_PI = 2 * np.pi


def env_decay(n, tau):
    t = np.arange(n) / SR
    return np.exp(-t / tau)


def kick(dur=0.24):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 45 + 110 * np.exp(-t * 22)
    ph = TWO_PI * np.cumsum(f) / SR
    return np.sin(ph) * env_decay(n, 0.075) * 0.95


def hat(dur=0.055, bright=1.0):
    n = int(dur * SR)
    x = np.random.default_rng(3).standard_normal(n)
    x = np.diff(np.concatenate([[0], x])) * bright  # crude high-pass
    return x * env_decay(n, 0.018) * 0.35


def clap(dur=0.22):
    n = int(dur * SR)
    x = np.random.default_rng(5).standard_normal(n)
    x = np.diff(np.concatenate([[0], x]))
    e = np.zeros(n)
    for start, g in [(0, 1.0), (int(0.012 * SR), 0.7), (int(0.024 * SR), 0.85)]:
        e[start:] += g * env_decay(n - start, 0.055)
    return x * e * 0.5


def saw_note(freq, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ph = TWO_PI * freq * t
    out = np.zeros(n)
    for k in range(1, 9):
        out += np.sin(ph * k) / k
    return out * (2 / np.pi)


def pluck(freq, dur=0.32):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.sin(TWO_PI * freq * t) + 0.45 * np.sin(TWO_PI * freq * 2 * t) + 0.15 * np.sin(TWO_PI * freq * 3 * t)
    e = np.exp(-t / 0.11)
    e *= np.minimum(t * 120, 1)  # click-free attack
    return x * e * 0.5


def lowpass(x, a=0.16):
    y = np.zeros_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a * (x[i] - acc)
        y[i] = acc
    return y


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# Am F C G  (roots as midi)
CHORDS = [
    (45, [57, 60, 64]),   # Am: A2, A C E
    (41, [53, 57, 60]),   # F:  F2, F A C
    (48, [55, 60, 64]),   # C:  C3... root C2=36 too low for bass phone speakers; use C3? keep groove: G2 line
    (43, [55, 59, 62]),   # G:  G2, G B D
]
CHORDS[2] = (48 - 12, [55, 60, 64])  # C2 root 36... use 48/2? set root 36+12=48? We'll just use 36+12=48 -> C3 bass octave up ok
CHORDS[2] = (48, [55, 60, 64])

# melody: 2-bar loop over Am pentatonic-ish (midi), 8th notes, 0 = rest
MELODY = [69, 0, 72, 74, 0, 76, 74, 72, 69, 0, 67, 69, 0, 74, 72, 0,
          77, 0, 76, 72, 74, 0, 72, 69, 71, 0, 69, 72, 0, 74, 0, 0]


def synthesize():
    dur = DURATION
    N = int(dur * SR)
    L = np.zeros(N); Rr = np.zeros(N)
    beat = 60.0 / BPM
    bar = beat * 4
    eighth = beat / 2

    def add(sig, at, gain=1.0, pan=0.0):
        i0 = int(at * SR)
        i1 = min(N, i0 + len(sig))
        if i0 >= N or i1 <= i0:
            return
        gL = gain * np.cos((pan + 1) * np.pi / 4)
        gR = gain * np.sin((pan + 1) * np.pi / 4)
        LF = L[i0:i1]; RF = Rr[i0:i1]
        m = i1 - i0
        L[i0:i1] = LF + sig[:m] * gL
        Rr[i0:i1] = RF + sig[:m] * gR

    n_bars = int(np.ceil(dur / bar))
    kick_s = kick(); hat_s = hat(); hat_o = hat(0.09, 1.3); clap_s = clap()
    for b in range(int(dur / beat) + 1):
        t = b * beat
        if t >= dur:
            break
        add(kick_s, t, 0.95)
        if b % 2 == 1:
            add(clap_s, t, 0.8, pan=0.08)
        add(hat_o, t + beat / 2, 0.7)          # offbeat open-ish hat
    for e in range(int(dur / eighth) + 1):
        t = e * eighth
        if t >= dur:
            break
        if e % 2 == 0:
            add(hat_s, t, 0.5, pan=-0.15)
    # bass + pads per bar
    for bar_i in range(n_bars):
        root, chord = CHORDS[bar_i % 4]
        t0 = bar_i * bar
        # bass 8ths: root pattern
        pat = [0, 0, 12, 0, 0, 7, 0, 12]
        for e in range(8):
            f = midi_hz(root + pat[e])
            s = lowpass(saw_note(f, eighth * 0.92), 0.14) * env_decay(int(eighth * 0.92 * SR), 0.16) * 1.4
            add(s, t0 + e * eighth, 0.5)
        # pad chord (whole bar, soft)
        for m in chord:
            s = (saw_note(midi_hz(m) * 1.003, bar) + saw_note(midi_hz(m) * 0.997, bar)) * 0.5
            s = lowpass(s, 0.05)
            envp = np.minimum(np.arange(len(s)) / (0.35 * SR), 1) * np.minimum((len(s) - np.arange(len(s))) / (0.35 * SR), 1)
            add(s * envp, t0, 0.10, pan=0.25 if m % 2 else -0.25)
        # melody loop (2 bars)
        if bar_i % 2 == 0:
            for e in range(16):
                m = MELODY[e]
                if m == 0:
                    continue
                s = pluck(midi_hz(m))
                pan = 0.35 * np.sin(e * 0.9)
                add(s, t0 + e * eighth, 0.85, pan=pan)
                add(s, t0 + e * eighth + beat * 0.75, 0.28, pan=-pan)  # echo
    # crystal arp sparkle 6.6-9.0s: fast ascending arp
    arp_notes = [81, 84, 88, 91, 96, 91, 88, 84]
    for i, m in enumerate(arp_notes):
        t = 6.6 + i * 0.30
        if t < dur - 0.4:
            add(pluck(midi_hz(m), 0.5), t, 0.55, pan=0.4 * np.cos(i))
    # finale impact at 13.3
    crash = np.random.default_rng(8).standard_normal(int(0.8 * SR))
    crash = np.diff(np.concatenate([[0], crash])) * env_decay(len(crash), 0.25)
    add(crash, 13.30, 0.35)
    add(kick_s, 13.30, 1.0)
    add(pluck(midi_hz(81), 0.6), 13.32, 0.7)
    add(pluck(midi_hz(88), 0.6), 13.48, 0.6)

    x = np.stack([L, Rr], axis=1)
    # gentle master glue: soft clip
    x = np.tanh(x * 1.15)
    # fades
    fi = int(0.06 * SR); fo = int(0.45 * SR)
    x[:fi] *= np.linspace(0, 1, fi)[:, None]
    x[-fo:] *= np.linspace(1, 0, fo)[:, None]
    peak = np.max(np.abs(x))
    if peak > 0:
        x *= 0.89 / peak
    return x


def write_wav(path):
    x = synthesize()
    pcm = np.clip(x * 32767, -32768, 32767).astype(np.int16)
    with wave.open(path, 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return path


if __name__ == '__main__':
    p = sys.argv[1] if len(sys.argv) > 1 else '/tmp/audio.wav'
    write_wav(p)
    print('wrote', p)
