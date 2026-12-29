"""Renderiza um segmento (shard) e codifica em H.264 1080x1920 30 fps."""
import argparse, os, subprocess, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from film.frame import FrameRenderer

SHOT_STARTS = [0, 150, 300, 450]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shard', type=int, default=0)
    ap.add_argument('--nshards', type=int, default=4)
    ap.add_argument('--W', type=int, default=1080)
    ap.add_argument('--H', type=int, default=1920)
    ap.add_argument('--env-scale', type=int, default=3)
    ap.add_argument('--out', default=None)
    ap.add_argument('--nframes', type=int, default=600)
    a = ap.parse_args()

    bounds = SHOT_STARTS + [a.nframes]
    f0, f1 = bounds[a.shard], bounds[a.shard + 1]
    out = a.out or f'out/seg_{a.shard}.mp4'
    os.makedirs('out', exist_ok=True)
    cmd = ['ffmpeg', '-y', '-v', 'error',
           '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{a.W}x{a.H}', '-r', '30', '-i', '-',
           '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
           '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    fr = FrameRenderer(W=a.W, H=a.H, env_scale=a.env_scale, seed=7 + a.shard)
    prev = None
    t0 = time.time()
    for f in range(f0, f1):
        if f == 0:
            fr.reset_temporal()
        img, st, hdr = fr.render(f, prev_hdr=prev)
        prev = hdr if st['post'].get('smear', 0.0) > 0.01 else None
        ff.stdin.write(np.ascontiguousarray(img.astype(np.uint8)).tobytes())
        if (f - f0) % 10 == 0:
            el = time.time() - t0
            done = f - f0 + 1
            print(f'[shard {a.shard}] frame {f+1}/{f1} {el:.0f}s '
                  f'({el/done:.2f}s/quadro, resta {(f1-f-1)*el/done/60:.1f} min)', flush=True)
    ff.stdin.close()
    ff.wait()
    print(f'[shard {a.shard}] OK -> {out} em {(time.time()-t0)/60:.1f} min', flush=True)


if __name__ == '__main__':
    main()
