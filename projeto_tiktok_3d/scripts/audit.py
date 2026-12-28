#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit.py — auditoria isolada e estrita do entregavel.
Mede o arquivo REAL (out/final_10s.mp4), nao promessas:
 1) existencia/duracao/resolucao/fps/contagem de quadros/codecs
 2) audio: RMS, LUFS integrado (ebur128), true peak, presenca de fala por bloco
    (envelope + planicidade espectral -> distingue fala de bipe/silencio)
 3) MAE do loop: decodifica o quadro 0 e o 239 do proprio mp4
 4) zona segura das legendas: bbox de pixels quase-brancos vs limites TikTok
 5) fallback_log.txt completo
Saida: audit/audit_round{N}.json  (usado para gerar audit_report.txt)
"""
import os, sys, json, re, subprocess, wave, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FF = os.path.join(ROOT, "bin", "ffmpeg")
OUT = os.path.join(ROOT, "entrega")
FINAL = os.path.join(OUT, "final_10s.mp4")
AUD = os.path.join(ROOT, "audio")
SAFE = dict(x0=0.08, x1=0.92, y0=0.15, y1=1.0 - 0.28)   # zona segura TikTok

def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr

def probe():
    rc, o, e = sh([FF, "-hide_banner", "-i", FINAL])
    st = e
    dur = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", st)
    secs = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3)) if dur else 0.0
    v = re.search(r"Video: (\w+) \((\w+)\).*?, (\d+)x(\d+).*?, ([\d.]+) fps", st)
    a = re.search(r"Audio: (\w+) \((\w+)\).*?, (\d+) Hz, (\w+)", st)
    return dict(duration=secs,
                vcodec=v.group(1) if v else None, pix=v.group(2) if v else None,
                w=int(v.group(3)) if v else 0, h=int(v.group(4)) if v else 0,
                fps=float(v.group(5)) if v else 0.0,
                acodec=a.group(1) if a else None, ar=int(a.group(3)) if a else 0,
                ach=a.group(4) if a else None)

def count_frames():
    rc, o, e = sh([FF, "-hide_banner", "-i", FINAL, "-map", "0:v:0", "-c", "copy",
                   "-f", "null", "-"])
    m = re.findall(r"frame=\s*(\d+)", e)
    return int(m[-1]) if m else -1

def lufs():
    rc, o, e = sh([FF, "-hide_banner", "-nostats", "-i", FINAL, "-af",
                   "ebur128=peak=true", "-f", "null", "-"])
    mi = re.findall(r"I:\s*(-?\d+\.\d+)\s*LUFS", e)
    tp = re.findall(r"True peak:\s*Peak:\s*(-?\d+\.\d+)\s*dBFS", e)
    if not tp:
        tp = re.findall(r"Peak:\s*(-?\d+\.\d+)\s*dBFS", e)
    return (float(mi[-1]) if mi else None, float(tp[-1]) if tp else None)

def decode_audio():
    tmp = os.path.join(AUD, "_audit_audio.wav")
    sh([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", FINAL, "-ac", "1", "-ar", "48000", tmp])
    with wave.open(tmp, "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

def speech_windows(a, sr=48000):
    """Teste de fala (nao-bipe / nao-silencio) por bloco do roteiro:
       rms, fracao silenciosa, CV do envelope (fala ~>0.5; tom continuo ~0),
       nucleos silabicos (picos de envelope a 2-6 Hz), centroide espectral."""
    win = int(0.02 * sr)
    n = len(a) // win
    env = np.array([np.sqrt(np.mean(a[i * win:(i + 1) * win] ** 2)) for i in range(n)])
    res = []
    for (t0, t1, label, words) in ((0.10, 2.95, "bloco1", 6), (3.10, 6.88, "bloco2", 9),
                                   (7.05, 9.40, "bloco3", 7)):
        i0, i1 = int(t0 / 0.02), int(t1 / 0.02)
        seg = a[int(t0 * sr):int(t1 * sr)]
        e = env[i0:i1]
        if len(seg) < 8192 or len(e) == 0:
            res.append(dict(label=label, rms_db=-99.0, cv=0.0, nuclei=0, centroid=0.0,
                            silent_frac=1.0)); continue
        rms = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)
        es = np.convolve(e, np.ones(3) / 3, mode="same")
        cv = float(np.std(es) / (np.mean(es) + 1e-9))
        thr = es.max() * 0.25
        nuclei = 0
        last = -99
        for k in range(1, len(es) - 1):
            if es[k] > thr and es[k] >= es[k - 1] and es[k] > es[k + 1]:
                if k - last > 5:      # >=100 ms entre nucleos
                    nuclei += 1; last = k
        silent_frac = float(np.mean(es < 10 ** (-45 / 20.0)))
        # centroide espectral medio
        cen = []
        for k in range(0, len(seg) - 2048, 2048):
            fr = seg[k:k + 2048] * np.hanning(2048)
            if np.sqrt(np.mean(fr ** 2)) < 3e-3:
                continue
            P = np.abs(np.fft.rfft(fr)) ** 2 + 1e-12
            f = np.fft.rfftfreq(2048, 1.0 / sr)
            cen.append(float(np.sum(f * P) / np.sum(P)))
        res.append(dict(label=label, rms_db=float(rms), cv=cv, nuclei=int(nuclei),
                        centroid=float(np.mean(cen)) if cen else 0.0,
                        silent_frac=silent_frac, words=words))
    return res

def extract_frame(idx, path):
    sh([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", FINAL,
        "-vf", f"select=eq(n\\,{idx})", "-fps_mode", "passthrough", "-frames:v", "1", path])

def load_rgb(path):
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGB")).astype(np.int16)

def mae_loop():
    f0 = os.path.join(AUD, "_f0.png"); f239 = os.path.join(AUD, "_f239.png")
    extract_frame(0, f0); extract_frame(239, f239)
    a, b = load_rgb(f0), load_rgb(f239)
    return float(np.mean(np.abs(a - b)))

def caption_bbox_report():
    """checa bbox de pixels quase-brancos (legenda) nos quadros com legenda."""
    from PIL import Image
    H, W = 1920, 1080
    res = []
    for t, txt in ((0.60, "3 SEGUNDOS"), (2.20, "CURVA ERRADA"), (3.60, "ASFALTO MOLHADO"),
                   (5.60, "O CAPACETE SEGUROU"), (8.20, "O QUADRO EXATO")):
        idx = int(round(t * 24))
        p = os.path.join(AUD, f"_cap_{idx}.png")
        extract_frame(idx, p)
        a = load_rgb(p)
        m = (a.min(axis=2) > 244)             # branco quase puro (a legenda)
        ys, xs = np.where(m)
        if len(xs) == 0:
            res.append(dict(text=txt, t=t, found=False)); continue
        # limitar a faixa central vertical (evita farol/letreiro)
        res.append(dict(text=txt, t=t, found=True,
                        x0=int(xs.min()), x1=int(xs.max()), y0=int(ys.min()), y1=int(ys.max()),
                        inside=bool(xs.min() >= SAFE["x0"] * W and xs.max() <= SAFE["x1"] * W
                                    and ys.min() >= SAFE["y0"] * H and ys.max() <= SAFE["y1"] * H)))
    return res

def fallback_log_check():
    p = os.path.join(ROOT, "fallback_log.txt")
    if not os.path.exists(p):
        return dict(exists=False)
    s = open(p, encoding="utf-8", errors="replace").read()
    return dict(exists=True, bytes=len(s),
                niveis=all(k in s for k in ("[A]", "[B]", "[C]", "[D]")),
                ferramentas=all(k in s for k in ("FFMPEG", "BLENDER", "TTS")),
                tem_resultado="NIVEL UTILIZADO" in s)

def main():
    rnd = sys.argv[1] if len(sys.argv) > 1 else "1"
    rep = {}
    rep["exists"] = os.path.exists(FINAL)
    rep["size_mb"] = round(os.path.getsize(FINAL) / 1e6, 2) if rep["exists"] else 0
    rep["probe"] = probe()
    rep["frames"] = count_frames()
    rep["lufs"] = lufs()
    a = decode_audio()
    rep["audio"] = dict(rms_db=float(20 * np.log10(np.sqrt(np.mean(a ** 2)) + 1e-12)),
                        peak_db=float(20 * np.log10(np.abs(a).max() + 1e-9)),
                        dur=len(a) / 48000.0,
                        windows=speech_windows(a))
    rep["mae_loop"] = mae_loop()
    rep["captions"] = caption_bbox_report()
    rep["fallback_log"] = fallback_log_check()

    # ---- veredito estrito
    p = rep["probe"]
    v = {}
    v["1_arquivo"] = dict(ok=bool(rep["exists"] and 9.9 <= p["duration"] <= 10.1 and p["w"] == 1080
                                  and p["h"] == 1920 and abs(p["fps"] - 24) < 0.01 and rep["frames"] == 240),
                          dur=p["duration"], w=p["w"], h=p["h"], fps=p["fps"], frames=rep["frames"])
    ws = rep["audio"]["windows"]
    # controles diferenciais (mesmo medidor aplicado a bipe e a silencio)
    def ctrl(sig):
        win = int(0.02 * 48000)
        n = len(sig) // win
        e = np.array([np.sqrt(np.mean(sig[i*win:(i+1)*win]**2)) for i in range(n)])
        es = np.convolve(e, np.ones(3)/3, mode="same") if len(e) else np.zeros(1)
        cv = float(np.std(es)/(np.mean(es)+1e-9))
        thr = es.max()*0.25 if es.max() > 0 else 1
        nu = 0; last = -99
        for k in range(1, len(es)-1):
            if es[k] > thr and es[k] >= es[k-1] and es[k] > es[k+1] and k-last > 5:
                nu += 1; last = k
        return (float(round(20*np.log10(np.sqrt(np.mean(sig**2))+1e-12), 2)), float(round(cv, 3)), int(nu))
    t = np.arange(int(3*48000))/48000.0
    beep = (0.1*np.sin(2*np.pi*440*t)).astype(np.float32)
    rep["controls"] = dict(bipe_440Hz=ctrl(beep), silencio=ctrl(np.zeros(int(3*48000), np.float32)))
    cb = rep["controls"]["bipe_440Hz"]
    speech_ok = all(w["rms_db"] > -42 and w["silent_frac"] < 0.45 and w["cv"] > 0.30
                    and w["cv"] > 4*cb[1] and w["nuclei"] >= 6 and 150 < w["centroid"] < 4500
                    for w in ws)
    v["2_audio"] = dict(ok=bool(rep["audio"]["rms_db"] > -45 and speech_ok),
                        rms=round(rep["audio"]["rms_db"], 2), lufs=rep["lufs"][0],
                        block_rms=[round(w["rms_db"], 2) for w in ws],
                        block_cv=[round(w["cv"], 3) for w in ws],
                        block_nuclei=[w["nuclei"] for w in ws],
                        block_centroid_hz=[round(w["centroid"]) for w in ws],
                        block_silent_frac=[round(w["silent_frac"], 3) for w in ws],
                        controls=rep["controls"])
    v["3_loop"] = dict(ok=bool(rep["mae_loop"] <= 18.0), mae=round(rep["mae_loop"], 3))
    v["4_legendas"] = dict(ok=all(c.get("inside") for c in rep["captions"]),
                           det=[(c["text"], c.get("inside"), c.get("x0"), c.get("x1"),
                                 c.get("y0"), c.get("y1")) for c in rep["captions"]])
    v["5_log"] = dict(ok=bool(rep["fallback_log"].get("exists") and
                              rep["fallback_log"].get("niveis") and
                              rep["fallback_log"].get("ferramentas")))
    rep["verdict"] = v
    rep["aprovado"] = all(x["ok"] for x in v.values())
    os.makedirs(os.path.join(ROOT, "audit"), exist_ok=True)
    json.dump(rep, open(os.path.join(ROOT, "audit", f"audit_round{rnd}.json"), "w"), indent=1, default=float)
    for k, val in v.items():
        print(f"{k}: {'OK ' if val['ok'] else 'FALHA'} {json.dumps({kk: vv for kk, vv in val.items() if kk != 'ok'})[:220]}")
    print("APROVADO" if rep["aprovado"] else "REPROVADO")

if __name__ == "__main__":
    main()
