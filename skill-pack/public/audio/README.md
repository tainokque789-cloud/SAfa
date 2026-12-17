# Áudio (public/audio)

**O vídeo entregue nunca sai mudo.** Todo arquivo daqui é local e
determinístico: nada vem da rede (audit A2), nada depende de relógio.

## O que é gerado por script

`node scripts/make-audio.mjs` (ou `npm run audio`) sintetiza trilha e SFX em
Node (osciladores + envelope + PRNG com semente fixa) e converte para MP3 com o
ffmpeg do compositor. O ffmpeg disponível é enxuto (não tem `anoisesrc`,
`aevalsrc`, `lowpass`), por isso a síntese é feita em JS.

| Arquivo | Uso | Característica |
|---|---|---|
| `bed.mp3` | trilha (60 s) | sub pulsado 92 BPM + drone A2/E3 + hats; pico −9 dBFS |
| `sfx/knock-1.mp3`, `sfx/knock-2.mp3` | batida na porta | corpo 96 Hz + transiente 6 ms |
| `sfx/heartbeat.mp3` | tensão | dois thumps graves |
| `sfx/creak.mp3` | porta abrindo | serra 180→90 Hz com stick-slip |
| `sfx/sting.mp3` | reveal | cluster dissonante + cauda 58 Hz |
| `sfx/meow.mp3` | punchline do gato | glide 720→480 Hz com vibrato |
| `sfx/pop.mp3` | CTA | blip 880→180 Hz |

## Locução (voz)

**Uma locução por beat**, em `public/audio/vo/<historia>/<beat>.mp3`
(ex.: `public/audio/vo/cidade/reveal.mp3`). O texto é o `narration` do beat no
beat map; a voz é TTS de qualidade (nunca `espeak`/`say` do sistema, que soa
robótico e mata a retenção).

Regra de encaixe: o clipe **cabe** no beat (senão invade o próximo e a legenda
dessincroniza). `scripts/check-audio.mjs` reprova se estourar.

## Regras

* Nome do arquivo = nome no `sfx[]`. Sem espaço, sem acento, sem caixa alta.
* Cue declarado no beat map **sem arquivo** = beat map incompleto: o gate G9
  reprova o pipeline (não silencie o cue).
* Beat com `narration` e sem `vo/<beat>.mp3` = G9 reprova (defeito "vídeo mudo").
* Pico de SFX ≈ −12 dBFS, voz à frente da trilha; a trilha abaixa (ducking
  0,42×) enquanto há voz — isso vive em `src/components/AudioTimeline.tsx`.
