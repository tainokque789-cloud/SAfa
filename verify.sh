#!/usr/bin/env bash
set -u
V="${V:-output/video_v3.mp4}"
test -s "$V" && echo "FILE_OK=1" || echo "FILE_OK=0"
ls -lh "$V"
echo "--- FFPROBE VIDEO ---"
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_frames,duration -of default=noprint_wrappers=1 "$V"
echo "--- FFPROBE AUDIO ---"
ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate,channels,duration -of default=noprint_wrappers=1 "$V"
echo "--- SCENE CUTS ---"
ffprobe -v error -f lavfi -i "movie=$V,select='gt(scene,0.3)'" -show_entries frame=pts_time -of csv=p=0
echo "--- BLACK DETECT ---"
ffmpeg -hide_banner -i "$V" -vf "blackdetect=d=0.1:pix_th=0.05" -an -f null - 2>&1 | grep "black_start" || echo "BLACK_FRAMES=0"
echo "--- FREEZE DETECT ---"
ffmpeg -hide_banner -i "$V" -vf "freezedetect=n=0.003:d=0.5" -an -f null - 2>&1 | grep "freeze_start" || echo "FREEZE_SEGMENTS=0"
echo "--- AUDIO VOLUME ---"
ffmpeg -hide_banner -i "$V" -af "volumedetect" -vn -f null - 2>&1 | grep -E "mean_volume|max_volume"
echo "--- CONTACT SHEET (4x3 = 12 frames) ---"
timeout 60 ffmpeg -y -hide_banner -i "$V" -vf "fps=1.2,scale=270:480,tile=4x3" -frames:v 1 output/contact_sheet.jpg
ls -lh output/contact_sheet.jpg

echo "--- V3: FRAMES ---"
NF=$(ls frames_v3/f*.png 2>/dev/null | wc -l)
test "$NF" -eq 300 && echo "FRAMES_300=1" || echo "FRAMES_300=0 (n=$NF)"
echo "--- V3: CUTS PERTO DE 2.2/4.8/7.6 ---"
.venv/bin/python - "$V" <<'PYEOF'
import subprocess, sys, re
v = sys.argv[1]
p = subprocess.run(["ffprobe","-v","error","-f","lavfi","-i",
                    "movie=%s,select=gt(scene\,0.25)" % v,
                    "-show_entries","frame=pts_time","-of","csv=p=0"],
                   capture_output=True, text=True)
ts = sorted(float(x) for x in re.findall(r"[0-9]+\.[0-9]+", p.stdout))
want = [2.2, 4.8, 7.6]
hit = [w for w in want if any(abs(t - w) < 0.25 for t in ts)]
print("CUTS_FOUND", [round(t,2) for t in ts])
print("CUTS_EXPECTED_OK=%d/%d" % (len(hit), len(want)))
PYEOF
echo "--- V3: LEGENDA NA FAIXA y 1380-1540, SEM CAIXA OPACA ---"
.venv/bin/python - "$V" <<'PYEOF'
import subprocess, sys, io
import numpy as np
from PIL import Image
v = sys.argv[1]
def grab(t):
    p = subprocess.run(["ffmpeg","-v","error","-ss",str(t),"-i",v,"-frames:v","1",
                        "-f","image2pipe","-vcodec","png","-"], capture_output=True)
    return np.asarray(Image.open(io.BytesIO(p.stdout)).convert("RGB"), dtype=np.float32)
ok_all = True
for t in (1.0, 3.4, 6.0, 8.8):
    a = grab(t)
    band = a[1380:1541]
    lum = band.mean(axis=2)
    ink = (lum > 235).mean()          # texto branco
    dark = (lum < 40).mean()          # contorno escuro
    vals, counts = np.unique((lum // 4).astype(np.int32), return_counts=True)
    modal = counts.max() / lum.size    # fracao do tom dominante
    ok = ink > 0.004 and dark > 0.001 and modal < 0.60
    ok_all &= ok
    print("t=%.1f  white=%.4f  dark=%.4f  modal=%.2f  -> %s"
          % (t, ink, dark, modal, "OK" if ok else "FAIL"))
print("CAPTION_BAND_OK=%d" % (1 if ok_all else 0))
PYEOF
echo "--- V3: ROSTO (pele + tracos desenhados na face) ---"
.venv/bin/python - <<'PYEOF'
import numpy as np
from PIL import Image
ok = 0
for name in ("f0040.png", "f0140.png", "f0220.png"):
    a = np.asarray(Image.open("frames_v3/" + name).convert("RGB"), dtype=np.float32)
    h, w, _ = a.shape
    top = a[:int(h * 0.75)]
    r, g, b = top[...,0], top[...,1], top[...,2]
    skin = (r > 110) & (r > g + 6) & (g > b - 2) & (b < r * 0.95)
    if skin.sum() < 800:
        print("%s sem pele suficiente (%d px) -> FAIL" % (name, skin.sum())); continue
    ys, xs = np.nonzero(skin)
    y0, y1 = np.percentile(ys, 2), np.percentile(ys, 98)
    x0, x1 = np.percentile(xs, 2), np.percentile(xs, 98)
    face = top[int(y0):int(y1) + 1, int(x0):int(x1) + 1]
    lum = face.mean(axis=2)
    detail = ((lum < 90) & (lum > 5)).mean()
    good = 0.004 < detail < 0.30 and face.size > 4000
    ok += good
    print("%s pele=%.3f  tracos=%.4f  face_px=%d -> %s"
          % (name, skin.mean(), detail, face.size // 3, "OK" if good else "FAIL"))
print("FACE_OK=%d/3" % ok)
PYEOF
echo "--- V3: SEM PRETO ABSOLUTO NO VIDEO ---"
ffmpeg -hide_banner -i "$V" -vf "blackdetect=d=0.05:pix_th=0.02" -an -f null - 2>&1 | grep "black_start" || echo "BLACK_V3=0"
