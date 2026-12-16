# PLAN — <título>

> Arquitetura técnica. Sai do `spec.md`; alimenta `timing.ts`, `cast.ts`,
> `stage.ts` e as cenas `.sculta`. Nada aqui é "gosto": é contrato verificável.

## 1. Formato e constantes

| Item | Valor | Origem |
|---|---|---|
| Frame | 1080×1920 (9:16), 30 fps | `tokens.ts` |
| Duração | <450> frames (<15> s) | `timing.ts` |
| `STAGE.ppm` | 280 px/m | `tokens.ts` |
| `STAGE.floorY` | 1250 | `tokens.ts` |
| Campo visível (x) | ±1,93 m (personagem inteiro com \|x\| ≤ 1,6) | cálculo |
| Envelope 3D | x[-5,5] y[-3.5,3.5] z[-0.4,5] | `scenes/envelope.json` |

## 2. Cenários (Sculta)

| Cena | Arquivo | Peças-chave | Oclusores (mundo) | Notas |
|---|---|---|---|---|
| A | `scenes/a.sculta` | chao, parede, rodape, portal, caixas | coluna x[-1,41,-0,99] depth 0.9 | ato 1 |
| B | `scenes/b.sculta` | idem + vão aberto + olhos | mesma coluna | reveal |

Contratos: `--strict` sempre; `--scene` no CLI; nada fora do envelope; nenhum
`Intersecting` fora de `allowedIntersections`; todo prop apoiado.

## 3. Mapa de beats (frames)

| # | id | start | end | Cenário | Câmera | Ações (personagem @ x, depth) | Narração | Legenda | SFX |
|---|---|---|---|---|---|---|---|---|---|
| 1 | hook | 0 | 56 | A | punch 1.16 @8 | REX -1,35 (0,7) · MIA 1,35 (0,4) | ... | ... | knock |
| 2 | ... | ... | ... | ... | ... | ... | ... | ... | ... |

Checagens do mapa: contíguo de 0 a `DURATION_FRAMES`; todo beat com
`stage`/`camera`/`actions`; ≤ 45 frames sem mudança visual.

## 4. Personagens

| ID | Papel | Ficha | Altura | Expressões por beat |
|---|---|---|---|---|
| rex | protagonista | `REX` | 1,75 m | focus → shocked → happy |

Identidade: nenhuma cor/cabelo passado por prop; mudança só por ficha nova.

## 5. Integração 2D-em-3D

- `Scene3D`: halo de piso → still → personagens (`depth` < oclusor) → patches de
  oclusão → personagens na frente.
- Oclusores declarados em `src/scenes/stage.ts` com coordenadas de mundo.
- Sombra de contato: elipse no SVG do stickman + halo no palco.
- Câmera aplicada ao container (ainda + personagens), origem no mundo.

## 6. Paleta e gradação

| Elemento | Cor | Observação |
|---|---|---|
| Fundo | `#0b1026` → `#1d1140` | `TechBackground` |
| Chão (3D) | `(0.09,0.10,0.15)` | material Sculta |
| Parede (3D) | `(0.15,0.17,0.26)` | material Sculta |
| Neon | `#19e6f2` emissivo | rodapé + olhos |
| Destaque de legenda | `#ffd23f` | palavra ativa |

Gradação: `filter: saturate(1.1) contrast(1.05) brightness(0.95)` no container
do palco; vinheta 30%; glow só em emissivos.

## 7. Áudio

| Faixa | Arquivo | Nível | Notas |
|---|---|---|---|
| Voz | `public/audio/vo.mp3` | -6 LUFS | por beat, ≤ 85% do beat |
| Trilha | `public/audio/bed.mp3` | -16 LUFS | ducking -3 dB |
| SFX | `knock/sting/meow/pop` | -12 dBFS pico | nos cues do beat map |

## 8. Riscos e mitigação

| Risco | Probabilidade | Mitigação |
|---|---|---|
| prop fora do envelope muda a escala | média | `check:bbox` antes do still; `calibrate --verify` |
| personagem fora do quadro com `ppm=280` | média | `check:layout` L2 |
| legenda batendo na UI | baixa | `CAPTION_BAND` + A6/L5 |
| oclusão não exercitada | média | L3 exige ao menos 1 passagem atrás |
| sem browser para vídeo | alta em CI | G7/G8 SKIP explícito + sheets |

## 9. Definição de pronto

`npm run proof` APROVADO + 3 stills-chave revisados + `failure-memory.md`
atualizado. Sem isso, não existe entrega.
