# Áudio (public/audio)

Assets locais, determinísticos. O `timing.ts` referencia os nomes em `sfx[]` e a
narração por beat; nada é carregado da rede (audit A2).

| Arquivo | Uso | Característica |
|---|---|---|
| `vo.mp3` | narração (TTS ou gravação) | ≤ 85% da duração de cada beat |
| `bed.mp3` | trilha de fundo | loop 8–15 s, ducking −3 dB sob a voz |
| `knock-1.mp3`, `knock-2.mp3` | batida na porta (gancho) | seco, ataque 20 ms |
| `heartbeat.mp3` | tensão (beat `tension`) | grave, mono |
| `creak.mp3` | porta abrindo | rangido curto |
| `sting.mp3` | revelação | impacto 0,4 s |
| `meow.mp3` | punchline do gato | curto, alto |
| `pop.mp3` | CTA | clique leve |

Regras:

* Mono para SFX (economiza e evita fase estranha no celular).
* Pico de SFX em −12 dBFS; voz integrada ≈ −6 LUFS; trilha ≈ −16 LUFS.
* Nome do arquivo = nome no `sfx[]`. Sem espaço, sem acento, sem caixa alta.
* Se um cue não tem arquivo, **o beat map está incompleto** — não silencie o cue.
