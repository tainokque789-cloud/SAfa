# -*- coding: utf-8 -*-
"""Sintese de voz pt-BR via libespeak-ng (wheel oficial espeakng-loader, via ctypes).

Contexto (ver build_install.log): TTS neural Piper instalado via pip, mas a voz
pt_BR e inalcancavel na allowlist de rede (huggingface.co e
release-assets.githubusercontent.com bloqueados; espelhos GitHub sem .onnx real).
Fallback declarado: espeak-ng com voz pt-BR+f2, taxa nominal 190 (~155 wpm
efetivos medidos), pos-processo leve na montagem do audio.

Chaves empiricas validadas nesta maquina:
 - espeak_Initialize(1=RETRIEVAL, 0, data, 0); callback mantido vivo (referencia global).
 - espeak_Synth(..., position_type=1, end_position=0, flags=0/AUTO) -> UTF-8 correto.
   (flags=4 alonga a fala ~5x; NAO usar.)
 - espeak_SetParameter(1=RATE, valor, 0) apos SetVoiceByName; wpm efetivo ~0.82*nominal.
"""
import ctypes, os, sys, wave, json
import numpy as np
import espeakng_loader

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script_main import LINES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "work", "tts")
os.makedirs(OUT, exist_ok=True)

VOICE = b"pt-BR+f2"
RATE_NOMINAL = 172
PITCH = 52

_d = os.path.dirname(espeakng_loader.__file__)
lib = ctypes.CDLL(os.path.join(_d, "libespeak-ng.so"))
DATA = os.path.join(_d, "espeak-ng-data").encode()

CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
_samples = []
def _cb(wav, n, ev):
    if n and wav:
        _samples.extend(wav[i] for i in range(n))
    return 0
_cbk = CALLBACK(_cb)  # referencia viva obrigatoria (senao GC libera o trampolim)
lib.espeak_SetSynthCallback.argtypes = [CALLBACK]
lib.espeak_SetSynthCallback(_cbk)
_ret = lib.espeak_Initialize(1, 0, DATA, 0)
SR = lib.espeak_ng_GetSampleRate()
_vrc = lib.espeak_SetVoiceByName(VOICE)
lib.espeak_SetParameter(1, RATE_NOMINAL, 0)  # RATE
lib.espeak_SetParameter(2, PITCH, 0)         # PITCH
print(f"[tts] lib ok sr={SR} init_ret={_ret} voice_rc={_vrc} voz={VOICE.decode()} rate_nom={RATE_NOMINAL}")

def synth_line(text):
    del _samples[:]
    b = text.encode("utf-8")
    rc = lib.espeak_Synth(b, len(b), 0, 1, 0, 0, None, None)
    lib.espeak_Synchronize()
    a = np.array(_samples, dtype=np.float32)
    # apara silencio principal/final (mantem folga pequena)
    if len(a) == 0:
        raise RuntimeError(f"linha sem audio (rc={rc}): {text!r}")
    thr = 40.0  # ~ -62 dBFS
    idx = np.where(np.abs(a) > thr)[0]
    i0 = max(0, idx[0] - int(0.03 * SR))
    i1 = min(len(a), idx[-1] + int(0.09 * SR))
    return a[i0:i1]

total_words = 0
records = []
for i, L in enumerate(LINES):
    a = synth_line(L["text"])
    dur = len(a) / SR
    words = len(L["text"].replace("—", " ").replace("...", " ").split())
    total_words += words
    path = os.path.join(OUT, f"line_{i:02d}.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.clip(a, -32768, 32767).astype("<i2").tobytes())
    records.append(dict(index=i, text=L["text"], wav=path, duration=dur, words=words))
    print(f"[tts] linha {i}: {dur:.2f}s ({words} palavras, {words/dur*60:.0f} wpm) pico={np.abs(a).max():.0f} :: {L['text'][:52]}")

try:
    lib.espeak_Terminate()
except Exception:
    pass

total_dur = sum(r["duration"] for r in records)
print(f"[tts] total falado={total_dur:.2f}s palavras={total_words} media={total_words/total_dur*60:.0f} wpm")
with open(os.path.join(OUT, "durations.json"), "w", encoding="utf-8") as f:
    json.dump(dict(sr=SR, voice=VOICE.decode(), rate_nominal=RATE_NOMINAL, pitch=PITCH,
                   lines=records, total_spoken=total_dur, total_words=total_words), f, ensure_ascii=False, indent=2)
print("[tts] durations.json gravado")
