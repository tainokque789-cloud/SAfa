"""encode.py — monta o MP4 final a partir de frames/Sxx (poses a 12 fps, step=2):
duplica cada pose para 30 fps, queima as legendas (libass) e muxa audio/mix.wav.
Saída: out/o_menino_que_sabia_lutar_com_todos.mp4 (1080x1920, 30 fps, H.264+AAC)
"""
import glob, os, shutil, subprocess, sys

ROOT = "/home/user/SAfa"
FRAMES = f"{ROOT}/frames"
SEQ = f"{ROOT}/seq"
OUT = f"{ROOT}/out/o_menino_que_sabia_lutar_com_todos.mp4"

# (shot, nº de quadros @30fps) — mesma tabela de film.py
SHOTS = [("S01", 57), ("S02", 45), ("S03", 66), ("S04", 69), ("S05", 60), ("S06", 51),
         ("S07", 36), ("S08", 42), ("S09", 84), ("S10", 48), ("S11", 90), ("S12", 36)]


def build_seq():
    if os.path.isdir(SEQ):
        shutil.rmtree(SEQ)
    os.makedirs(SEQ)
    g = 0
    for sid, n in SHOTS:
        have = sorted(glob.glob(f"{FRAMES}/{sid}/f*.png"))
        if not have:
            print(f"ERRO: sem quadros em {sid}"); sys.exit(1)
        by_idx = {}
        for p in have:
            idx = int(os.path.basename(p)[1:5])
            by_idx[idx] = p
        for i in range(n):
            src_idx = max(k for k in by_idx if k <= i) if any(k <= i for k in by_idx) else min(by_idx)
            shutil.copyfile(by_idx[src_idx], f"{SEQ}/f{g:04d}.png")
            g += 1
    print(f"seq: {g} quadros (esperado 684)")
    return g


def main():
    n = build_seq()
    os.makedirs(f"{ROOT}/out", exist_ok=True)
    vf = "scale=1080:1920:flags=lanczos,subtitles=subtitles/captions.ass"
    cmd = [f"{ROOT}/.venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2", "-y", "-framerate", "30", "-i", f"{SEQ}/f%04d.png",
           "-i", f"{ROOT}/audio/mix.wav",
           "-vf", vf, "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
           "-r", "30", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
           "-movflags", "+faststart", "-shortest", OUT]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    print(r.stderr[-2500:] if r.returncode else "ffmpeg OK")
    if r.returncode == 0:
        size = os.path.getsize(OUT) / 1e6
        print(f"FINAL: {OUT} ({size:.1f} MB, {n} quadros)")


if __name__ == "__main__":
    main()
