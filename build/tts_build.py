"""Gera a narração (Kokoro pt-BR, pm_alex) linha a linha e mede as durações reais.
Saída: audio/vo/line_XX.wav + audio/vo/timing.json (durações, pausas, marcas de palavra).
"""
import json, os, time
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
from kokoro_onnx.config import EspeakConfig
import espeakng_loader

ROOT = "/home/user/SAfa"
M = f"{ROOT}/.venv-tts/lib/python3.11/site-packages/vrp_kokoro_model/kokoro-v1.0.int8.onnx"
V = f"{ROOT}/.venv-tts/lib/python3.11/site-packages/vrp_kokoro_voices/voices-v1.0.bin"
OUT = f"{ROOT}/audio/vo"
os.makedirs(OUT, exist_ok=True)

# (id, texto, pausa depois em s)  — pausas curtas: TikTok não perdoa buraco
LINES = [
    ("01", "Ele nunca perdeu uma luta.", 0.28),
    ("02", "Nem uma.", 0.30),
    ("03", "E não é porque ele bate mais forte.", 0.26),
    ("04", "É porque ele sabe lutar com todos.", 0.30),
    ("05", "Cada adversário entrega um jeito.", 0.24),
    ("06", "Ele copia. Na hora.", 0.28),
    ("07", "Sete lutas. Sete estilos. Zero derrotas.", 0.34),
    ("08", "Mas tem um cara que ele nunca conseguiu copiar.", 0.30),
    ("09", "Ele mesmo.", 0.36),
    ("10", "Então me diz: quem você é, quando não pode ser mais ninguém?", 0.60),
]

cfg = EspeakConfig(lib_path=str(espeakng_loader.get_library_path()),
                   data_path=str(espeakng_loader.get_data_path()))
t0 = time.time()
k = Kokoro(M, V, espeak_config=cfg)
print(f"modelo carregado em {time.time()-t0:.1f}s")

SR_TARGET = 24000
meta = []
cursor = 0.0
total_synth = 0.0
for lid, text, pause in LINES:
    t = time.time()
    audio, sr = k.create(text, voice="pm_alex", speed=1.06, lang="pt-br")
    dt = time.time() - t
    total_synth += dt
    assert sr == SR_TARGET, sr
    audio = np.asarray(audio, dtype=np.float32)
    # normaliza por linha para nivelar dicção (a mixagem final iguala de novo)
    peak = float(np.abs(audio).max())
    if peak > 0:
        audio = audio * (0.85 / peak)
    # tira silêncio digital nas pontas (Kokoro às vezes deixa 100-200ms)
    env = np.abs(audio)
    thr = max(1e-4, env.max() * 0.02)
    idx = np.where(env > thr)[0]
    if len(idx):
        a = max(0, idx[0] - 240); b = min(len(audio), idx[-1] + 480)
        audio = audio[a:b]
    dur = len(audio) / sr
    sf.write(f"{OUT}/line_{lid}.wav", audio, sr)
    words = text.replace(":", " ").replace(",", " ").split()
    meta.append({"id": lid, "text": text, "dur": round(dur, 3), "pause": pause,
                 "start": round(cursor, 3), "words": words,
                 "synth_s": round(dt, 2)})
    cursor += dur + pause
    print(f"  line_{lid}: {dur:5.2f}s  synth {dt:4.2f}s  '{text[:48]}'")

with open(f"{OUT}/timing.json", "w") as f:
    json.dump({"voice": "pm_alex", "speed": 1.06, "sr": SR_TARGET,
               "lines": meta, "vo_end": round(cursor, 3)}, f, ensure_ascii=False, indent=1)
print(f"\nTOTAL fala = {cursor:.2f}s   synth total = {total_synth:.1f}s (RTF {total_synth/cursor:.2f})")
print(f"30fps -> {int(round(cursor*30))} quadros de fala")
