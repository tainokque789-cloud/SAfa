"""Renderiza um intervalo de quadros (multiprocesso) para out/frames."""
import os
import sys
import time
import numpy as np
from multiprocessing import Pool
from .render import write_frame, RW, RH

FPS = 30
N = 300


def job(args):
    i, w, h = args
    t = i / FPS
    p = f"out/frames/f{i:04d}.png"
    if os.path.exists(p):
        return i, 0.0
    dt = write_frame(t, p, w, h)
    return i, dt


if __name__ == "__main__":
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    end = int(sys.argv[2]) if len(sys.argv) > 2 else N
    w = int(sys.argv[3]) if len(sys.argv) > 3 else RW
    h = int(sys.argv[4]) if len(sys.argv) > 4 else RH
    nproc = int(sys.argv[5]) if len(sys.argv) > 5 else 2
    os.makedirs("out/frames", exist_ok=True)
    t0 = time.time()
    with Pool(nproc) as pool:
        for k, (i, dt) in enumerate(pool.imap_unordered(job, [(i, w, h) for i in range(start, end)])):
            if k % 10 == 0:
                el = time.time() - t0
                print(f"[{k+1}/{end-start}] frame {i} {dt:.2f}s  elapsed {el:.0f}s", flush=True)
    print(f"done {end-start} frames in {time.time()-t0:.0f}s", flush=True)
