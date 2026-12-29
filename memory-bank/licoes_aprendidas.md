# Lições aprendidas — O Túnel (reprovação obrigatória nas próximas execuções)

Cada linha é um defeito **já visto** neste projeto. Qualquer repetição = reprovação imediata.

## Visuais (vistos e corrigidos)
| # | Defeito | Como apareceu | Critério objetivo de reprovação |
|---|---|---|---|
| 1 | **Massa marrom tampando o rosto** | cabelo procedural cobria a face no perfil | rosto/cabelo: nenhum triângulo de cabelo na frente do plano do rosto |
| 2 | **Olhos esbugalhados / vazios** | `face_paint` com escala errada | pupila com raio ≥ 1,5 px visível no close (q165) |
| 3 | **Zíper branco em escada** | quads claros no peito | nenhum bloco de alto brilho (>0,9) na faixa do peito |
| 4 | **Dedos em garfo** | 5 cilindros separados | mão = malha contínua; sem dedos soltos |
| 5 | **Faixa azul atravessando a legenda** | UI/plano invadindo y 1460–1560 | legenda sempre 1497–1651 px e nenhum objeto brilhante cruzando essa faixa |
| 6 | **Estouro de luz branca** | bloom+flash saturando | nenhum quadro com >2% de pixels em 255 no corpo |
| 7 | **Braço sumindo (coto)** | clipping/culling do membro | braços presentes nos quadros 90, 245, 360, 480, 540 |
| 8 | **Personagem procedural entregue como se fosse asset** | falha de GPU virou desculpa | `USE_PRONTO=True` obrigatório; provar vértices/ossos do asset |

## Técnicas (vistas e corrigidas)
| # | Falha | Lição |
|---|---|---|
| 9 | Sem `libGL/libEGL` → Eevee/Workbench não abrem; Cycles CPU segfalha | **deformar no bpy, desenhar no rasterizador** (SKILL §0) |
| 10 | `gl`/`@kmamal/gl` não baixam binário (release do GitHub fora da rede) | não depender de WebGL nativo |
| 11 | Textura do CesiumMan é um globo → inútil para close | **inspecionar o asset de frente/costas/perfil/close antes de adotar** |
| 12 | Albedo de textura estoura com a luz do motor antigo | calibrar luz por albedo (K≈0,26) |
| 13 | `finalize()` devolve uint8 | nunca multiplicar por 255 de novo (foi a causa de uma prova “branca”) |
| 14 | Ciclo de animação não converge ao quadro 1 | travar o índice do ciclo nos quadros 583–600 |

## Réguas numéricas (não negociáveis)
- emenda 600→1: média ≤ 2,9 (metade do passo normal 5,7)
- cortes secos: ≥ 5× o passo normal, só em 151/301/451
- legenda: y ∈ [1497, 1651], x dentro de 60–940
- áudio: pico ≤ 0,89 (−1,0 dBFS) após AAC, 20,00 s
