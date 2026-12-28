# -*- coding: utf-8 -*-
"""Composicao FFmpeg: motor C++ (stdout RGB) -> escala p/ 1080x1920 -> legendas
-> H.264/AAC. Inclui o GATE DE AMOSTRA (3 s) que mede s/quadro em 720x1280 e
1080x1920 e escolhe a resolucao interna (saida final sempre 1080x1920)."""
import os, sys, json, time, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.join(HERE, "..")
WORK = os.path.join(STUDIO, "work")
OUT = os.path.join(STUDIO, "out")
ENGINE = os.path.join(STUDIO, "src_cpp", "engine")
os.makedirs(OUT, exist_ok=True)

def ffmpeg_bin():
    p = os.path.join(STUDIO, "work", "npm-ffmpeg", "package", "ffmpeg")
    if os.path.exists(p):
        return p
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

FF = ffmpeg_bin()
print("[compose] ffmpeg:", FF)

def run(cmd, logpath=None):
    print("[compose] $", " ".join(cmd[:8]), "...")
    t0 = time.time()
    if logpath:
        with open(logpath, "wb") as lf:
            r = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT)
    else:
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    el = time.time() - t0
    print(f"[compose] rc={r.returncode} em {el:.1f}s")
    return r.returncode, el

def sample_gate():
    """Renderiza 3 s do video principal nos dois tamanhos e mede s/quadro."""
    results = {}
    for (W, H) in [(720, 1280), (1080, 1920)]:
        tag = f"{W}x{H}"
        cmd = [FF, "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
               "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-f", "null", "-"]
        eng = [ENGINE, "--prod", "main", "--config", os.path.join(WORK, "scenes.txt"),
               "--t0", "10.0", "--dur", "13.0", "--fps", "30", "--w", str(W), "--h", str(H)]
        t0 = time.time()
        p1 = subprocess.Popen(eng, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        p2 = subprocess.Popen(cmd, stdin=p1.stdout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        p1.stdout.close()
        p2.communicate(); p1.wait()
        el = time.time() - t0
        frames = 90
        spf = el / frames
        results[tag] = spf
        print(f"[gate] {tag}: {el:.1f}s / {frames} quadros = {spf:.3f} s/quadro")
    # quadro total estimado: principal 49.30s + mini 20s = 69.3s * 30fps
    total_frames = int(round(69.3 * 30))
    choice = None
    for tag in ["1080x1920", "720x1280"]:
        est = results[tag] * total_frames
        print(f"[gate] estimativa {tag}: {est:.0f}s (~{est/60:.1f} min) p/ {total_frames} quadros")
        if est <= 480:
            choice = tag; break
    if choice is None:
        choice = "720x1280"
    W, H = (int(choice.split("x")[0]), int(choice.split("x")[1]))
    print(f"[gate] RESOLUCAO INTERNA ESCOLHIDA: {choice} (saida final 1080x1920)")
    with open(os.path.join(WORK, "gate.json"), "w") as f:
        json.dump(dict(samples=results, total_frames=total_frames, choice=choice,
                       internal_w=W, internal_h=H), f, indent=2)
    return W, H

def overlay_chain(n_caps, internal_w):
    if internal_w != 1080:
        base = "[0:v]scale=1080:1920:flags=lanczos,unsharp=5:5:0.55,format=yuv420p[base]"
    else:
        base = "[0:v]format=yuv420p[base]"
    parts = [base]
    with open(os.path.join(WORK, "captions.json"), encoding="utf-8") as f:
        caps = json.load(f)
    cur = "base"
    for i, c in enumerate(caps):
        nxt = f"v{i}"
        parts.append(f"[{cur}][{i+2}:v]overlay=0:0:enable='between(t,{c['t_in']},{c['t_out']})'[{nxt}]")
        cur = nxt
    parts.append(f"[{cur}]format=yuv420p[vout]")
    return ";".join(parts)

def render_main(W, H):
    with open(os.path.join(WORK, "timeline.json"), encoding="utf-8") as f:
        total = json.load(f)["total_main"]
    captioned_pngs = [os.path.join(WORK, "captions", f"cap_{i:02d}.png") for i in range(9)]
    cmd = [FF, "-y", "-loglevel", "warning", "-stats",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
           "-i", os.path.join(WORK, "audio_main.wav")]
    for p in captioned_pngs:
        cmd += ["-loop", "1", "-framerate", "30", "-i", p]
    cmd += ["-filter_complex", overlay_chain(len(captioned_pngs), W),
            "-map", "[vout]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
            "-t", f"{total:.3f}",
            "-movflags", "+faststart",
            os.path.join(OUT, "video_principal.mp4")]
    eng = [ENGINE, "--prod", "main", "--config", os.path.join(WORK, "scenes.txt"),
           "--fps", "30", "--w", str(W), "--h", str(H)]
    print(f"[compose] RENDER PRINCIPAL {W}x{H} interno -> 1080x1920 ({total:.2f}s)")
    logp = os.path.join(WORK, "ffmpeg_main.log")
    t0 = time.time()
    with open(logp, "wb") as lf:
        p1 = subprocess.Popen(eng, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        p2 = subprocess.Popen(cmd, stdin=p1.stdout, stdout=lf, stderr=subprocess.STDOUT)
        p1.stdout.close()
        p2.communicate(); p1.wait()
    print(f"[compose] principal rc={p2.returncode} em {time.time()-t0:.1f}s (log {logp})")
    return p2.returncode

def render_mini(W, H):
    cmd = [FF, "-y", "-loglevel", "warning", "-stats",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
           "-i", os.path.join(WORK, "audio_mini.wav"),
           "-vf", ("scale=1080:1920:flags=lanczos,unsharp=5:5:0.55,format=yuv420p" if W != 1080 else "format=yuv420p"),
           "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
           "-t", "20",
           "-movflags", "+faststart",
           os.path.join(OUT, "mini_filme_20s_loop.mp4")]
    eng = [ENGINE, "--prod", "mini", "--fps", "30", "--w", str(W), "--h", str(H)]
    print(f"[compose] RENDER MINI loop {W}x{H} interno -> 1080x1920 (600 quadros)")
    logp = os.path.join(WORK, "ffmpeg_mini.log")
    t0 = time.time()
    with open(logp, "wb") as lf:
        p1 = subprocess.Popen(eng, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        p2 = subprocess.Popen(cmd, stdin=p1.stdout, stdout=lf, stderr=subprocess.STDOUT)
        p1.stdout.close()
        p2.communicate(); p1.wait()
    print(f"[compose] mini rc={p2.returncode} em {time.time()-t0:.1f}s (log {logp})")
    return p2.returncode

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("sample", "all"):
        W, H = sample_gate()
    else:
        with open(os.path.join(WORK, "gate.json")) as f:
            g = json.load(f); W, H = g["internal_w"], g["internal_h"]
    if mode in ("main", "all"):
        render_main(W, H)
    if mode in ("mini", "all"):
        render_mini(W, H)
