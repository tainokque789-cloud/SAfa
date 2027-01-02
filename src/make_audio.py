"""make_audio.py — Narração neural PT-BR (Piper VITS, voz masculina faber) + SFX sintetizados.

Etapas:
1. Sintetiza 7 segmentos de fala (janelas da spec) com Piper (CPU).
2. Apara silêncios das bordas e ajusta duração por segmento (atempo, pitch preservado).
3. Monta timeline de voz de 20s e extrai tempos por palavra (proporcional por caracteres)
   -> audio/words.json (legenda karaokê palavra-por-palavra).
4. Sintetiza SFX (numpy): ambiente urbano, whoosh (whip tilt), estalo metálico (suporte),
   vento da queda.
5. Mix voice+sfx -> loudnorm -14 LUFS / TP -1.5 -> audio/mix.wav (+relatório volumedetect).

Uso: .venv/bin/python src/make_audio.py
"""
import json, math, os, subprocess, sys, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.path.join(ROOT, "bin", "ffmpeg")
MODEL = os.path.join(ROOT, "models/tts/pt_BR-faber-medium.onnx")
SR = 22050
DUR = 20.0

# (inicio, fim, texto_falado, texto_legenda, length_scale)
# Nota: seg1 encurtado ("pelas ruas de" removido) + ritmo mais rápido p/ caber no hook de 2s
# sem atropelar o seg2; seg2 começa em 2.15s (whip tilt). Resto conforme spec.
SEGMENTS = [
    (0.0,  2.35, "E se tu tivesse andando pelas ruas de São Paulo e, do nada...", "E se tu tivesse andando pelas ruas de São Paulo e do nada", 0.88),
    (2.35, 5.5,  "...um ar-condicionado caísse na tua cabeça?", "um ar-condicionado caísse na tua cabeça", 1.02),
    (5.5,  8.5,  "O Vitor só tava passando na calçada.", "O Vitor só tava passando na calçada", 0.95),
    (8.5,  12.5, "Dez andares acima, dois caras faziam a manutenção da máquina.", "Dez andares acima dois caras faziam a manutenção da máquina", 0.95),
    (12.5, 15.5, "Daí o suporte soltou da parede.", "Daí o suporte soltou da parede", 0.95),
    (15.5, 17.5, "Trinta e cinco quilos no ar.", "Trinta e cinco quilos no ar", 0.95),
    (17.5, 20.0, "No primeiro segundo, ela já tá a trinta e cinco por hora.", "No primeiro segundo ela já tá a trinta e cinco por hora", 0.90),
]

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("CMD FAIL:", " ".join(cmd[:6]), "...\n", r.stderr[-1500:])
        sys.exit(1)
    return r

def read_wav(path):
    with wave.open(path, "rb") as w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1: a = a.reshape(-1, ch).mean(axis=1)
    return a, sr

def write_wav(path, samples, sr=SR):
    samples = np.clip(samples, -1, 1)
    pcm = (samples * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())

def synth_segment(text, out_path, length_scale=0.95):
    """Síntese neural Piper VITS (CPU). Voz masculina pt_BR faber.
    API piper_tts >=1.2: synthesize(text, syn_config) -> Iterable[AudioChunk]."""
    from piper import SynthesisConfig
    voice = synth_segment._voice
    cfg = SynthesisConfig(length_scale=length_scale, sentence_silence=0.12)
    chunks = list(voice.synthesize(text, cfg))
    audio = np.concatenate([np.asarray(c.audio_float_array, dtype=np.float32) for c in chunks])
    if np.max(np.abs(audio)) > 2.0:  # defensivo: escala int16 em float
        audio = audio / 32768.0
    write_wav(out_path, audio)

def trim_and_fit(in_path, out_path, target_dur):
    """Trim bordas + atempo se exceder alvo. Retorna duração final (s)."""
    # trim leading/trailing silence
    tmp = out_path + ".trim.wav"
    run([FF, "-y", "-v", "error", "-i", in_path,
         "-af", "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.04,areverse,"
                "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.04,areverse",
         "-ar", str(SR), tmp])
    a, sr = read_wav(tmp)
    dur = len(a) / sr
    factor = 1.0
    if dur > target_dur and target_dur > 0.3:
        factor = min(dur / target_dur, 1.45)
    if factor > 1.01:
        run([FF, "-y", "-v", "error", "-i", tmp, "-af", f"atempo={factor:.4f}", "-ar", str(SR), out_path])
    else:
        run([FF, "-y", "-v", "error", "-i", tmp, "-ar", str(SR), out_path])
    a2, sr2 = read_wav(out_path)
    return len(a2) / sr2, factor

# ---------------- SFX sintetizados (numpy) ----------------
def brown_noise(n, rng):
    x = rng.standard_normal(n).astype(np.float32)
    y = np.cumsum(x); y -= np.convolve(y, np.ones(64)/64, mode="same")
    y *= 0.9 / (np.max(np.abs(y)) + 1e-9)
    return y

def bandpass_noise(n, sr, rng, f0, f1, q=6):
    """Ruído filtrado por ressonadores simples (sweep f0->f1)."""
    x = rng.standard_normal(n).astype(np.float32)
    out = np.zeros(n, dtype=np.float32)
    # dois ressonadores em série via recursão vetorizada por blocos: usa filtros IIR simples com lfilter manual lento demais;
    # aproximação: modula por diferença de médias móveis (passa-altas) * senoide portadora suavizada -> banda audível.
    t = np.arange(n) / sr
    f = np.linspace(f0, f1, n)
    carrier = np.sin(2*np.pi*np.cumsum(f)/sr)
    # remove DC local p/ simular banda
    xhp = x - np.convolve(x, np.ones(17)/17, mode="same")
    out = xhp * (0.35 + 0.65*np.abs(carrier))
    return out.astype(np.float32)

def make_sfx():
    rng = np.random.default_rng(42)
    n = int(DUR * SR)
    t = np.arange(n) / SR
    sfx = brown_noise(n, rng) * 0.10
    # "carros" distantes: bumps lentos no ambiente
    for c in (1.2, 6.5, 11.0, 16.8):
        i0 = int(c*SR); L = int(1.6*SR)
        env = np.sin(np.linspace(0, math.pi, L))**2
        sfx[i0:i0+L] += brown_noise(L, rng) * env * 0.10
    # whoosh whip-tilt (2.05–2.75s)
    i0, L = int(2.3*SR), int(0.75*SR)
    env = np.sin(np.linspace(0, math.pi, L))**1.5
    sfx[i0:i0+L] += bandpass_noise(L, SR, rng, 500, 3200) * env * 0.55
    # whoosh curto no corte zenital (3.4s)
    i0, L = int(3.55*SR), int(0.35*SR)
    env = np.sin(np.linspace(0, math.pi, L))**2
    sfx[i0:i0+L] += bandpass_noise(L, SR, rng, 900, 2400) * env * 0.30
    # estalos metálicos do suporte: 12.65, 13.9, 15.15 (crackle crescente)
    for c, g in ((12.65, 0.5), (13.9, 0.75), (15.15, 1.0)):
        i0 = int(c*SR)
        for f, ga, tau in ((2100, 0.5, 0.10), (3200, 0.32, 0.06), (780, 0.4, 0.22)):
            L = int(0.5*SR); tt = np.arange(L)/SR
            sig = np.sin(2*np.pi*f*tt) * np.exp(-tt/tau) * ga * g
            sfx[i0:i0+L] += sig.astype(np.float32)
        L = int(0.12*SR); tt = np.arange(L)/SR
        click = rng.standard_normal(L) * np.exp(-tt/0.03) * 0.8 * g
        sfx[i0:i0+L] += click.astype(np.float32)
    # queda: vento crescente 15.5–20s
    i0 = int(15.5*SR); L = n - i0
    env = np.linspace(0.08, 1.0, L)**1.4
    sfx[i0:i0+L] += bandpass_noise(L, SR, rng, 700, 1900) * env * 0.42
    # whoosh de descolamento em 15.6
    i0, L = int(15.55*SR), int(0.5*SR)
    env = np.sin(np.linspace(0, math.pi, L))**2
    sfx[i0:i0+L] += bandpass_noise(L, SR, rng, 1200, 500) * env * 0.35
    return np.clip(sfx, -1, 1)

def main():
    os.makedirs(os.path.join(ROOT, "audio"), exist_ok=True)
    from piper import PiperVoice
    synth_segment._voice = PiperVoice.load(MODEL)
    print("Piper voice sample_rate:", synth_segment._voice.config.sample_rate)

    timeline = np.zeros(int(DUR*SR), dtype=np.float32)
    words = []
    for idx, (t0, t1, spoken, caption, ls) in enumerate(SEGMENTS):
        raw = os.path.join(ROOT, f"audio/seg{idx+1}_raw.wav")
        fit = os.path.join(ROOT, f"audio/seg{idx+1}.wav")
        synth_segment(spoken, raw, ls)
        target = (t1 - t0) - 0.30  # folga p/ respiro entre cenas
        dur, factor = trim_and_fit(raw, fit, target)
        a, sr = read_wav(fit)
        start = int((t0 + 0.08) * SR)
        timeline[start:start+len(a)] += a
        # tempos por palavra: proporcional ao nº de caracteres da palavra (+espaço)
        ws = caption.split()
        weights = np.array([len(w)+1 for w in ws], dtype=np.float64)
        weights = weights / weights.sum()
        cur = t0 + 0.08
        for w, wt in zip(ws, weights):
            wd = dur * float(wt)
            words.append({"seg": idx+1, "word": w, "start": round(cur, 3), "end": round(cur+wd, 3)})
            cur += wd
        print(f"seg{idx+1}: janela {t0}-{t1}s dur={dur:.2f}s atempo={factor:.2f} palavras={len(ws)}")

    write_wav(os.path.join(ROOT, "audio/voice_timeline.wav"), timeline)
    with open(os.path.join(ROOT, "audio/words.json"), "w", encoding="utf-8") as f:
        json.dump({"segments": [{"start": s[0], "end": s[1]} for s in SEGMENTS], "words": words}, f, ensure_ascii=False, indent=1)
    print("words.json:", len(words), "palavras")

    sfx = make_sfx()
    write_wav(os.path.join(ROOT, "audio/sfx.wav"), sfx)
    print("sfx.wav ok", f"{len(sfx)/SR:.1f}s")

    # Mix: voz principal (1.0) + sfx (-11 dB ~ x0.28) -> loudnorm -14 LUFS TP -1.5 -> mix.wav
    mix_out = os.path.join(ROOT, "audio/mix.wav")
    run([FF, "-y", "-v", "error",
         "-i", os.path.join(ROOT, "audio/voice_timeline.wav"),
         "-i", os.path.join(ROOT, "audio/sfx.wav"),
         "-filter_complex", "[1:a]volume=0.28[s];[0:a][s]amix=inputs=2:duration=first:normalize=0,"
                            "loudnorm=I=-14:TP=-1.5:LRA=8:linear=true[out]",
         "-map", "[out]", "-ar", "44100", "-ac", "2", mix_out])
    r = run([FF, "-i", mix_out, "-af", "volumedetect", "-f", "null", "/dev/null"])
    for line in (r.stderr or "").splitlines():
        if "volume" in line or "max_volume" in line or "mean_volume" in line:
            print(line.strip())
    r = run([FF, "-i", mix_out, "-af", "loudnorm=I=-14:TP=-1.5:LRA=8:print_format=json", "-f", "null", "/dev/null"])
    print("loudnorm stats (input_* medidos):")
    for line in (r.stderr or "").splitlines():
        if any(k in line for k in ("input_i", "input_tp", "input_lra", "input_thresh")):
            print(" ", line.strip())
    r = run([FF, "-i", mix_out, "-af", "astats=metadata=1:reset=0", "-f", "null", "/dev/null"])
    peaks = [l.strip() for l in (r.stderr or "").splitlines() if "Peak level" in l or "RMS level" in l]
    for l in peaks[:4]: print(l)

if __name__ == "__main__":
    main()
