#!/bin/bash
# Cadeia TTS A -> B -> C -> D. Registra TUDO em work/tts_log.txt
cd "$(dirname "$0")/.." || exit 1
mkdir -p work output
LOG=work/tts_log.txt; : > "$LOG"
TEXT=$(tr '\n' ' ' < scenes/script.txt)
say() { echo "[TTS] $*" | tee -a "$LOG"; }

# --- Metodo A: API neural configurada (chaves em env) ---
say "Metodo A (API neural via env): checando OPENAI_API_KEY/ELEVENLABS_API_KEY/AZURE_SPEECH_KEY ..."
if [ -n "$OPENAI_API_KEY" ] || [ -n "$ELEVENLABS_API_KEY" ] || [ -n "$AZURE_SPEECH_KEY" ]; then
  say "A: chave presente, mas nenhum cliente neural configurado no repo -> FALHA-DE-CONFIG"
else
  say "A: FALHA (nenhuma chave de API neural configurada no ambiente)"
fi

# --- Metodo B: edge-tts ---
say "Metodo B (edge-tts pt-BR-AntonioNeural): tentando ..."
if timeout 60 .venv/bin/edge-tts --voice pt-BR-AntonioNeural --text "$TEXT" --write-media work/voice_edge.mp3 >>"$LOG" 2>&1 \
   && [ -s work/voice_edge.mp3 ]; then
  say "B: OK -> work/voice_edge.mp3"
else
  say "B: FALHA (ver erro acima no log)"
fi

# --- Metodo C: piper-tts pt_BR ---
say "Metodo C (piper-tts pt_BR-fabes-medium): baixando modelo de rhasspy/piper-voices (HF) ..."
VM=pt_BR-fabes-medium
if timeout 60 curl -sL -o work/$VM.onnx "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/fabes/medium/$VM.onnx" \
   && timeout 30 curl -sL -o work/$VM.onnx.json "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/fabes/medium/$VM.onnx.json" \
   && [ -s work/$VM.onnx ] && [ $(stat -c%s work/$VM.onnx) -gt 1000000 ]; then
  say "C: modelo OK ($(stat -c%s work/$VM.onnx) bytes), sintetizando ..."
  if timeout 180 .venv/bin/python -m piper --model work/$VM.onnx --config work/$VM.onnx.json \
       --output_file work/voice_piper.wav < scenes/script.txt >>"$LOG" 2>&1 && [ -s work/voice_piper.wav ]; then
    say "C: OK -> work/voice_piper.wav"
  else
    say "C: FALHA na sintese (ver erro acima)"
  fi
else
  say "C: FALHA no download do modelo (host inacessivel/tamanho invalido; bytes=$(stat -c%s work/$VM.onnx 2>/dev/null || echo 0)) -- ver curl -v no log se houver"
fi

# --- Metodo D: declaracao ---
if [ -s work/voice_edge.mp3 ]; then say "RESULTADO: Metodo B (edge-tts) selecionado."
elif [ -s work/voice_piper.wav ]; then say "RESULTADO: Metodo C (piper-tts) selecionado."
else
  say "RESULTADO: Metodo D (audio procedural musica+SFX). Narracao neural = FALHA DECLARADA (constitution §3: proibido aprovar voz robotica/procedural como PASS)."
  echo "D" > work/tts_method.txt
fi
[ -s work/voice_edge.mp3 ] && echo "B" > work/tts_method.txt
[ -s work/voice_piper.wav ] && echo "C" > work/tts_method.txt
cat "$LOG"
