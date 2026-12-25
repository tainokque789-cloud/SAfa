"""sub_build.py — legendas palavra-a-palavra (ASS estilizado, karaokê por \kf).
Chama Whisper (base, CPU) nas faixas de voz já medidas para pegar o tempo de
cada palavra; como fallback usa a distribuição uniforme dentro da linha.
Saída: subtitles/captions.ass (1080x1920), fonte DejaVu Sans Bold.
"""
import json, os, subprocess, sys

ROOT = "/home/user/SAfa"
VO_OFF = 0.30
W, H = 1080, 1920
PY = f"{ROOT}/.venv-asr/bin/python"




def run_whisper():
    """roda o autovisual-whisper sobre cada WAV e devolve {id: [(word,t0,t1)]}"""
    script = f"""
import json
from faster_whisper import WhisperModel
import autovisual_whisper_base as awb
model = WhisperModel(awb.model_path(), compute_type="int8", device="cpu")
out = {{}}
for i in range(1, 11):
    p = rf"{ROOT}/audio/vo/line_{{i:02d}}.wav"
    segs, info = model.transcribe(p, language="pt", word_timestamps=True, vad_filter=True)
    words = []
    for seg in segs:
        for w in seg.words or []:
            words.append([w.word.strip().lower(), round(float(w.start), 2), round(float(w.end), 2)])
    out[i] = words
json.dump(out, open(r"{ROOT}/subtitles/words_raw.json", "w"), ensure_ascii=False)
print("OK", len(out))
"""
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = f"{ROOT}/tools/stublibs"
    r = subprocess.run([PY, "-c", script], capture_output=True, text=True, env=env, timeout=1200)
    print("whisper:", r.stdout.strip(), r.stderr.strip()[-300:])
    if r.returncode != 0:
        return None
    with open(f"{ROOT}/subtitles/words_raw.json") as f:
        return json.load(f)


def normalize(words, line_start, line_end, canonical):
    """Alinhar palavras do ASR ao roteiro; lacunas por interpolação entre vizinhos."""
    canon = canonical.replace(",", "").replace("…", "").replace(".", "").split()
    n = len(canon)

    def uniform():
        dur = max(0.2, line_end - line_start)
        return [(w, line_start + dur * i / n, line_start + dur * (i + 1) / n) for i, w in enumerate(canon)]

    if not words or len(words) < max(1, n // 2):
        return uniform()
    DIG = {"0": "zero", "1": "um", "2": "dois", "3": "tres", "4": "quatro",
           "5": "cinco", "6": "seis", "7": "sete", "8": "oito", "9": "nove"}

    def key(w):
        w = w.lower().strip()
        if w in DIG:
            return DIG[w]
        return "".join(c for c in w if c.isalnum())

    wt = [(key(w), t0, t1) for w, t0, t1 in words]
    times = [None] * n
    j = 0
    for i, cw in enumerate(canon):
        ck = key(cw)
        for k in range(j, min(len(wt), j + 3)):
            if wt[k][0] == ck or (len(ck) >= 3 and wt[k][0].startswith(ck[:3])) \
                    or (len(wt[k][0]) >= 3 and ck.startswith(wt[k][0][:3])):
                times[i] = (wt[k][1], wt[k][2]); j = k + 1; break
    # preenchimento: entre o fim da palavra anterior e o início da seguinte
    for i in range(n):
        if times[i] is not None:
            continue
        p_start = p_end = line_start
        for q in range(i - 1, -1, -1):
            if times[q] is not None:
                p_start, p_end = times[q]; break
        n_start = line_end
        for q in range(i + 1, n):
            if times[q] is not None:
                n_start = times[q][0]; break
        if n_start - p_end < 0.05:      # token fundido (ex.: "elicopias"): janela no fim dele
            t1 = p_end
            t0 = max(p_start + 0.05, t1 - 0.25)
        else:
            t0 = (p_end + n_start) / 2
            t1 = min(line_end, t0 + 0.18)
        times[i] = (t0, t1)
    # monotonicidade de inícios + duração mínima/máxima
    res = []
    prev_t0 = line_start
    for i, w in enumerate(canon):
        t0, t1 = times[i]
        t0 = max(t0, prev_t0)
        t1 = min(max(t1, t0 + 0.08), t0 + 0.60, line_end + 0.05)
        if t1 <= t0:
            t1 = t0 + 0.08
        res.append((w, t0, t1))
        prev_t0 = t0
    return res


def fmt_ass(t):
    t = max(0.0, t)
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def build():
    with open(f"{ROOT}/audio/vo/timing.json") as f:
        timing = json.load(f)
    raw = run_whisper()
    events = []
    for line in timing["lines"]:
        lid = line["id"]
        canon = line["text"]
        words = [(w, VO_OFF + line["start"] + t0, VO_OFF + line["start"] + t1) for w, t0, t1 in (raw.get(str(int(lid)), []) if raw else [])]
        norm = normalize(words, VO_OFF + line["start"], VO_OFF + line["start"] + line["dur"], canon)
        # grupos de 2-4 palavras por contagem (regra fixa), quebra equilibrada
        n = len(norm)
        if n <= 4:
            splits = [norm]
        elif n <= 8:
            h = n // 2
            splits = [norm[:h], norm[h:]]
        else:
            splits = [norm[i:i + 4] for i in range(0, n, 4)]
        for ws in splits:
            if not ws:
                continue
            t0, t1 = ws[0][1], ws[-1][2] + 0.08
            parts = []
            for i, (w, wt0, wt1) in enumerate(ws):
                nxt = ws[i + 1][1] if i + 1 < len(ws) else wt1 + 0.08
                k = min(150, max(2, int(round((nxt - wt0) * 100))))
                parts.append(f"{{\\kf{k}}}{w}")
            text = " ".join(parts)
            events.append((t0, t1, text))
    events.sort(key=lambda e: e[0])
    for i in range(len(events) - 1):
        if events[i][0] < events[i + 1][0] < events[i][1]:
            events[i] = (events[i][0], events[i + 1][0], events[i][2])
    header = """[Script Info]
Title: O Menino que Sabia Lutar com Todos
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,64,&H0000E63B,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,1,0,1,5,2,2,60,60,430,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    evs = "".join(f"Dialogue: 0,{fmt_ass(a)},{fmt_ass(b)},Default,,0,0,0,,{t}\n" for a, b, t in events)
    os.makedirs(f"{ROOT}/subtitles", exist_ok=True)
    with open(f"{ROOT}/subtitles/captions.ass", "w", encoding="utf-8") as f:
        f.write(header + evs)
    print(f"legendas: {len(events)} eventos")
    for a, b, t in events:
        print(f"  {a:5.2f}-{b:5.2f}  {t[:90]}")


if __name__ == "__main__":
    build()
