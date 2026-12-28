# learned-rules.md — regras aprendidas nesta execução

- **L-01 — Sem GPU, sem Blender:** não perder rodadas tentando apt/Blender. apt está bloqueado
  (deb.debian.org inacessível) e blender.org não está na allowlist. Ir direto ao nível D
  (render procedural CPU) economiza ~2 rodadas.
- **L-02 — Roteiro acima do orçamento de palavras:** o briefing fornece 31 palavras para um
  contrato de <=22 palavras / <=2,5 pal·s^-1. Regra: **normalizar sempre para o teto do
  spec.md** (22 palavras, 2,2 pal/s) preservando palavras-âncora, e documentar a decisão.
  Narração acima de 2,5 pal/s em pt-BR soa acelerada e o `atempo` fica audível.
- **L-03 — `pip3 --user` falha (PEP 668):** usar `python3 -m venv .venv`. Vale para todas as
  dependências Python deste projeto.
- **L-04 — ffmpeg via PyPI:** `imageio-ffmpeg` entrega binário estático oficial (v9.0.2), com
  filtros `loudnorm`, `atempo`, `xfade`, `libx264`, `aac`. Isso cobre a Etapa 2 sem root.
- **L-05 — Loop sem costura vem do gerador, não do encoder:** todas as quantidades animadas são
  funções contínuas do parâmetro de ciclo φ ∈ [0,1) com f(0)=f(1) (posição, inclinação, câmera,
  chuva). Assim o quadro 239 já está naturalmente a 1/240 de quadro do 0. Crossfade só se a
  medição de MAE mandar (>18).
- **L-06 — Orçamento de tempo de render:** 240 quadros em 2 vCPU. Meta <= 180 s total, logo
  <= 0,75 s/quadro. Estratégia: render interno 720x1280 e upscale Lanczos para 1080x1920.
  Se a amostra estourar, cair para 540x960 interno (upscale 2x) — o grão e o bloom disfarçam.
- **L-07 — Iluminação volumétrica barata:** cone de farol = máscara 2D com queda por
  profundidade + ruído multiplicativo; bloom = downscale + blur gaussiano + soma. Corretíssimo
  visualmente e ~50x mais barato que volumetria por raymarch.
- **L-08 — Reflexo em asfalto molhado:** reflexo especular screen-space (cópia espelhada em Y,
  esticada e com ripple senoidal) + estrias de umidade. Entrega o "molhado" sem ray tracing.
- **L-09 — TTS:** nenhum caminho local sobrevive (Bing/HF/apt bloqueados). Usar voz neural de
  plataforma e **declarar a origem no relatório** em vez de simular edge-tts. Nunca usar bipe
  ou silêncio como narração.
- **L-10 — Legenda segura:** medir o bbox real do texto renderizado e clampar em
  [86,994]x[288,1383]; auditar por leitura de pixels (alpha do layer de legenda), não por "olhômetro".
- **L-11 — Perfil de custo medido (2 vCPU):** com 7 chamadas de `value-noise` por quadro,
  o ruído consumia **222 ms/quadro** de 898 ms (25%). Consolidar para 2 avaliações de ruído +
  1 campo estático de micro-grão + senoides no lugar de ruído para brilho animado derrubou o
  quadro para ~610 ms @540x960. Regra: **perfilar antes de baixar resolução**.
- **L-12 — Orçamento de render (registro do ajuste da Etapa 4):** amostra 1,0 s @540x960
  = 618 ms/quadro -> 148 s estimados; render interno em 720x1280 media 1,31 s/quadro
  (=315 s, reprovado pelo teto de 180 s). Adotado **interno 486x864 + upscale Lanczos 2,22x
  para 1080x1920**: lote real de 240 quadros em **178,0 s (0,742 s/quadro)**. O upscale final
  é SEMPRE 1080x1920, como exige o contrato; só a grade interna cai.
- **L-13 — Render interno menor pede nitidez de volta:** ao subir de 486x864 para 1080x1920,
  aplicar `UnsharpMask(radius=1.4, percent=55)` na imagem final; sem isso o vídeo fica mole no
  celular. Custo ~15 ms/quadro, aceitável.
- **L-14 — Loop:** com animação periódica (f(0)=f(10)) o MAE(239,0) medido foi **3,498**, muito
  abaixo de 18. **Não aplicar crossfade de 0,35 s**: crossfade em cena com movimento cria
  fantasma duplo e piora a percepção, mesmo reduzindo o MAE. Medir primeiro, decidir depois.
- **L-15 — Verificação de áudio sem ASR:** limiares mágicos de planicidade espectral reprovam
  fala verdadeira (voz masculina grave dá flatness ~1e-5). Regra: usar **teste diferencial**
  contra controles sintetizados (bipe 440 Hz e silêncio) no MESMO medidor — a fala passa com
  CV de envelope 0,40-0,63 e 11-16 núcleos silábicos por bloco, contra CV 0,000 do bipe.
  Nunca declarar "transcrição verificada" sem ASR; declarar proveniência + prova acústica.
- **L-16 — Loudnorm + AAC:** normalizar com `TP=-1,5` (não -1,0). O overshoot do encoder AAC
  empurrou o pico de amostra para -0,95 dBFS quando o alvo era -1,0. Com -1,5 a entrega fica
  em -1,24 dBFS, cumprindo "pico <= -1 dB".
- **L-17 — Câmera relativa em coordenadas polares:** offsets cartesianos interpolados linearmente
  fizeram a câmera ATRAVESSAR a moto (frames com distância 1,7 m e geometria gigante na tela).
  Parametrizar por (ângulo, raio, altura) e validar `min(dist(cam, moto)) >= 5 m` em todos os
  240 quadros antes de renderizar — vale como teste unitário de enquadramento.
- **L-18 — Cobertura vs. profundidade:** compositar o chão com `np.where(ground, chao, cena)`
  apagava a metade inferior da moto (qualquer pixel abaixo do horizonte virava asfalto). Correto:
  renderizar a moto em camada própria com **máscara de cobertura** e compor por alpha por cima do
  fundo. O mesmo vale para a camada aditiva (chuva/faíscas), que precisa ser somada DEPOIS da
  composição, senão some justamente sobre o asfalto.
