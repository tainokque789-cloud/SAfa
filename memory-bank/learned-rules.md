# Regras aprendidas

1. Drone/objeto de destaque não deve ficar na linha de visão da cabeça do stickman na câmera principal: deslocá-lo lateralmente (x≈0,45) para não cobrir o rosto.
2. Câmera de close-up em objeto pequeno (<0,5 m) faz o objeto ocupar o quadro 9:16 inteiro: usar distância ≥ 2,5 m ou enquadrar um insert de monitor/cenário.
3. True peak: o loudnorm com TP=-1,0 resultou em -0,9 dBFS no AAC. Usar TP=-2,0 no loudnorm para garantir ≤ -1,0 dBFS após codificação.
4. ebur128 imprime uma linha por 100 ms: filtrar com `^ +(I|LRA|Peak):` para o resumo.
5. Ao reaproveitar a retomada do render (frames já existentes são pulados), apagar os frames das cenas alteradas antes de re-renderizar.
6. Regressão (ratchet): a correção dos cortes 3–5 não alterou os frames 0–179 (cortes 1–2), preservando as notas já aceitáveis.
