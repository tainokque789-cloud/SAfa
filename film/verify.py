"""Verificação técnica do MP4 final: quadros, fps, resolução, emenda de loop e cortes."""
import json, subprocess, sys
import numpy as np

FF = ".venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2"
SRC = sys.argv[1] if len(sys.argv) > 1 else "out/final_1080x1920_30fps.mp4"
W, H = 270, 480


def probe(path):
    out = subprocess.run([FF, "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    info = {}
    for line in out.splitlines():
        if "Duration:" in line:
            info["duration"] = line.split("Duration:")[1].split(",")[0].strip()
        if "Stream #" in line and "Video" in line:
            info["video"] = line.strip()
        if "Stream #" in line and "Audio" in line:
            info["audio"] = line.strip()
    return info


def decode(path):
    raw = subprocess.run([FF, "-v", "quiet", "-i", path, "-vf", f"scale={W}:{H}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    n = len(raw) // (W * H * 3)
    return np.frombuffer(raw[:n * W * H * 3], dtype=np.uint8).reshape(n, H, W, 3), n


def main():
    info = probe(SRC)
    print("== ffprobe ==")
    for k, v in info.items():
        print(f"  {k}: {v}")
    frames, n = decode(SRC)
    print(f"== quadros decodificados: {n} (esperado 600) ==")
    if n < 600:
        print("!! contagem de quadros insuficiente")
        return
    f1, f600 = frames[0].astype(np.int16), frames[n - 1].astype(np.int16)
    d = np.abs(f1 - f600).mean()
    print(f"emenda loop: diff média quadro 600 vs 1 = {d:.2f} (0 = idêntico)")
    # continuidade dentro do loop: diferença 600->1 deve ser parecida com 1->2
    d12 = np.abs(frames[1].astype(np.int16) - frames[0].astype(np.int16)).mean()
    d56 = np.abs(frames[0].astype(np.int16) - frames[-1].astype(np.int16)).mean()
    print(f"passo 1->2 = {d12:.2f}; passo 600->1 = {d56:.2f}")
    # cortes secos
    step = np.abs(frames[10].astype(np.int16) - frames[9].astype(np.int16)).mean()
    print(f"passo normal entre quadros vizinhos: {step:.2f}")
    for c in (150, 300, 450):
        a = frames[c - 1].astype(np.int16)   # índice c-1 = quadro c
        b = frames[c].astype(np.int16)       # índice c   = quadro c+1
        print(f"corte q{c}->q{c+1}: diff {np.abs(a-b).mean():.2f} (alto = corte seco)")
    # brilho por cena (continuidade de luz)
    lum = frames.reshape(n, -1, 3).mean(axis=(1, 2))
    for i, name in ((0, "cena1"), (150, "cena2a"), (228, "cena2b"), (300, "cena3"), (450, "cena4")):
        print(f"  {name}: luz média {lum[i]:.1f}")
    print(f"  fim (599): {lum[n-1]:.1f}  inicio (0): {lum[0]:.1f}")
    np.save("check/loop_frames.npy", np.stack([frames[0], frames[-1]]))
    json.dump(info, open("check/probe.json", "w"), indent=1)


main()
