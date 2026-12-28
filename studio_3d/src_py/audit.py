# -*- coding: utf-8 -*-
"""Gauntlet / auditoria critica (independente da geracao):
 - ffprobe: 1080x1920, streams, duracao, mini=600 quadros/20,0s
 - blackdetect (pretos) e freezedetect (>0,5s) = zero tolerado
 - varredura de diferenca entre quadros (runs congelados)
 - volumedetect: pico <= -1,0 dBFS
 - MAE do loop (quadro 599 x quadro 0) <= 12,0 e clique no seam de audio
 - contact sheets (uniformes + primeiro/ultimo) p/ inspecao visual
Saida: out/audit_report.txt (+ exit code !=0 se algo reprovar)
"""
import os, sys, json, subprocess, re
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.join(HERE, "..")
WORK = os.path.join(STUDIO, "work")
OUT = os.path.join(STUDIO, "out")
FFP = os.path.join(STUDIO, "work", "npm-ffprobe", "package", "ffprobe")
FF = os.path.join(STUDIO, "work", "npm-ffmpeg", "package", "ffmpeg")
if not os.path.exists(FF):
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()

MAIN = os.path.join(OUT, "video_principal.mp4")
MINI = os.path.join(OUT, "mini_filme_20s_loop.mp4")
report = []
def log(msg):
    print(msg); report.append(msg)
def verdict(name, ok, detail):
    log(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return bool(ok)

all_ok = True

def ffprobe(path):
    r = subprocess.run([FFP, "-v", "quiet", "-print_format", "json",
                        "-show_streams", "-show_format", path],
                       capture_output=True, text=True)
    return json.loads(r.stdout)

def run_ff(args, timeout=600):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)

def probe_and_check(path, label, expect_dur=None, expect_frames=None):
    global all_ok
    d = ffprobe(path)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    dur = float(d["format"].get("duration", 0))
    ok = True
    ok &= verdict(f"{label} stream video", v is not None, f"codec={v and v.get('codec_name')}")
    if v:
        ok &= verdict(f"{label} resolucao", v.get("width") == 1080 and v.get("height") == 1920,
                      f"{v.get('width')}x{v.get('height')}")
        ok &= verdict(f"{label} fps/pixfmt", v.get("avg_frame_rate") == "30/1" and v.get("pix_fmt") == "yuv420p",
                      f"{v.get('avg_frame_rate')} {v.get('pix_fmt')}")
        nb = int(v.get("nb_frames", 0))
        if expect_frames:
            ok &= verdict(f"{label} n_quadros", nb == expect_frames, f"{nb} (esperado {expect_frames})")
    ok &= verdict(f"{label} stream audio", a is not None,
                  f"codec={a and a.get('codec_name')} sr={a and a.get('sample_rate')}")
    if a:
        ok &= verdict(f"{label} audio AAC48k", a.get("codec_name") == "aac" and a.get("sample_rate") == "48000",
                      f"{a.get('codec_name')} {a.get('sample_rate')}Hz")
    ok &= verdict(f"{label} duracao>0", dur > 0, f"{dur:.2f}s")
    if expect_dur:
        ok &= verdict(f"{label} duracao exata", abs(dur - expect_dur) < 0.08,
                      f"{dur:.3f}s (esperado {expect_dur})")
    all_ok &= ok
    return d

def detect(path, filt, label, timeout=900):
    r = run_ff([FF, "-hide_banner", "-i", path, "-vf", filt, "-an", "-f", "null", "-"], timeout)
    txt = r.stderr
    return txt

def black_frames(path):
    txt = detect(path, "blackdetect=d=0.1:pix_th=0.10", "black")
    hits = re.findall(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)", txt)
    return [(float(a), float(b), float(c)) for a, b, c in hits]

def freeze_frames(path):
    txt = detect(path, "freezedetect=n=-60dB:d=0.5", "freeze")
    hits = re.findall(r"freeze_start:([\d.]+) freeze_duration:([\d.]+)", txt)
    return [(float(a), float(b)) for a, b in hits]

def max_volume(path):
    r = run_ff([FF, "-hide_banner", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"])
    m = re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr)
    return float(m.group(1)) if m else None

def scan_frame_diffs(path):
    """MAE entre quadros consecutivos em 270x480 cinza; maior run 'congelado'."""
    cmd = [FF, "-hide_banner", "-loglevel", "error", "-i", path,
           "-vf", "scale=270:480,format=gray", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    fs = 270 * 480
    prev = None; maes = []
    while True:
        buf = p.stdout.read(fs)
        if len(buf) < fs:
            break
        fr = np.frombuffer(buf, dtype=np.uint8).astype(np.float32)
        if prev is not None:
            maes.append(float(np.abs(fr - prev).mean()))
        prev = fr
    p.wait()
    maes = np.array(maes)
    # run mais longo com MAE < 0.05 (frozen-ish)
    best = cur = 0
    for m in maes:
        cur = cur + 1 if m < 0.05 else 0
        best = max(best, cur)
    return len(maes) + 1, float(maes.min()) if len(maes) else 0, float(np.median(maes)) if len(maes) else 0, best

def extract_frame(path, t, outp, w=360, h=640):
    # extracao frame-exata por numero de quadro (seek por tempo erra neste mp4/ffmpeg)
    n = int(round(t * 30))
    run_ff([FF, "-y", "-loglevel", "error", "-i", path,
            "-vf", f"select='eq(n\\,{n})',scale={w}:{h}", "-frames:v", "1", "-vsync", "vfr", outp], timeout=300)

def contact_sheet(path, times, outp, label):
    cells = []
    tmpdir = os.path.join(WORK, f"cs_{label}")
    os.makedirs(tmpdir, exist_ok=True)
    for i, t in enumerate(times):
        p = os.path.join(tmpdir, f"f{i:02d}.jpg")
        extract_frame(path, t, p)
        cells.append((t, Image.open(p).convert("RGB")))
    W, H = cells[0][1].size
    sheet = Image.new("RGB", (W * 3, H * 3), (20, 20, 24))
    dr = ImageDraw.Draw(sheet)
    for i, (t, im) in enumerate(cells):
        x = (i % 3) * W; y = (i // 3) * H
        sheet.paste(im, (x, y))
        dr.rectangle([x + 6, y + H - 26, x + 76, y + H - 4], fill=(0, 0, 0))
        dr.text((x + 10, y + H - 22), f"{t:.1f}s", fill=(255, 255, 255))
    sheet.save(outp, quality=88)
    return outp

def get_frame_png(path, n, outp):
    run_ff([FF, "-y", "-loglevel", "error", "-i", path,
            "-vf", f"select='eq(n\\,{n})'", "-frames:v", "1", "-vsync", "vfr", outp], timeout=300)

def loop_mae_and_seam(path):
    f0 = os.path.join(WORK, "loop_f0.png"); f1 = os.path.join(WORK, "loop_f599.png")
    get_frame_png(path, 0, f0); get_frame_png(path, 599, f1)
    a = np.asarray(Image.open(f0).convert("RGB")).astype(np.float32)
    b = np.asarray(Image.open(f1).convert("RGB")).astype(np.float32)
    mae = float(np.abs(a - b).mean())
    # seam de audio medido no MASTER wav (work/audio_mini.wav, 960000 amostras):
    # o AAC do mp4 adiciona priming (~1024) + padding de flush (512) que NAO sao
    # conteudo; medi-los junto distorce o salto circular (diagnostico rodada 1).
    import wave as wavmod
    master = os.path.join(WORK, "audio_mini.wav")
    with wavmod.open(master, "rb") as w:
        n = w.getnframes(); ch = w.getnchannels()
        raw = np.frombuffer(w.readframes(n), dtype="<i2").astype(np.float64) / 32768.0
    x = raw[::ch] if ch > 1 else raw
    d = np.abs(np.diff(x))
    seam = float(np.abs(x[0] - x[-1]))  # salto ao fechar o loop
    return mae, seam, float(d.max()), len(x)

log("=== GAUNTLET / AUDITORIA CRITICA ===")
log(f"ffprobe: {FFP}")
log(f"ffmpeg : {FF}")

# duracoes esperadas
with open(os.path.join(WORK, "timeline.json"), encoding="utf-8") as f:
    total_main = json.load(f)["total_main"]

probe_and_check(MAIN, "main", expect_dur=round(total_main, 2))
probe_and_check(MINI, "mini", expect_dur=20.0, expect_frames=600)

for path, label in [(MAIN, "main"), (MINI, "mini")]:
    bl = black_frames(path)
    all_ok &= verdict(f"{label} frames pretos", len(bl) == 0, f"{len(bl)} eventos {bl[:3]}")
    fr = freeze_frames(path)
    all_ok &= verdict(f"{label} frames congelados (>0,5s)", len(fr) == 0, f"{len(fr)} eventos {fr[:3]}")
    mv = max_volume(path)
    all_ok &= verdict(f"{label} pico de audio <= -1,0 dB", mv is not None and mv <= -1.0, f"max_volume={mv} dB")
    n, mn, med, run = scan_frame_diffs(path)
    all_ok &= verdict(f"{label} varredura de movimento", run <= 15,
                      f"quadros lidos={n} MAE min={mn:.3f} med={med:.3f} maior_run_estatico={run} quadros ({run/30:.2f}s)")

mae, seam_jump, max_jump, nsamp = loop_mae_and_seam(MINI)
all_ok &= verdict("mini MAE loop (f599 x f0) <= 12,0", mae <= 12.0, f"MAE={mae:.3f}")
all_ok &= verdict("mini seam de audio sem clique (master wav)", seam_jump <= 0.05,
                  f"salto_emenda={seam_jump:.4f} max_salto_geral={max_jump:.4f} amostras={nsamp}")
log("  nota: mp4/AAC carrega priming+padding (~1536 amostras) fora do conteudo; seam do master=0 por construcao")

# zonas seguras das legendas (re-checagem do render)
try:
    with open(os.path.join(WORK, "captions_rendered.json"), encoding="utf-8") as f:
        caps = json.load(f)
    allcaps = all(c["safe"] for c in caps)
    all_ok &= verdict("legendas na zona segura", allcaps,
                      f"{len(caps)} cartoes; faixasY=" + ",".join(f"{c['top_pct']:.0%}-{c['bot_pct']:.0%}" for c in caps))
except Exception as ex:
    all_ok &= verdict("legendas na zona segura", False, f"erro lendo captions_rendered.json: {ex}")

n_main = int(round(total_main * 30))
times_main = [round(float(x), 2) for x in np.linspace(0.05, total_main - 0.08, 9)]
cs1 = contact_sheet(MAIN, times_main, os.path.join(OUT, "contact_sheet.jpg"), "main")
log(f"[sheet] main -> {cs1} tempos={[round(t,1) for t in times_main]}")
times_mini = [0.05, 2.5, 5.0, 7.5, 10.0, 12.5, 15.0, 17.5, 19.9]
cs2 = contact_sheet(MINI, times_mini, os.path.join(OUT, "loop_contact_sheet.jpg"), "mini")
log(f"[sheet] mini -> {cs2} tempos={times_mini}")

log("")
log("RESULTADO GERAL: " + ("APROVADO" if all_ok else "REPROVADO (ver FAIL acima)"))
with open(os.path.join(OUT, "audit_report.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(report) + "\n")
print(f"[audit] relatorio -> {os.path.join(OUT, 'audit_report.txt')}")
sys.exit(0 if all_ok else 1)
