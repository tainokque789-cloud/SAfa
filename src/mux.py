"""FASE 5.3 (v3) — mux video + trilha: loudness normalisation 2-pass (-14 LUFS / TP -1.5) e
encode H.264 crf20 veryfast yuv420p +faststart com AAC 48 kHz stereo."""
import json
import os
import re
import subprocess
import sys

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FRAMES = os.environ.get("FRAMES_DIR", "frames") + "/f%04d.png"
AUDIO = "output/sfx.wav"
OUT = os.environ.get("OUT_PATH", "output/video_final.mp4")
TARGET_I, TARGET_TP, TARGET_LRA = -14.0, -1.5, 11.0


def measure(path):
    cmd = [FFMPEG, "-hide_banner", "-nostats", "-i", path, "-af",
           "loudnorm=I=%s:TP=%s:LRA=%s:print_format=json" % (TARGET_I, TARGET_TP, TARGET_LRA),
           "-f", "null", "-"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    blob = p.stderr[p.stderr.rfind("{"):p.stderr.rfind("}") + 1]
    d = json.loads(blob)
    return d


def main():
    m = measure(AUDIO)
    print("LOUDNESS_INPUT", {k: m[k] for k in
                             ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")})
    af = ("loudnorm=I=%s:TP=%s:LRA=%s:measured_I=%s:measured_TP=%s:measured_LRA=%s:"
          "measured_thresh=%s:offset=%s:linear=true" % (
              TARGET_I, TARGET_TP, TARGET_LRA, m["input_i"], m["input_tp"],
              m["input_lra"], m["input_thresh"], m["target_offset"]))
    cmd = ["timeout", "180", FFMPEG, "-y", "-hide_banner", "-framerate", "30", "-start_number", "0",
           "-i", FRAMES, "-i", AUDIO,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high",
           "-level", "4.2", "-pix_fmt", "yuv420p", "-r", "30",
           "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-movflags", "+faststart", "-t", "10.0", OUT]
    print("MUX_CMD", " ".join(cmd))
    p = subprocess.run(cmd, capture_output=True, text=True)
    tail = [l for l in p.stderr.splitlines() if re.search(r"frame=|video:|audio:|Error|error", l)]
    print("\n".join(tail[-8:]))
    print("MUX_EXIT=%d" % p.returncode)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
