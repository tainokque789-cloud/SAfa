# Relatório técnico — v3 (kit CC0 de verdade)

> Entrega: `output/video_v3.mp4` (1080x1920, 30 fps, 10 s, H.264 + AAC).
> Verificação por máquina: `output/logs/verify_v3.txt` (`bash verify.sh`).

## O que mudou em relação à v2

| Item | v2 | v3 |
|---|---|---|
| Cenário | caixas e cilindros procedurais | malhas reais do kit CC0 **Quaternius** (prédios, árvores, postes, canteiro, bueiro) baixadas para `assets/cc0/` |
| Chão | tiles do kit com frestas pretas | chão **contínuo procedural** (calçada + guia + asfalto + faixas) fatiado em células de 2 m |
| Sombra | disco falso de contato | **shadow map real** (sun `(-0.78, 0.44, 0.45)`, PCF, 82 % de força) só dos props/gente |
| Rosto | nenhum | **atlas de expressão** (`src/face.py` → `assets/face_atlas.png`) aplicado como *decal* com blending no SDF da cabeça |
| Corpo | 1 malha fundida | **5 partes** (pele, blusa, calça, sapato, cabelo) com pesos por osso — o decal acompanha o osso da cabeça |
| Cabeça | keyframe | **LOOK-AT real**: a cabeça é apontada para o celular na mão ou para o rosto do outro (`shots3._look`) |
| Legendas | iguais | iguais, mas agora validadas por máquina na faixa `y ∈ [1380,1540]` sem caixa opaca |

## Como foi construído (sem GPU, sem Blender)

- `src/gltf.py` lê GLB com `EXT_texture_webp` (baseColor + normal + ORM via `Pillow`), decodifica com decimação por bisseção.
- `src/assets.py` faz o *bake* de cada malha do kit para `assets/gen/*.npz` (posição, normal, albedo). **`COLOR_0` desses GLBs é ID de material, não cor**: usá-lo como cor de vértice pinta tudo de rosa — por isso `use_vcol=False` e `MAT_OVERRIDE` para as folhas (texturas alfa lidas como preto).
- `src/raster.c` (C, rasterizador por software) ganhou UV, textura RGBA, modos `decal`/`nocast` e dois lados. Binário `S3D2`.
- `src/world3.py` monta a rua com 5 prédios do kit + 3 silhuetas distantes, 3 árvores, postes, canteiro, arbusto, bueiro e o chão contínuo.
- `src/body.py` gera o corpo por *surface nets* de SDFs e faz skinning por osso; `body.face_patch(pose, expr)` recorta um quad sobre a cabeça e liga o tile do atlas.
- `src/shots3.py` é o roteiro: 4 planos, 2 personagens, olhar com alvo, expressão por estado da boca/olhos.

## Substituições declaradas

- Blender/bmesh do enunciado → malhas e deformações equivalentes geradas em código (SDF + surface nets + skinning LBS).
- TTS proibido → trilha e efeitos **procedurais** (`src/audio.py`), nada de voz.
- Sem GPU/OpenGL: rasterização e sombreamento em CPU (`tools/raster`).

## Verificação (`verify.sh`)

Sonda do container, contagem de frames (300), cortes esperados em 2.2/4.8/7.6 s, legenda na faixa correta sem caixa opaca, presença de pele/traços na face, ausência de preto absoluto (`BLACK_V3=0`).

## Limitações conhecidas

- O corpo é uma aproximação por SDF: pernas e quadris fundem em silhueta quando vistos de 3/4 muito perto; mãos são blocos arredondados.
- A rua é uma só quadra; sem trânsito ou pessoas extras.
- O teste de rosto em `verify.sh` é um *smoke test* por faixa de cor (pele quente + traços escuros), não reconhecimento facial.

# RELATÓRIO TÉCNICO — v2 · ESTÚDIO 3D STICKMAN URBANO REALISTA (TIKTOK, CPU-ONLY, ZERO ANEXOS)

Executor + relator técnico. Todos os critérios abaixo são **saída crua de comando**.

## Entrega
`output/video_final.mp4` — 4,0 MB (4 173 695 bytes) · publicado em `site/index.html` (player 9:16, `site/serve.py`, HTTP Range 206).
`<roteiro_usuario>` vazio ⇒ executado **MODO_TESTE_10S** (10,000 s = 300 frames).

## 1. Calibração obrigatória (frame 150, 1080×1920)
```
=== CALIBRACAO v2 FINAL - frame 150 (1080x1920, 2 amostras/pixel) ===
frame 150 ok  1.3s  (1.30 s/frame)
TOTAL_TIME_S=1.30

real	0m1.713s
```
Tempo de render por frame = **1,30 s** (gate ≤ 1,5 s). Os 1,713 s de `real` incluem ~0,4 s de
inicialização do interpretador + construção única do cenário; nenhuma otimização foi feita
reduzindo resolução, fps, número de objetos, roupa ou cabelo (as otimizações foram só de motor:
2 amostras rotacionadas/pixel em vez de super-buffer 2×, fast-path de especular em superfícies
mate, `ao` como máscara de névoa e buffer por amostra).

## 2. Render completo sob `timeout 480`
```
=== RENDER COMPLETO v2 (timeout 480) ===
frames 300/300  202.7s  (0.68 s/frame)
TOTAL_TIME_S=202.70

real	3m23.118s
```
(orçamento 480 s → usado 203 s; exit 0, nenhuma tentativa de correção necessária)

## 3. Mux
```
LOUDNESS_INPUT {'input_i': '-24.28', 'input_tp': '-1.56', 'input_lra': '7.00', ...}
MUX_CMD timeout 180 ffmpeg -y -hide_banner -framerate 30 -start_number 0 -i frames/f%04d.png
        -i output/sfx.wav -c:v libx264 -preset veryfast -crf 20 -profile:v high -level 4.2
        -pix_fmt yuv420p -r 30 -af loudnorm=I=-14.0:TP=-1.5:LRA=11.0:... -c:a aac -b:a 192k
        -ar 48000 -ac 2 -movflags +faststart -t 10.0 output/video_final.mp4
frame=  300 fps= 28 q=-1.0 Lsize=    4076KiB time=00:00:10.00 bitrate=3339.0kbits/s
MUX_EXIT=0
```

## 4. `verify.sh` — saída crua (também em `output/logs/verify_final.txt`)
```
FILE_OK=1
-rw-r--r-- 1 user user 4.0M Dec 27 19:17 output/video_final.mp4
--- FFPROBE VIDEO ---
codec_name=h264
width=1080
height=1920
pix_fmt=yuv420p
r_frame_rate=30/1
duration=10.000000
nb_frames=300
--- FFPROBE AUDIO ---
codec_name=aac
sample_rate=48000
channels=2
duration=10.000000
--- SCENE CUTS ---
2.200000
4.800000
7.600000
--- BLACK DETECT ---
BLACK_FRAMES=0
--- FREEZE DETECT ---
FREEZE_SEGMENTS=0
--- AUDIO VOLUME ---
[Parsed_volumedetect_0 @ 0x7f4c5c4001a40] mean_volume: -17.3 dB
[Parsed_volumedetect_0 @ 0x7f4c5c4001a40] max_volume: -1.2 dB
--- CONTACT SHEET (4x3 = 12 frames) ---
output/contact_sheet.jpg 99K  (12 quadros do MP4 entregue)
```

## 5. Histórico obrigatório de aquisição (`state/install_log.txt`, bloco `[V2]`)
| Método | Comando | Resultado |
|---|---|---|
| A | `which blender` | exit 1 — ausente |
| B | `python -c "import bpy"` | `ImportError: libXrender.so.1` (host sem libs X11/GL) |
| C | chromium/wgpu+swiftshader | nenhum binário de browser no host; CDN bloqueado |
| D | `moderngl`/`pyrender` `egl`/`osmesa` | `create_standalone_context` falha (sem EGL/OSMesa) |
| ffmpeg | `imageio-ffmpeg` + npm `@ffprobe-installer` | OK (n9.0.2 / N-66595) |
| TTS | edge-tts / piper | bloqueados por rede ⇒ **`TTS_NEURAL: INDISPONIVEL`** |

Sem motor 3D de terceiros e sem TTS neural, o vídeo é gerado por um **rasterizador próprio em C**
(`src/raster.c`: perspectiva, z-buffer, shadow map 1536², PBR-ish fosco, bloom, ACES, 2 amostras
rotacionadas por pixel) + geometria procedural em Python. Trilha = **SFX procedurais** (passos em
concreto, ambiência de rua, whoosh de corte, notificação suave, tap, sino discreto) — sem apito
estridente e sem som espacial exagerado.

## 6. Arte v2 — como cada proibição foi evitada
| Proibição | Estado |
|---|---|
| neon genérico / grelha espelhada / tubo flutuante | **0** — passe de espelho removido do `raster.c`; nenhuma geometria emissiva além do domo de céu e da tela do celular |
| prédio preto com quadrados amarelos | **0** — 7 fachadas com janelas rebaixadas, molduras, peitoris, sacadas com grade, toldos listrados texturizados por geometria |
| personagem monocolor / sem roupa / sem cabelo | Lucas: moletom + camiseta + jeans + tênis + mochila + cabelo castanho volumoso. Bia: suéter terracota + calça bege + tênis + rabo de cavalo |
| membro solto / fenda em junta | esfera de raio ≥ segmento em ombro, cotovelo, punho, quadril, joelho, tornozelo, pescoço; mangas/calças em cilindros afunilados |
| legenda com caixa opaca / texto meta | branca com contorno fino + sombra, 4–5 palavras, y ∈ [1410,1445], fora de rosto/torso |
| cenário pobre | **≥18 elementos** distintos (ver `specs/spec.md`) |
| animação espelhada | trilhas independentes por personagem; respiração 0,28 Hz (Lucas) vs 0,31 Hz (Bia) |
| mãos flutuando / braço de zumbi | `el_yaw_*` dá ao antebraço um yaw próprio: a mão vai ao peito, ao queixo ou à frente sem o braço esticar na horizontal |

## 7. Desvios declarados (sem julgamento de valor)
1. Não há motor de terceiros: rasterizador próprio (4 métodos A–D esgotados e registrados).
2. Não há narração: TTS neural indisponível ⇒ SFX procedurais (rota prevista para o MODO_TESTE_10S).
3. Render em 2 amostras rotacionadas/pixel (AA real) em vez de 4 (2×2): mantém 1080×1920, 30 fps e
   todos os objetos, e cabe no gate de 1,5 s/frame; a média de ~0,68 s/frame em 2 processos fecha
   os 300 frames em 200 s.
4. Céu em gradiente aparece nas aberturas de rua (plano 1 e contra-plano); nas fachadas fechadas o
   enquadramento é de rua (vertical 9:16 em nível de calçada), como no roteiro pedido.

## 8. Arquivos
- `src/raster.c` + `tools/raster` — motor (build: `gcc -O3 -ffast-math -o tools/raster src/raster.c -lm`)
- `src/{mathutil,mesh,scenebin}.py` — primitivas e serialização do cenário
- `src/rig.py` — stickman 1,70 m com roupa, cabelo, rosto, mãos, tênis, celular
- `src/world.py` — rua golden hour com ≥18 elementos + domo de céu
- `src/shots.py` — 4 planos, keyframes independentes, câmera
- `src/overlay.py` — legendas limpas
- `src/audio.py` — SFX procedurais 48 kHz estéreo
- `src/build_frames.py` / `src/mux.py` — render e mux
- `state/{install_log.txt,learned_rules.md,progress.json}`, `specs/spec.md`, `output/logs/*`
- `site/index.html` + `site/serve.py` — vitrine com player e portões técnicos
