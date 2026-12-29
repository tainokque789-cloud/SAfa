# Estudo de correção — O Túnel (antes da produção)

## 1. Onde eu tinha maior chance de errar (admitido antes de começar)
1. **Deformar malha pronta em CPU** (skinning/UV/textura) sem GPU.
2. **Adaptar aparência/atitude do asset às 4 cenas** (corrida de costas × close × flutuação × retorno).
3. **Contatos mão↔esfera / mão↔anel e pés sem deslizar** com um rig estrangeiro (49 ossos, nomes Mixamo).

## 2. Micro-testes feitos (sem documentação externa disponível: rede só pypi/npm/github-api)
- **bpy 5.0.1 instalado** (wheel cp311, 375 MB) → importa só com stubs de `libGL/libEGL/libX11`
  gerados por mim (1.100+ símbolos); Eevee/Workbench abortam (`Couldn't open libEGL.so.1`),
  **Cycles CPU segfalha** em `_cycles.render` (exit 139) — testado com compositor off, denoise off, 4 spp.
- **Two CPU paths comparados**:
  | caminho | o que é | medição |
  |---|---|---|
  | A (escolhido) | bpy avalia o rig e exporta vértices/normais/UV → rasterizador do repo desenha | bake 48 quadros em **1,4 s**; desenho 0,53 s @540×960 (11.186 tri) |
  | B | reimplementar LBS+animação do glTF direto no rasterizador | não medido: mesmo custo de desenho + risco de erro de skinning |
  - Decisão: **A** — usa o skinning do Blender (testado) e mantém o desenho no código que já funciona.
- **Assets conferidos de frente/costas/perfil/close** (`check/pronto_views.png`):
  - CesiumMan (CC-BY-4.0): malha boa, mas a textura é um **globo** → reprovado para close.
  - Soldier/Vanguard (Mixamo via three.js, CC-BY): humano contínuo, armadura, 49 ossos,
    7.325 v / 11.186 tri, **aprovado**; crédito exigido → registrado no RELATORIO.

## 3. Decisões que o estudo mudou
- Trocar CesiumMan por Soldier (close legível, corpo contínuo, clima sci-fi).
- Não tentar render no Blender: usar bpy só como avaliador de esqueleto.
- Contatos por **posicionamento do objeto na palma medida** (`film/pronto.palm`) em vez de IK
  no rig estrangeiro — contato exato sem risco de esticar o braço.

## 4. Provas que confirmaram
- `check/pronto_views.png` — 4 vistas do asset.
- `check/prova_8.png` — 8 quadros-chave em 1080×1920 (1, 90, 165, 245, 360, 450, 480, 540).
- `check/loop_600_1.png` — quadro 1 × quadro 600 idênticos.
- Tempo medido: **4,06 s/quadro** em 1080×1920 → 600 quadros ≈ **40,6 min** (1 processo) /
  **~21 min** em 2 processos.

## 5. Régua de reprovação escrita ANTES da prova
Corpo procedural · fresta em ombro/quadril · braço em coto · massa no rosto · olho sem pupila ·
zíper em blocos · objeto brilhante na faixa da legenda · estouro branco · mão errando o objeto ·
pé escorregando · legenda fora de 78–86% · salto no loop · clipping de áudio.
