#!/usr/bin/env python3
"""Patch 7 (gauntlet rodada 1 -> correcao do seam de audio do mini):
- brisa do mini passa a ser exatamente periodica em 20 s (ruido de 20 s filtrado
  circularmente via FFT + LFO de 20 s, estendido por copia dos primeiros 0,25 s);
- crossfade de 0,25 s passa a misturar a cauda com o MATERIAL DE CONTINUACAO
  x[20s:20.25s] (em vez de x[0:0.25s]), garantindo salto de emenda = passo normal."""
import sys
P = "/home/user/SAfa/studio_3d/src_py/audio_build.py"
s = open(P).read()

def rep(old, new, nome):
    global s
    n = s.count(old)
    if n != 1:
        print(f"FALHOU [{nome}]: ocorrencias={n}"); sys.exit(1)
    s = s.replace(old, new); print(f"OK [{nome}]")

rep("""# brisa: ruido filtrado com LFO de 20 s (fecha o ciclo)
tt = np.arange(int(TOTAL_MINI * SR)) / SR
noise = rng.standard_normal(len(tt))
breath = fft_filter(noise, "lp", 700) * (0.55 + 0.45 * np.sin(2 * np.pi * tt / 20.0))
breath *= 0.05 / (np.abs(breath).max() + 1e-9)""",
"""# brisa: ruido de EXATOS 20 s filtrado circularmente (FFT) + LFO de 20 s ->
# componente exatamente periodica; estendida com copia dos primeiros 0,25 s.
n20 = int(20.0 * SR)
tt20 = np.arange(n20) / SR
noise20 = rng.standard_normal(n20)
breath20 = fft_filter(noise20, "lp", 700) * (0.55 + 0.45 * np.sin(2 * np.pi * tt20 / 20.0))
breath20 *= 0.05 / (np.abs(breath20).max() + 1e-9)
breath = np.concatenate([breath20, breath20[:int(0.25 * SR)]])""", "breath periodica")

rep("""w = np.linspace(0, 1, NX)[:, None] if False else np.linspace(0, 1, NX)
headL = miniL[:NX].copy(); headR = miniR[:NX].copy()
yL[-NX:] = miniL[N20 - NX:N20] * (1 - w) + headL * w
yR[-NX:] = miniR[N20 - NX:N20] * (1 - w) + headR * w""",
"""w = np.linspace(0, 1, NX)
# crossfade com o material de continuacao x[20s:20.25s]: no loop, o salto vale
# |x[0.25s-] - x[0]| = passo normal (sem clique), pois x e 20s-periodico.
yL[-NX:] = miniL[N20 - NX:N20] * (1 - w) + miniL[N20:N20 + NX] * w
yR[-NX:] = miniR[N20 - NX:N20] * (1 - w) + miniR[N20:N20 + NX] * w""", "crossfade continuacao")

open(P, "w").write(s)
print("patch7 completo")
