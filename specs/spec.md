# Spec — Recriação 20s estilo TikTok (Av. Paulista / ar-condicionado)

## Objetivo
Recriar por código, em 3D procedural CPU-only, os primeiros 20 segundos do vídeo
`ssstik.io_1798223363174.mp4` (9:16): stickmen 3D, cenário paulistano detalhado,
narração masculina jovem PT-BR, edição de retenção TikTok, site local com porta aberta.

## Cenas (ordem fixa)
| # | Tempo | Descrição | Fala |
|---|-------|-----------|------|
| 1 | 00:00–00:02 | Av. Paulista pôr do sol: calçada pedra portuguesa P&B, ônibus verde `675A PAULISTA`, placa `Av. Paulista`, fios aéreos. Vitor (camiseta amarela, calça azul, mochila, fone, celular) caminha para a câmera. | "E se tu tivesse andando pelas ruas de São Paulo e, do nada..." |
| 2 | 00:02–00:05.5 | Whip tilt vertical pela fachada bege manchada; AC se solta (cabos/tubos); corte zenital da queda sobre Vitor. | "...um ar-condicionado caísse na tua cabeça?" |
| 3 | 00:05.5–00:08.5 | Plano médio de Vitor; `BANCA` colorida e transeunte ao fundo. | "O Vitor só tava passando na calçada." |
| 4 | 00:08.5–00:12.5 | Pan subindo pelos andares (`8º`, `9º`, `10º`) até 2 técnicos (macacão azul, capacete amarelo) no balancim com a unidade `35 kg`. | "Dez andares acima, dois caras faziam a manutenção da máquina." |
| 5 | 00:12.5–00:15.5 | Close no suporte metálico em L rachando o concreto. | "Daí o suporte soltou da parede." |
| 6 | 00:15.5–00:17.5 | Balancim recua; técnicos assustados; unidade de 35 kg cai. | "Trinta e cinco quilos no ar." |
| 7 | 00:17.5–00:20 | Tracking da queda + velocímetro flutuante (`26 → 33 → 35 → 48 → 62 km/h`). | "No primeiro segundo, ela já tá a trinta e cinco por hora." |

## Critérios de aceitação
- **AC-1:** `web/video_final.mp4` em 1080x1920, H.264/AAC, 20s (±1s).
- **AC-2:** Todas as 7 cenas presentes, na ordem certa.
- **AC-3:** Stickmen 3D consistentes (fábrica única `buildStickman3D(config)`), acessórios ancorados (mochila, fone, celular, capacete).
- **AC-4:** Cenário paulistano detalhado: pedra portuguesa, concreto manchado, janelas/varandas, ônibus, banca, pôr do sol com fog.
- **AC-5:** Edição TikTok: hook 0–1,5s, troca de câmera a cada 1,5–2,5s, easing não-linear, camera shake no estalo/queda, legendas caixa-alta palavra-por-palavra (destaque amarelo/laranja), velocímetro na cena 7.
- **AC-6:** Voz masculina jovem natural PT-BR (neural, nunca espeak/pyttsx3) + SFX leves; pico <= -1,0 dB; loudness ~-14 LUFS.
- **AC-7:** Zero frames pretos/congelados no `contact_sheet.jpg` (24+ frames inspecionados).
- **AC-8:** `memory-bank/learned-rules.md` preenchido + servidor local HTTP 200 (página e .mp4) em porta aberta (8080 ou 8081–8090).

## Restrições
- CPU-only (2 vCPU, ~4 GB RAM, sem GPU). Rede restrita a github.com/codeload/api.github.com/npmjs/pypi.
- Entrega obrigatória: vídeo renderizado e testado (não só código), site local aberto.
