# 00 · Escopo do projeto

**Entrega:** mini-filme 3D vertical para TikTok, 1080×1920, 30 fps, 300 quadros, loop contínuo de 10,0 s.

## Roteiro (entrada vazia → roteiro padrão usado)
> O ar-condicionado falhou no calor extremo; um toque acende marcas luminosas no pulso e o ambiente esfria em segundos.

## Fora de escopo
- Fotogrametria, personagens digitalizados, simulação de tecido/fluido por física completa.
- Ray tracing global (GI). Reflexos e sombras são aproximações determinísticas.
- Render em GPU (ambiente só tem CPU: 2 núcleos, 3 GB RAM).

## Restrições duras
- Sem anexos do usuário. Tudo gerado proceduralmente neste repositório.
- Duração 9,9–10,1 s; 4 planos com cortes reais; loop fechado na emenda 10,0 s → 0,0 s.
- Texto: caixa alta, ~64 px, ≤2 linhas, zona segura TikTok, nada sobre produção/ferramenta/CPU.
- Proibido frame congelado, legenda sobre rosto ou sobre o aparelho.

## Estrutura de arquivos
```
film/docs/        plano, cenas, decisões, riscos
film/engine/      matemática, rasterizador, iluminação, pós, texto
film/scene/       mundo (quarto/ar-condicionado/névoa), personagem, animação
film/render.py    orquestra quadros-chave, lookdev e os 300 quadros
film/audio.py     trilha/efeitos procedurais (126 BPM, loop exato)
film/checks.py    verificação objetiva do arquivo final
out/              entregáveis (mp4, grades, relatórios)
```
