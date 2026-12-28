"""Mistura final: trilha (loop 10,0 s) + narração encaixada nos blocos + ducking."""
import wave
import numpy as np

SR = 48000
N = SR * 10

VO = [
    ("out/audio/vo1.wav", 0.30),
    ("out/audio/vo2.wav", 3.35),
    ("out/audio/vo3.wav", 5.15),
    ("out/audio/vo4.wav", 7.72),
]


def read_wav(p):
    w = wave.open(p)
    n = w.getnframes()
    x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    ch = w.getnchannels()
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    return x, w.getframerate()


def trim(x, rel=0.02, pad=0.02):
    a = np.abs(x)
    idx = np.nonzero(a > a.max() * rel)[0]
    if len(idx) == 0:
        return x
    p = int(pad * SR)
    return x[max(idx[0] - p, 0): idx[-1] + p]


def place(buf, x, t0, gain=1.0):
    i0 = int(t0 * SR)
    n = min(len(x), len(buf) - i0)
    buf[i0:i0 + n] += x[:n] * gain
    return i0, i0 + n


if __name__ == "__main__":
    music, msr = read_wav("out/audio/music.wav")
    assert msr == SR
    if music.ndim == 1:
        music = np.stack([music, music], 1)
    voice = np.zeros(N, np.float32)
    env_voice = np.zeros(N, np.float32)
    info = []
    for path, t0 in VO:
        x, sr = read_wav(path)
        assert sr == SR, (path, sr)
        x = trim(x)
        x = x - x.mean()
        g = 0.90 / (np.max(np.abs(x)) + 1e-9) * 0.62
        a, b = place(voice, x, t0, g)
        info.append((path, round(t0, 2), round(t0 + len(x) / SR, 2)))
        # envelope para ducking
        seg = np.zeros(N, np.float32)
        seg[a:b] = np.abs(x[:b - a]) * g
        k = np.hanning(int(0.06 * SR))
        k /= k.sum()
        env_voice += np.convolve(seg, k, mode="same")

    env = np.clip(env_voice / (env_voice.max() + 1e-9), 0, 1)
    env = np.clip(env * 2.2, 0, 1)
    duck = 1.0 - 0.62 * env
    # abre espaço de 250 Hz a 4 kHz na trilha sob a voz (equalização simples)
    bed = music * duck[:, None]

    mix = bed + voice[:, None] * 1.0
    # limitador suave
    th, knee = 0.80, 0.16
    a = np.abs(mix)
    lim = np.where(a < th, a, th + knee * (1 - np.exp(-(a - th) / knee)))
    mix = np.sign(mix) * lim
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.89

    out = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    with wave.open("out/audio/final.wav", "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(out.tobytes())

    print("narração:")
    for p, a0, b0 in info:
        print(f"  {p}  {a0:5.2f}s -> {b0:5.2f}s")
    print("pico final", round(float(np.max(np.abs(mix))), 3),
          "| pico últimos 200ms", round(float(np.max(np.abs(mix[-int(0.2*SR):]))), 3),
          "| pico primeiros 200ms", round(float(np.max(np.abs(mix[:int(0.2*SR)]))), 3))
