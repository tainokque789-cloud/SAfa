# REGRAS APRENDIDAS (catraca de não-regressão)

> Toda correção registra aqui o que falhou e a trava adotada. Nenhuma correção
> pode quebrar cena/item já aprovado no gauntlet.

- (nenhuma ainda — rodada 1 do gauntlet pendente)

## Travas permanentes desde o início
- L0: câmera sempre em movimento (mesmo que sutil) em todos os planos →
  freezedetect deve ficar zerado; nunca usar take estático.
- L0: legenda sempre dentro da zona segura (Y 18–78%) e com contorno → legibilidade.
- L0: todo ciclo visual do mini filme tem período divisor de 20 s → frame 599 ≈ frame 0.
- L0: pico de áudio final <= −1,0 dBFS verificado por volumedetect antes de aprovar.
