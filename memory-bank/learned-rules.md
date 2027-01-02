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
