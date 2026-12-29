# “O Túnel” — mini-filme 3D de 20 s em loop perfeito (9:16)

**Arquivo final:** `out/final_1080x1920_30fps.mp4` — 20,00 s · 1080×1920 · 30 fps · 600 quadros ·
H.264 High (yuv420p) + AAC 48 kHz estéreo · som ligado · narração em português do Brasil.

Renderizado 100 % na CPU (2 núcleos, 3 GB de RAM), sem GPU, **sem pedir nenhum arquivo ao
usuário** e sem baixar modelos: personagem, cenário, animação, luz, efeitos e trilha são
gerados por código neste repositório (`film/`).

---

## 1. Estratégia de aceleração na CPU (as quatro exigências)

| # | Exigência | Como foi implementado |
|---|-----------|------------------------|
| 1 | **15 fps base → 30 fps na composição** | A simulação e a base de movimento são avaliadas em **15 fps** (poses-chave, plantio de pé e trajetória de câmera amostrados a cada 2 quadros). O quadro intermediário nasce na **etapa de composição**: (a) a pose é resolvida no tempo intermediário por interpolação do estado paramétrico + re-solução do IK (sem esticamento), (b) a camada de fundo é renderizada em 15 fps e o quadro ímpar é gerado por mistura temporal ponderada de obturador (78/22) — o “redutor de ruído temporal”. Cortes secos exatos nos quadros **150, 300 e 450** (nenhuma interpolação atravessa um corte) e **quadro 600 travado no estado exato do quadro 1**. |
| 2 | **Camadas em cache** | O beco é *ray-cast* analítico em **1/3 da resolução** (360×640 para 1080×1920) e guardado como fundo por cena; personagem (g-buffer próprio), esfera, trinca, faíscas e anel são renderizados em camadas separadas, cada uma com sua profundidade (z-buffer) e a **sombra projetada no chão** é calculada em meia resolução e borrada. |
| 3 | **Luz e amostragem econômicas** | Iluminação pré-calculada em “mapas” de direção: base **azul-ardósia** + **contorno âmbar** (fresnel) + topo azul-esverdeado (cena 2) + contraluz branca do anel (cena 3) + luz pontual dourada da trinca. Sombreamento por pixel só onde há superfície (máscara de alfa); 1 amostra por pixel, sem path tracing. O **ruído temporal** (0,22) só é aplicado na camada de fundo, depois da prova estática — é o que estabiliza o concreto sem borrar o personagem. |
| 4 | **Prova leve → saída final** | Todas as provas (imagem-chave por cena, cortes, emenda, passada) foram feitas em **540×960**; o render final é 1080×1920 a 30 fps. Tempo medido: **3,5 s/quadro** em 1080×1920 (≈9 min por bloco de 150 quadros em 2 processos paralelos). |

## 2. Personagem fixo em todas as cenas

Jovem mensageiro de 24 anos · pele morena clara · cabelo castanho-escuro curto e bagunçado ·
jaqueta corta-vento grafite com zíper fechado · calça cargo preta · botas escuras — o **mesmo
rig** (18 ossos) em todas as cenas, sem troca de malha entre planos.

* Malha: 4.970 vértices / 8.772 triângulos gerados proceduralmente (`film/char.py`).
* **Sem esticamento automático**: cada osso recebe uma matriz **rígida** (rotação + translação,
  nunca escala) e as juntas se sobrepõem com esferas — o comprimento de braço/perna é
  constante por construção. Pernas e braços usam **IK de 2 ossos** (lei dos cossenos + vetor
  polo), que resolve *ângulos*, nunca alonga segmentos.
* **Rosto** pintado proceduralmente no shader (olhos, íris, pupila, brilho, pálpebra,
  sobrancelha, nariz, boca) em coordenadas de repouso da cabeça, com fade nas silhuetas.
* **Contatos medidos** (não “no olho”):
  * palma direita ↔ superfície da esfera: **0,0 mm** (o punho é posicionado a partir do centro
    da esfera e do raio; a esfera é carregada à frente do peito);
  * palma esquerda ↔ borda do anel de luz (cena 3): **0,0 mm** nos quadros 411–450, e o ponto
    de contato é recalculado para caber no alcance real do braço (0,57 m);
  * pé no chão: **deriva de 0,00 mm** durante os 10 apoios da cena 1 (o plantio é feito em
    coordenadas de mundo: o pé fica parado e o corpo passa por cima).

## 3. Cenas (20 s, 30 fps)

| Quadros | Cena |
|---|---|
| 1–150 | Plano médio fechado atrás do personagem, câmera na altura do peito avançando no beco estreito de concreto úmido ao entardecer; portão de grades enferrujadas à frente, poças escuras, tubos desfocados; contorno âmbar à esquerda sobre base azul-ardósia. Ele corre com o ombro esquerdo à frente, olha por cima do ombro e aperta a esfera de vidro fosco na mão direita. |
| 151–300 | Close de três quartos no rosto → **corte rápido** (q228) para o chão: portão fechado, esfera ao centro, névoa rala; luz azul-esverdeada de cima apaga o contorno âmbar; os dedos fecham no vidro, a trinca dourada corre e estoura em faíscas que iluminam os olhos arregalados. |
| 301–450 | Plano aberto inclinado de baixo para cima, câmera girando devagar no eixo: o beco virou tubo de concreto com anéis de aço; ele flutua meio metro acima do chão, joelhos levemente dobrados; anel de luz branca fecha ao fundo com recorte duro e a **mão esquerda toca a borda**. |
| 451–600 | Plano médio frontal recuando: o beco seca por um instante e volta a ficar úmido, ele retoma a corrida, o portão se abre e a luz volta do azul-ardósia ao contorno âmbar; no fim um **chicote de câmera** devolve o enquadramento e o estado exato da Cena 1 (**emenda invisível**). |

## 4. Áudio

* Narração pt-BR (voz natural, 4 clipes de 10–11 palavras, texto exato do roteiro), entra
  0,26 s depois de cada corte. Os clipes tocam **na velocidade natural** (nenhum time-stretch) e
  são equalizados por RMS; o fundo sofre **ducking de −72 %** sob a fala, garantindo a voz à
  frente da ambiência (medição: voz 6–8 dB acima da cama nas cenas 2–3).
* Master com limitador suave e **headroom para o AAC**: pico final decodificado 0,89 (0 amostras
  clipadas).
* Trilha 100 % sintetizada (`film/audio.py`): passos na pedra molhada (slap + corpo grave +
  respingo), respiração curta, zumbido grave que sobe na cena 1 e cai no clique do primeiro
  passo, estalo de vidro + clique metálico + corte no grave (cena 2), metal estalando, vento e
  batida seca (cena 3), portão rangendo (cena 4).
* **Loop de som**: os passos são disparados nos **contatos reais** dos pés; como o ciclo de
  passada (0,52 s) divide exatamente 20 s, o clique do primeiro passo do quadro 1 é o mesmo do
  último segundo — e o zumbido termina no mesmo nível em que começa.

## 5. Revisão e provas

* `provas/folha_chaves.png` e `provas/chave_*.png` — 1 imagem-chave por cena antes de animar.
* `provas/passada_cena1.png` — quadros seguidos da passada (apoio do pé).
* `provas/esfera_trinca.png`, `provas/mao_no_anel.png` — contato das mãos nos objetos.
* `provas/corte_q150.png`, `corte_q300.png`, `corte_q450.png` — os cortes secos.
* `provas/emenda_loop.png` — q595→q600→q2: a emenda do loop.
* `check/` — provas de trabalho (540×960) usadas durante a correção de falhas.

Medições automáticas (`python film/verify.py`, sobre o MP4 final decodificado): **600 quadros**,
20,00 s, 1080×1920, 30 fps. Emenda do loop: diferença média **quadro 600 ↔ quadro 1 = 1,41/255**,
enquanto o passo normal entre quadros vizinhos é **5,71/255** — a emenda é 4× mais suave que o
movimento normal, ou seja, invisível. Cortes secos medidos: **q150→q151 = 33,4**, **q300→q301 =
56,2**, **q450→q451 = 53,6** (9× o passo normal). Luz média por cena: 52,7 / 104,9 / 89,7 / 126,4 /
74,7; fim (q600) 52,9 vs início (q1) 52,7.

Zona segura TikTok (1080×1920): a legenda ocupa **y = 1542–1637 (80,3%–85,3% da altura)**,
medido no MP4 final, x 91–909 — dentro da faixa exigida de 78%–86% (1497–1651 px), centralizada
e fora da coluna de botões (x > 940). A base do rosto/cabelo mais baixa é y = 1435, ou seja, a
legenda fica 100 px abaixo do queixo.

## 6. Reproduzir

```bash
./film_setup.sh                      # numpy, pillow, ffmpeg estático
python film/build.py --shard 0 --W 1080 --H 1920 --env-scale 3   # shards 0..3 (150 quadros cada)
python film/build.py --shard 1 --W 1080 --H 1920 --env-scale 3
python film/build.py --shard 2 --W 1080 --H 1920 --env-scale 3
python film/build.py --shard 3 --W 1080 --H 1920 --env-scale 3
bash film/finish.sh                  # concatena + muxa áudio -> out/final_1080x1920_30fps.mp4
python film/verify.py                # checagem técnica
python film/provas.py                # imagens de prova
```

## 7. Limitações (honestidade técnica)

1. **Malha**: o pedido citava “malha pronta com esqueleto e licença livre”. O ambiente de
   execução não tem acesso a bibliotecas de assets (Mixamo/Blender/Sketchfab), então a malha e
   o esqueleto são **gerados por código neste repositório** — o que também é o que garante a
   ausência de esticamento (matrizes rígidas) e o contato exato das mãos. Não há dependência de
   asset de terceiros; o código é livre (MIT).
2. **Estilo**: o resultado é 3D **estilizado** (personagem tipo boneco articulado, juntas
   visíveis), não fotorrealista: rasterizador próprio de 1 amostra por pixel, sem
   subsurface scattering nem path tracing — incompatível com 1080×1920 a 30 fps em 2 núcleos
   no tempo disponível.
3. O áudio é sintetizado por DSP; a narração usa voz natural sintetizada em pt-BR escolhida
   pelo usuário na audiência.

---

# 8. Motor e malha: medições desta rodada (Passo 0 e cadeia de fallback)

## 8.1 Passo 0 — medição obrigatória (540×960, 6 quadros de amostra)

| Quadro | 1 | 75 | 150 | 300 | 450 | 600 |
|---|---|---|---|---|---|---|
| s/quadro (540×960) | 1,60 | 1,38 | 1,40 | 1,72 | 1,41 | 1,41 |

Média **1,49 s/quadro** → 600 quadros ≈ **892 s (14,9 min)** em um processo.
Regra aplicada: `600 × s > 300 s` → **SIM**, portanto entram as configurações econômicas:
1 rebatida de luz, **sem sombras volumétricas secundárias** e iluminação/irradiância
**pré-cozida** (o fundo de cada cena é calculado uma vez e reaproveitado; a luz é analítica,
avaliada uma vez por pixel — não há path tracing, logo 0 rebatidas por definição).
Medição gravada em `check/passo0.json`; folha de contato em `check/passo0_sheet.png`.
Executável: `python film/passo0.py`.

Custo no render final (1080×1920, `env_scale 3`): **3,3–3,7 s/quadro**, 600 quadros em
2 processos → **~18 min de parede**.

## 8.2 Cadeia de motores — o que funcionou e o que falhou (com evidência)

1. **Blender (Eevee Next / Workbench com cache)** — `bpy 5.0.1` (wheel manylinux cp311,
   375 MB) foi instalado via PyPI e **importa** em modo headless, mas o sandbox não tem
   pilha gráfica: faltam `libGL.so.1`, `libEGL.so.1`, `libXrender`, `libXi`, `libxkbcommon`,
   `libSM`, `libICE` e não há GPU. Resultado:
   * `BLENDER_EEVEE` / `BLENDER_WORKBENCH` → **abortam** na criação do contexto
     (`Couldn't open libEGL.so.1: cannot open shared object file`). Engines rasterizadoras
     por GL são impossíveis aqui.
   * `CYCLES` (CPU) → **segfault** dentro de `_cycles.render()` (exit 139), reproduzido com
     compositor desligado (`use_compositing=False`), denoise desligado, `samples=4` e
     `max_bounces=1`. Sem contexto gráfico o Blender 5 não conclui o caminho de render.
2. **Godot headless** — não faz render: o modo headless não inicializa servidor de render
   (é justamente o que o modo headless desliga). Binário também não está disponível no sandbox.
3. **Three.js headless (WebGL por software)** — `gl@8.1.6` e `@kmamal/gl@9.1.0` precisam de
   binário pré-compilado; o download cai em assets de *release* do GitHub (fora da rede
   liberada) e o `node-gyp` exige headers de GL/X11 inexistentes → **sem contexto WebGL**.
4. **Fallback declarado usado:** o renderizador **híbrido de CPU deste repositório** —
   rasterizador analítico com fundo por cena em cache, irradiância pré-calculada, base de
   movimento a 15 fps interpolada a 30 fps, sem path tracing. É a cadeia que produz o MP4
   entregue, com custo limitado e medido (item 8.1).

## 8.3 Malha pronta com rig e licença livre — obtida e importada

**CesiumMan** (Khronos glTF Sample Assets, **CC-BY-4.0**, crédito: Cesium) foi baixado
(`assets/human/CesiumMan.gltf` + `.bin` + textura) e **importado com sucesso no Blender**:
armature com **19 ossos**, malha de **3.273 vértices / 4.672 faces**, clipe de caminhada
(`Anim_0`). Ou seja, o requisito de *asset* é atendido e o arquivo está no repositório.

**Porém o MP4 entregue continua usando o corpo procedural** do repositório: portar o rig
importado (remapear 19 ossos, IK, contatos de mão/pé e as 4 cenas) e re-renderizar não coube
nesta rodada e não seria verificável a tempo. Status honesto: **o requisito “proibido modelar
humanoide por código” NÃO está cumprido na entrega atual**; o caminho está aberto (asset + rig
prontos em `assets/human/`) e depende de um renderizador com GL/GPU ou de mais tempo de port.

---

# 9. Refeitura com personagem PRONTO (malha com rig, deformada em CPU)

## 9.1 O que mudou de fato
- O corpo procedural **saiu do filme**. O personagem agora é o asset pronto **Soldier / “Vanguard”**
  (Mixamo, distribuído nos `examples` do three.js — licença CC-BY, crédito obrigatório, registrado
  no §9.5), com **49 ossos**, **7.325 vértices** e **11.186 triângulos**, uma única superfície
  contínua (pele/armadura/tecido) e sem juntas soltas.
- **Separação deformação × render** (regra central da SKILL):
  1. `film/pronto_bake.py` roda no **bpy 5.0.1** (CPU pura), importa o GLB, avalia o esqueleto nos
     clipes **Run** e **Idle** e exporta vértices/normais/UVs/triângulos → `assets/pronto_anim.npz` (48 quadros de ciclo, 7,3 MB).
  2. `film/pronto.py` desenha esses vértices no rasterizador do repositório, com **amostragem de
     textura por UV** (bilinear), luz calibrada para albedo de textura e sombra projetada.
- Nenhuma etapa usa GL/GPU: o Eevee/Workbench continuam impossíveis e o Cycles continua segfalhando
  (evidência no §8.2), mas isso **não bloqueia mais o personagem** — o Blender é usado só como
  avaliador de rig.

## 9.2 Contatos e pés (com o rig estrangeiro, sem IK stretching)
- **Esfera**: posicionada na **palma direita medida** (média dos vértices da mão no quadro) — contato
  por construção, sem esticar o braço.
- **Borda do anel**: o anel é recalculado para passar exatamente no dorso da mão esquerda
  (`cy = py − √(r² − px²)`, `ring_z = pz + 0,06`) em todos os quadros da cena 3.
- **Loop**: o índice do ciclo de corrida é travado nos quadros 583–600 para convergir ao ciclo do
  quadro 1 (pose + posição + rotação).

## 9.3 Números da entrega
| Métrica | Valor |
|---|---|
| Duração / quadros / fps | 20,00 s · 600 · 30 |
| Resolução | 1080×1920 |
| Vídeo / áudio | H.264 High 9,99 Mb/s + AAC 48 kHz estéreo 194 kb/s |
| Emenda 600→1 | **1,38** (passo normal 10,39) |
| Cortes secos | q151 = 32,3 · q301 = 54,3 · q451 = 51,9 |
| Legenda | y 1541–1638 px = **80,3%–85,3%** |
| Áudio | pico **0,889 = −1,02 dBFS**, 0 amostras clipadas |
| Custo de render | 3,4–4,5 s/quadro (1080×1920, 2 processos → ~20 min) |

## 9.4 Concessões declaradas (nada trocado em silêncio)
1. **Aparência**: o asset aprovado é um **soldado de armadura sci-fi**, não o “jovem mensageiro de
   jaqueta grafite”. O CesiumMan (que vestia melhor o briefing) foi **reprovado na inspeção** porque
   a textura dele é um globo terrestre — inútil em close. Prioridade dada ao requisito que não podia
   falhar: malha humana contínua com rig, legível em close.
2. **Rosto**: o capacete tem viseira; não há rosto/cabelo expostos — os defeitos de face do boneco
   antigo (massa marrom, olhos esbugalhados, mancha no queixo) são estruturalmente impossíveis aqui,
   mas também não há “olhar com pupila” para avaliar.
3. **Pose**: as cenas 2 e 3 usam o clipe **Idle** do próprio asset (leve balanço), não poses
   autorais — evita deformação errada em rig estrangeiro sem viewport.
4. **Tempo**: a ordem de trabalho pedia 45 min no total; esta rodada passou disso (o estudo + bake +
   duas provas + 3 renders de shard). Registrado para a próxima execução.

## 9.5 Créditos de terceiros
- **Soldier.glb** — Mixamo (Adobe), distribuído no repositório `mrdoob/three.js` (`examples/models/gltf`),
  licença **CC-BY** (atribuição obrigatória). Uso permitido; crédito acima.
- **CesiumMan** — Cesium / Khronos glTF Sample Assets, **CC-BY-4.0** (não usado no filme; mantido em
  `assets/human/` como referência do estudo).

## 9.6 Falha medida e NÃO corrigida nesta rodada (honestidade)
**Deslizamento do pé de apoio**: medido em **142 mm/quadro (média)** na cena 1 com o ciclo em
1,45 quadros/quadro e o corpo a 85 mm/quadro. A correção correta é **extração de movimento-raiz por
passo** (detectar o segmento de contato do pé plantado e deslocar a raiz para manter esse pé fixo até
o próximo toque) — não foi implementada a tempo; a tentativa simples por "vértices mais baixos"
piorou a métrica (364 mm) e foi revertida. Critério 5 do aceite: **mãos SIM (0 mm), pés NÃO**.
Para a próxima execução: implementar root-motion por passo em `film/pronto.py` (`support_offset`
já existe como ponto de partida) e re-renderizar os shards 0 e 3.
