"""Verificação objetiva do arquivo final + geração das grades de quadros-chave."""
import json
import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw
import imageio_ffmpeg

from .engine.mat3 import Cam, F32
from .scene import anim, character, world

FF = imageio_ffmpeg.get_ffmpeg_exe()
FFPROBE = os.path.join(os.path.dirname(FF), "ffmpeg-linux-x86_64-v9.0.2")
FPS = 30
N = 300
CAPTION_RECT = (90, 280, 990, 452)     # zona segura onde a legenda é desenhada


def probe(path):
    out = subprocess.run([FF, "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    info = {}
    for line in out.splitlines():
        if "Duration:" in line:
            info["duration"] = line.split("Duration:")[1].split(",")[0].strip()
        if "Video:" in line:
            v = line.split("Video:")[1]
            info["video"] = v.split("(")[0].strip()[:120]
            for tok in v.replace(",", " ").split():
                if "x" in tok and tok.split("x")[0].isdigit() and tok.split("x")[-1].isdigit():
                    info["res"] = tok
                    break
            if "fps" in v:
                info["fps"] = v.split("fps")[0].strip().split()[-1]
        if "Audio:" in line:
            info["audio"] = line.split("Audio:")[1].split(",")[0:3]
    return info


def frame_diffs(path_frames, n=N):
    prev = None
    diffs = []
    for i in range(n):
        p = f"{path_frames}/f{i:04d}.png"
        im = Image.open(p).convert("L").resize((135, 240), Image.BOX)
        a = np.asarray(im, np.float32)
        if prev is not None:
            diffs.append(float(np.mean(np.abs(a - prev))))
        prev = a
    return np.array(diffs)


def loop_seam(path_frames, n=N):
    a = np.asarray(Image.open(f"{path_frames}/f{n-1:04d}.png").convert("L"), np.float32)
    b = np.asarray(Image.open(f"{path_frames}/f0000.png").convert("L"), np.float32)
    return float(np.mean(np.abs(a - b)))


def overlap_check():
    """Verifica analiticamente se legenda cruza rosto ou aparelho em cada quadro."""
    W, H = 1080, 1920
    ac_corners = np.array([[x, y, z] for x in (world.AC_X - world.AC_W / 2, world.AC_X + world.AC_W / 2)
                           for y in (world.AC_Y - world.AC_H / 2, world.AC_Y + world.AC_H / 2)
                           for z in (world.AC_FRONT - 0.02, world.AC_Z)], F32)
    bad = []
    worst = 0.0
    for i in range(N):
        t = i / FPS
        eye, tgt, fpx = anim.camera(t)
        cam = Cam(eye, tgt, fpx=fpx)
        pose = anim.character_pose(t)
        _, anc = character.build(pose)
        hc = anc["head"]
        pts = []
        # esfera da cabeça
        r = 0.115
        for dx in (-r, r):
            for dy in (-r, r):
                for dz in (-r, r):
                    pts.append(hc + np.array([dx, dy, dz], F32))
        pts = np.array(pts)
        acp = ac_corners
        allp = np.concatenate([pts, acp], 0)
        pc = cam.to_cam(allp)
        sx, sy, inv = cam.project(pc, W, H)
        sx = np.where(pc[:, 2] < 0, sx, np.nan)
        sy = np.where(pc[:, 2] < 0, sy, np.nan)
        head_box = (np.nanmin(sx[:8]), np.nanmin(sy[:8]), np.nanmax(sx[:8]), np.nanmax(sy[:8]))
        ac_box = (np.nanmin(sx[8:]), np.nanmin(sy[8:]), np.nanmax(sx[8:]), np.nanmax(sy[8:]))
        lines, alpha = anim.caption_at(t)
        if not lines or alpha < 0.05:
            continue
        # retângulo realmente desenhado (y_top=296, 64 px, 18 de entrelinha, filete +30)
        n = len(lines)
        CAPTION_RECT = (90, 290, 990, 296 + (n - 1) * 82 + 64 + 6 + (30 if n else 0))
        for name, box in (("rosto", head_box), ("aparelho", ac_box)):
            x0, y0, x1, y1 = box
            ix = max(0, min(x1, CAPTION_RECT[2]) - max(x0, CAPTION_RECT[0]))
            iy = max(0, min(y1, CAPTION_RECT[3]) - max(y0, CAPTION_RECT[1]))
            area = ix * iy
            worst = max(worst, area)
            if area > 0:
                bad.append((i, round(t, 2), name, int(area)))
                break
    return bad, worst


def make_grid(frames_dir, picks, out_path, cols=3, cell=360, labels=None):
    rows = int(np.ceil(len(picks) / cols))
    ch = int(cell * 16 / 9)
    sheet = Image.new("RGB", (cols * cell, rows * ch), (8, 10, 16))
    d = ImageDraw.Draw(sheet)
    for k, (i, lab) in enumerate(zip(picks, labels or ["%.2fs" % (i / FPS) for i in picks])):
        im = Image.open(f"{frames_dir}/f{i:04d}.png").convert("RGB").resize((cell, ch), Image.LANCZOS)
        x, y = (k % cols) * cell, (k // cols) * ch
        sheet.paste(im, (x, y))
        d.rectangle([x, y + ch - 26, x + 96, y + ch], fill=(6, 8, 14))
        d.text((x + 6, y + ch - 21), lab, fill=(125, 211, 252))
    sheet.save(out_path, quality=94)
    return out_path


if __name__ == "__main__":
    res = {}
    mp4 = "deliverables/safa_loop_10s_1080x1920.mp4"
    if os.path.exists(mp4):
        res["ffprobe"] = probe(mp4)
    diffs = frame_diffs("out/frames")
    res["frame_diffs"] = dict(
        mean=round(float(diffs.mean()), 3),
        min=round(float(diffs.min()), 3),
        argmin=int(diffs.argmin()) + 1,
        cuts=[int(i) + 1 for i in np.argsort(diffs)[-3:][::-1]],
        cut_values=[round(float(diffs[i]), 2) for i in np.argsort(diffs)[-3:][::-1]],
    )
    res["loop_seam"] = dict(diff_last_first=round(loop_seam("out/frames"), 3),
                            median_step=round(float(np.median(diffs)), 3))
    bad, worst = overlap_check()
    res["caption_overlap"] = dict(frames_bad=len(bad), examples=bad[:6], worst_area=int(worst))
    # áudio
    out = subprocess.run([FF, "-hide_banner", "-i", "out/audio/final.wav",
                          "-af", "astats=metadata=0:reset=0", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    peaks = [l.split(":")[-1].strip() for l in out.splitlines() if "Peak level dB" in l]
    rms = [l.split(":")[-1].strip() for l in out.splitlines() if "RMS level dB" in l]
    res["audio"] = dict(peak_db=peaks[-1] if peaks else None, rms_db=rms[-1] if rms else None)
    os.makedirs("deliverables", exist_ok=True)
    make_grid("out/frames", [15, 45, 72, 105, 135, 168, 195, 228, 252, 270, 288, 299],
              "deliverables/safa_grade_quadros_chave.jpg", cols=3)
    make_grid("out/frames", [0, 30, 60, 90, 120, 150, 180, 210, 240, 270],
              "deliverables/safa_grade_1_por_segundo.jpg", cols=5, cell=300)
    with open("deliverables/safa_relatorio_verificacao.json", "w") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print(json.dumps(res, indent=2, ensure_ascii=False))
