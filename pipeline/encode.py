"""Mux frames + synthesized audio -> output/final.mp4 (H.264/AAC),
then verify specs and build output/contact_sheet.jpg."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imageio_ffmpeg
import numpy as np
from PIL import Image

FF = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd):
    print('+', ' '.join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:])
        raise SystemExit(f'ffmpeg failed: {cmd[1]}')
    return r


def main():
    frames_dir = sys.argv[1] if len(sys.argv) > 1 else '/tmp/frames'
    out_dir = os.path.join(ROOT, 'output')
    os.makedirs(out_dir, exist_ok=True)
    final = os.path.join(out_dir, 'final.mp4')
    wav = '/tmp/audio.wav'

    import audio
    audio.write_wav(wav)

    n = len([f for f in os.listdir(frames_dir) if f.startswith('f') and f.endswith('.png')])
    print(f'frames: {n}')
    run([FF, '-y', '-framerate', '30', '-i', os.path.join(frames_dir, 'f%04d.png'),
         '-i', wav,
         '-map', '0:v', '-map', '1:a',
         '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-profile:v', 'high',
         '-crf', '18', '-preset', 'medium', '-r', '30',
         '-c:a', 'aac', '-b:a', '160k', '-ar', '48000',
         '-movflags', '+faststart', '-shortest', final])

    # probe via ffmpeg -i (imageio-ffmpeg ships ffmpeg only)
    r = subprocess.run([FF, '-i', final], capture_output=True, text=True)
    info = r.stderr
    print(info[info.find('Input #0'):])

    # contact sheet from rendered frames
    times = [0.3, 1.2, 2.4, 4.0, 5.5, 7.2, 8.9, 10.2, 11.2, 12.4, 13.6, 14.8]
    thumbs = []
    for tt in times:
        idx = min(int(tt * 30), n - 1)
        p = os.path.join(frames_dir, f'f{idx:04d}.png')
        if os.path.exists(p):
            im = Image.open(p).convert('RGB')
            im.thumbnail((270, 480))
            thumbs.append(im)
    if thumbs:
        cols = 4
        rows = int(np.ceil(len(thumbs) / cols))
        sheet = Image.new('RGB', (cols * 270, rows * 480), (12, 10, 16))
        for i, im in enumerate(thumbs):
            sheet.paste(im, ((i % cols) * 270, (i // cols) * 480))
        sheet_path = os.path.join(out_dir, 'contact_sheet.jpg')
        sheet.save(sheet_path, quality=88)
        print('contact sheet:', sheet_path, sheet.size)
    print('FINAL:', final, f"{os.path.getsize(final)/1e6:.1f} MB")


if __name__ == '__main__':
    main()
