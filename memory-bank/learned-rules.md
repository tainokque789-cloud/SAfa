# Learned Rules (regras cumulativas — erros, pesquisas e patches)

## Rede do sandbox (verificado empiricamente com curl)
- Respondem: `github.com` (200), `api.github.com` (200), `registry.npmjs.org` (200), `pypi.org` (200).
- Bloqueados (000/SSL-reset): `speech.platform.bing.com` (edge-tts morto), `huggingface.co`, `cdn.playwright.dev`, `storage.googleapis.com`, `release-assets/objects.githubusercontent.com` (assets de release do GitHub mortos), `raw.githubusercontent.com`, `deb.debian.org` (apt morto), `cdn.jsdelivr.net`.
- **Git clone funciona** (github.com smart-HTTP) e **codeload/npm/pypi funcionam** → estratégia: obter binários/modelos via (a) wheels PyPI, (b) tarballs npm, (c) arquivos em árvore de repos GitHub (sparse-clone), (d) API GitHub (trees/code-search sem auth funcionam).

## Download multi-método — resultados
- FFmpeg: A apt FAIL → **B imageio-ffmpeg PASS** (PyPI). `ffprobe` ausente no pacote → usar `ffmpeg -i` + filtros como equivalente.
- Voz: A API neural FAIL (Bing bloqueado) → B edge-tts FAIL (mesmo host) → **C Piper PASS**: `pip install piper-tts` (PyPI) + voz `pt_BR-faber-medium.onnx` de repo com arquivo em árvore (`SueliHora/fofoca`, sparse-clone `--filter=blob:none`) porque release-assets/HF estão bloqueados. SHA-256 `858555e3…aa7` conferido com o card oficial. D (Kokoro/XTTS) inviável por HF; desnecessário.
- 3D: A Playwright oficial FAIL (CDN bloqueada) → alternativa npm `@sparticuz/chromium`+`puppeteer-core` testada à parte; B Blender/C binário portátil FAIL (rede); **D renderizador Python próprio** como primário se A-alternativo for lento demais. Registrar tempo/frame medido.

## Voz neural PT-BR (Piper)
- Voz masculina jovem natural: `pt_BR-faber-medium` (dataset faber, 22050 Hz, espeak pt-br só p/ fonemas; síntese VITS neural — passa no gate anti-robótica; espeak *como sintetizador* seria FAIL).
- Ajuste de ritmo: `length_scale` <1 acelera; pós-processo `atempo` preserva pitch.
- Timestamps por palavra: Piper não expõe; usar distribuição proporcional por nº de caracteres dentro do áudio aparado (silenceremove) — suficiente p/ legenda karaokê sincronizada ao segmento.

## Render 3D CPU / SwiftShader (pesquisa web)
- Chromium headless sem GPU precisa `--use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist --disable-dev-shm-usage` p/ WebGL2 via SwiftShader; confirmar via `WEBGL_debug_renderer_info`.
- SwiftShader é 10–50x mais lento que GPU: renderizar em 540x960 p/ preview e medir ms/frame antes de prometer 1080p; stepping manual de frames (sem rAF livre) p/ determinismo.
- Fallback D (Python/PIL): projeção perspectiva + painter por profundidade + shading flat é rápido o bastante em CPU (centenas de ms/frame @540p) e determinístico — bom p/ 2 vCPU/4GB.

## Edição TikTok / retenção (pesquisa web)
- Hook nos primeiros 1,5s (primeiro frame já em movimento/pergunta), corte/câmera nova a cada 1,5–2,5s, legendas curtas palavra-por-palavra em caixa alta com 1 palavra-chave destacada, fora das zonas de UI (topo ~250px e abaixo de ~1450px em 1080x1920 → legenda na banda média-baixa).
- Export vertical padrão: 1080x1920, 24–30 fps, H.264/AAC, bitrate alto.
- Áudio: fala bem acima dos SFX (SFX ~12–20 dB abaixo), loudnorm -14 LUFS / TP -1,5 dB.

## Rig/XS (stickman 3D procedural)
- Fábrica única `buildStickman3D(config)`: esqueleto hierárquico (raiz→quadril→tronco→cabeça; ombro→cotovelo→mão; quadril→joelho→pé), pose = função de ângulos por junta + fase de caminhada; acessórios ancorados à junta (mochila ao tronco, fone à cabeça, celular à mão, capacete à cabeça).
- Expressões por parâmetros (olhos/boca): neutro, surpreso (O), assustado, concentrado.
- Segmentos do corpo como cápsulas 3D (polígono perpendicular à câmera) com profundidade por segmento p/ ordenação correta.

## Catraca de Karpathy / Gauntlet
- Preview 540x960 → contact_sheet (24+ frames) → inspeção visual real das imagens antes do final.
- Máx. 3 rodadas de correção/cena; patch mínimo; nunca regredir cena aprovada; registrar cada lição aqui.
- Só aprovar com: `ffmpeg -i` (1080x1920/H.264/AAC/20s), `volumedetect` (pico <= -1 dB), contact sheet sem frames pretos/congelados, HTTP 200.


## Rodadas de correção (preview 540x960 -> inspeção visual -> patches)
- **Banda escura diagonal (cena 1/2):** causa raiz = elipse de sombra da banca (`disc()` com eixos projetados) explodindo perto do plano da câmera (cor exata `(70,68,66)` denunciou). Correção: validar `cz` dos pontos dos eixos (>1,4) + limitar raio em px em `disc()`; guarda `cz<1,6` em `circle_billboard`.
- **Clip de polígonos grandes:** near-plane em cz=0,25 gera coordenadas astronômicas cujas arestas cortam o quadro em diagonal. Correção estrutural: clip Sutherland ao retângulo da tela após projetar (`Cam.proj_poly`).
- **`text_quad`/`DecompressionBomb`:** quad perto da câmera -> largura de milhares de px e imagem gigante. Correção: pular se qualquer canto com cz<1,2 ou largura > 2,2xW; `paste` com recorte manual (alpha_composite não aceita coords negativas).
- **Zenital (cena 2):** unidade caía mas a frente (grade/rótulo) girava para longe da câmera e ela se camuflava entre os ACs decorativos. Correções: rotação negativa (frente para cima/câmera), escala 1,35x na queda e moldura/faixa laranja fixa na unidade-herói.
- **Legenda karaokê:** índice da palavra ativa deve ser global do chunk (não por linha) e o avanço horizontal deve usar a largura com `pop` da palavra ativa — senão highlight some ou palavras colidem.
- **Cena 6 (queda):** câmera frontal-baixa olhando para cima mostra frente/rótulo da unidade caindo; câmera de lado a deixava pequena/camuflada.
- **Piper API (piper_tts >= 1.2):** `synthesize(text, syn_config)` retorna `Iterable[AudioChunk]` (não escreve direto no wav) — concatenar `audio_float_array`.
- **Edições paralelas no mesmo arquivo:** `edit_file` em paralelo no mesmo arquivo perde alterações (race) — editar sequencialmente ou via script único com asserts.
- **Three r188:** build dividido (`three.module.js` importa `./three.core.js`) — copiar os dois arquivos para uso offline no navegador.


## Rodada v2 — regras dos erros contrastivos (obrigatório, sessão 2027-01-02 #2)
- Calçada: NUNCA xadrez reto. Textura tileável de pedra portuguesa em ondas (Mar Largo): campo senoidal periódico + jitter por pedra + rejunte fino + variação basalto/calcário/cinza/bege. Implementação: `src/textures.sidewalk_array()` aplicada por ray-mapping numpy no plano do chão (antes do painter), com fog por distância.
- Fachada: concreto fractal + escorridos sob janelas (`textures.facade_array()` via ray-mapping no plano x=4,5); janelas 3D recuadas (moldura+vidro+cortina+peitoril); estênceis 8º/9º/10º PINTADOS entre janelas (texto sem fundo, cor de tinta escura), nunca caixa branca sobre vidro.
- AC: modelo único detalhado em todas as cenas (grade circular c/ pás girando na queda, anéis, rótulo 35 kg, sujeira, aletas, tubos/cabo curvo com sway). Na Cena 7 a câmera fica ABAIXO-frontal e a rotação tomba a frente para a câmera (rotz +30..75°, rotx negativo) — frente/rótulo sempre legíveis.
- Stickman v2: cabeça menor (r=0,145), pescoço, esferas de articulação, face com esclera/pupila/brilho/pálpebra/sobrancelha/mouth discreta; swing de caminhada menor p/ zero clipping; Cena 5 sem técnicos na frente (câmera no suporte + mão na base).
- Sombra: sprite radial suave (nunca polígono cinza sólido).
- Legenda: layout em `src/subtitles.py` — tokens separados por espaço real, medição individual (normal+pop), gap explícito validado; sombra suave + contorno.
- Hook 00:00: Vitor próximo (~35-40% da altura com dolly-in); ônibus na faixa da calçada entrando pela esquerda (geometria 9:16 limita o enquadramento — cropped entry é intencional).
- Luz: sol baixo + halo aditivo maior, fog dourado exponencial aproximado por profundidade em todos os planos (inclusive texturas ray-mapped).


## Rodada v2 (gauntlet rodadas 1–3) — regras novas
- Painter por profundidade usa UMA profundidade média por polígono: texto/adesivo colado na face pode ser pintado POR BAIXO do painel em câmeras de cima (Cena 5) mesmo estando 1–2 cm à frente. Correção permanente: `text_quad(depth_bias=-0.06)` no rótulo `35 kg` (e em qualquer decal crítico). Nunca presumir que "2 cm na frente" vence o sort.
- Janela de olhar (`up`) em `vitor_cfg` PRECISA ser limitada à cena (win zenital 4,0–5,5); versão sem janela travava o olhar p/ cima em qualquer t>4,6 e quebrava a Cena 3 (celular). Funções de pose temporal sempre com janela explícita.
- Zenital: unidade começando a 29,6 m sai do quadro (perto da câmera alta). Solução: corte p/ queda já em andamento (y≈16,5), câmera a 28 m e unidade com escala 1,8 — legível de cima sem virar desenho animado gigante.
- Cena 5 (suporte): câmera frontal ao nível da unidade + oblíqua em z mostra placa/parafusos/trincas ao lado da unidade; câmera dentro do balancim mas olhando ao longo dele cruza os guarda-corpos. Mão entra da esquerda (sem pernas) — composta por antebraço+mão-luva até a quina exata da base (segue o slipping via `unit_state`).
- Cena 6: câmera ao nível do balancim (y≈28) mantém os 2 técnicos inteiros; câmera baixa demais esconde o 2º técnico atrás da plataforma e corta cabeças ao panear p/ baixo (compensar com vfov 72 + alvo alto no início).
- Cena 7: tombamento `rotz` >~65° apaga o rótulo (face vira p/ baixo). Teto de ~57° + câmera abaixo-frontal (mais -x, menos +z) mantém grade+`35 kg` legíveis durante toda a queda.
- Calçada: onda na COR não basta — o REJUNTE precisa torcer junto (coordenadas das pedras deslocadas pelo campo senoidal) e pedras menores (64/tile, tile 9 m ≈ 0,14 m) p/ não ler como xadrez de placas.
- Banca: letreiro precisa de tábua própria ACIMA do toldo; faixa de categorias vai na aba frontal do toldo. Fachada: escorrido/cauda de sujeira nunca cruza o rótulo (parar acima dele).
- Ônibus no gancho 9:16: frente+letreiro só entram com eixo da câmera girado p/ esquerda, ônibus na faixa junto ao meio-fio (x=-5,0) e partida mais distante (cz=-17). Banca e ônibus NÃO cabem juntos na Cena 3 (separação angular ~50° > hfov) — prioridade à banca; transeunte entra no quadro pela calçada central.
