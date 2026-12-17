# Roteiro cru — "Na Minha Cidade Tem Uma Rua Que Não Existe"

Exemplo de **vídeo de 1 minuto** (60 s, 1800 frames @30fps) para o TikTok.
É o segundo beat map da skill (`src/stories/cidade.ts`) e a prova de que o
pipeline escala de 15 s para 1 min sem mudar de mecânica.

Formato: o usuário manda o roteiro assim, solto. O agente transforma em
`src/stories/cidade.ts` (beats com frames, câmera, ações e cenário), e daí em
diante vale o contrato dos gates — nada de "ficou bom no olho".

---

## Roteiro literal (como o usuário escreveu)

> na minha cidade tem uma rua que não existe no mapa.
> o GPS erra o endereço, sempre errou.
> a Mia falou: não vai. quem entra volta estranho.
> eu fui, óbvio.
> três quadras, nenhum cachorro latiu.
> no fim da rua: uma porta sem número.
> bati três vezes. silêncio do tipo que tem dono.
> a porta abriu sozinha. era um gato preto, com cara de dono da rua.
> a rua sem mapa era o fundo da padaria, o gato mora lá.
> a Mia: eu avisei.
> parte 2? comenta aí.

## Decupagem (o que virou beat)

| # | id | frames | tempo | função de retenção | cenário |
|---|----|--------|-------|--------------------|---------|
| 1 | `gancho` | 0–108 | 3,6 s | gancho: a rua não existe (título na tela) | door-closed |
| 2 | `gps` | 108–216 | 3,6 s | promessa: o mapa erra sempre | door-closed |
| 3 | `aviso` | 216–330 | 3,8 s | aviso da Mia (tensão social) | door-closed |
| 4 | `decisao` | 330–432 | 3,4 s | decisão do protagonista | door-closed |
| 5 | `travessia` | 432–600 | 5,6 s | travessia: nenhum cachorro latiu | door-closed |
| 6 | `porta` | 600–750 | 5,0 s | objeto estranho: porta sem número | door-closed |
| 7 | `batida` | 750–882 | 4,4 s | ação: três batidas (SFX) | door-closed |
| 8 | `silencio` | 882–1020 | 4,6 s | tensão máxima (batimento) | door-closed |
| 9 | `reveal` | 1020–1200 | 6,0 s | reveal: a porta abre (wipe + shake) | door-open |
| 10 | `gato` | 1200–1380 | 6,0 s | virada: é só o gato | door-open |
| 11 | `padaria` | 1380–1560 | 6,0 s | explicação: fundo da padaria (wipe) | room |
| 12 | `eu-avisei` | 1560–1692 | 4,4 s | calback da Mia: "eu avisei" | room |
| 13 | `cta` | 1692–1800 | 3,6 s | CTA: parte 2? comenta | room |

## Regras que este roteiro exercita

* **Gancho em 3,6 s** com o título `A RUA QUE NÃO EXISTE` na faixa do topo.
* **Locução ≤ ~2,8 palavras/s** (A4): nada de narração corrida em beat curto.
* **Legenda ≤ 52 chars** e cabe em 1–2 linhas na largura segura (A7).
* **Uma cena por ato** com `wipeAt` na troca (nunca corte seco): rua →
  porta aberta → interior.
* **Personagens a ±1,05 m** para sobreviver ao `push`/`pan` (L2 pós-câmera) e
  ≥ 0,67 m entre silhuetas (L6).
* **O gato é o personagem `sombra`** (silhueta escura com olhos claros) — a prova de
  pixel usa os olhos, porque o corpo não tem contraste com o piso.

## O que ainda não está pronto

* **Sem áudio**: faltam `public/audio/vo.mp3`, `bed.mp3` e os SFX de
  `timing`/`cidade.ts` (`pop`, `knock-1/2`, `heartbeat`, `creak`, `sting`,
  `meow`). O vídeo sai mudo até esses arquivos existirem (F6).
* **Reveal chapado**: o vão da porta é preto absoluto; os dois olhos são
  pequenos. Melhora com emissivo extra dentro do vão (ver `failure-memory`,
  entrada dos olhos atrás da face).
