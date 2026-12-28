# 02 · Registro de decisões e de rotas de aquisição de ferramentas

## Ferramentas (rota principal → alternativas, com motivo de falha)
1. **Blender (rota principal)** — não instalado (`which blender` vazio) e o ambiente só permite `github.com`, `codeload.github.com`, `api.github.com`, `registry.npmjs.org`, `pypi.org`, `files.pythonhosted.org`. Os binários oficiais ficam em `download.blender.org` → **rota bloqueada por rede** (não repetir).
2. **ffmpeg** — não instalado e `apt` sem repositório acessível → **fallback aceito**: `pip install imageio-ffmpeg` (PyPI, permitido), binário estático `ffmpeg-linux-x86_64-v9.0.2`. Funcionou.
3. **numpy + Pillow** — via PyPI. Funcionou.
4. **Fonte** — `DejaVuSans-Bold.ttf` já presente em `/usr/share/fonts/truetype/dejavu/` (sans-serif limpa). Sem download.
5. **Renderizador 3D** — sem engine 3D disponível → **geração local procedural**: rasterizador em NumPy escrito neste repositório (`film/engine/`), determinístico, adequado a 2 núcleos de CPU.

## Decisões de arte/técnica
- **Resolução de render** 810×1440 → upscale Lanczos para 1080×1920; legendas desenhadas em 1080×1920 (nítidas). Motivo: 2 núcleos/3 GB; shading por pixel é o gargalo.
- **Câmera 35 mm equivalente**: diagonal do quadro 1080×1920 = 2202 px → foco em pixels ≈ 1782 px (FOV diagonal 63,4°). Movimentos são translação/órbita reais da matriz de câmera, sem zoom por escala.
- **Iluminação**: 3 direcionais (key 4800 K lateral quente, fill 6500 K frio suave, rim 7200 K azul) + ambiente hemisférico + shadow map da key (640², PCF 3×3). Especular GGX com Fresnel Schlick.
- **Piso molhado**: rugosidade por pixel vinda de máscara procedural de poças (0,12–0,65) + reflexo especular + leitura espelhada do buffer iluminado (SSR de 1 amostra).
- **Névoa** em 3 planos de profundidade (frente/meio/fundo) com ruído 2D animado, mais cone volumétrico aditivo do fluxo frio.
- **Personagem**: malhas paramétricas varridas sobre esqueleto FK (22 juntas + 15 falanges), 1:7,5 de proporção, olhos com íris/pálpebra/piscar, sobrancelhas e boca articuladas. Nada de cápsula/cubo liso solto.
- **Áudio**: 126 BPM (≈ “~128 BPM” do briefing) porque 10,0 s = exatamente 21 tempos → loop matemático sem crossfade. Percussão e SFX sintetizados em NumPy; narração via TTS e mixagem com ducking.
- **Loop**: parâmetros de cena em função de `t ∈ [0,10)`; o plano D converge para os valores exatos de `t=0`.
