# 03 · Riscos e mitigação

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Shading por pixel lento em CPU (2 núcleos) | Render > 40 min | Render 810×1440, buffers float32, sem ray tracing, 2 processos em paralelo, blocos de 30 quadros |
| Rosto estilizado cair em "uncanny valley" | Nota baixa em personagem | Proporção realista, olhos com íris+pálpebras, plano B em 3/4 com contraluz azul e sombra marcada |
| Costura do loop visível | Nota baixa em continuidade | Estado de cena convergente a t=0 validado por diferença de quadros 299 vs 0 |
| Texto sobre rosto/aparelho | Reprovação | Posição fixa y≈300 px (topo), rosto/aparelho sempre abaixo de y≈620 px nos planos fechados |
| Saturação de áudio | Reprovação | Normalização a −14 LUFS aprox., limitador suave, checagem de pico < −0,3 dBFS |
| Sem revisor humano independente | Item não verificável | Rubrica automatizada + inspeção visual em contexto limpo; declarado explicitamente no relatório |
