# PLAN — A Porta que Não Devia Abrir

> Arquitetura que gerou o código deste repositório. Cada número aqui é o mesmo
> de `src/styles/tokens.ts` e `src/timing.ts`.

## 1. Formato e constantes

| Item | Valor |
|---|---|
| Frame | 1080×1920, 30 fps |
| Duração | 450 frames (15 s) |
| `STAGE` | `ppm 280`, `centerX 0`, `floorY 1250`, `floorDrop 0,4` |
| Campo visível | x ∈ [-1,93, +1,93] m (personagem inteiro só com \|x\| ≤ 1,6) |
| Envelope 3D | x[-5,5] y[-3,5,3,5] z[-0,4,5] |
| Calibração medida | 176 px/m, origem (1024, 1439) no still 2048² |

## 2. Cenários

| Cena | Arquivo | Peças | Comentário |
|---|---|---|---|
| A | `door-closed.sculta` | chao, parede, rodape, batente_e/d/topo, porta, puxador, caixa, caixa2, tubo, painel, coluna | 13 partes, 200 vértices, 15 contatos, zero interseção |
| B | `door-open.sculta` | + vao, olhos; porta girada -100° | 16 partes, 1172 vértices |
| C | `room.sculta` | poster, prateleira, 3 livros, cama, almofada, poste, luminária | 12 partes, 1604 vértices |

Oclusor único: `coluna` x[-1,41, -0,99], z[0,5], y=-2,2, `depth 0.9`.

## 3. Mapa de beats

| # | id | frames | Cenário | Câmera | REX | MIA | Outros |
|---|---|---|---|---|---|---|---|
| 1 | hook | 0–56 | A | punch 1.16 @8 | -1,35 · idle/focus · d 0.7 | 1,35 · idle/deadpan · d 0.4 | — |
| 2 | warn | 56–140 | A | pan -1,4→0,6 · 1.08 | -1,35→-0,45 walk/focus | 1,35 · point/smirk | — |
| 3 | tension | 140–228 | A | push 1.0→1.22 @0.55 | 0,55 · point/focus | 1,35 · idle/angry | — |
| 4 | reveal | 228–332 | B (wipe 240) | shake 9 | 0,55 · shock/shocked | 1,35 · idle/surprised | olhos no vão (3D) |
| 5 | punchline | 332–412 | C (wipe 336) | pull 1.18→1.0 @0 | -0,6 · celebrate/happy | -1,35 · wave/smirk | gato (Cat) 0,1 |
| 6 | cta | 412–450 | C | static | -0,6 · wave/happy | -1,35 · idle/smirk | gato 0,1 |

Contíguo de 0 a 450 ✓. Nenhum intervalo > 45 frames sem mudança visual ✓.

## 4. Personagens

`REX` (1,75 m) e `MIA` (1,68 m) com fichas fixas em `src/characters/cast.ts`;
`Cat` para a punchline (0,5 m no palco, 140 px de altura a 280 px/m).

## 5. Integração 2D-em-3D

```
halo de piso (z=0)
→ still do Sculta com alfa (public/stills/<cena>-front.png)
→ personagens com depth < 0.9
→ patch da coluna (recorte do MESMO still, em coordenadas de mundo)
→ personagens com depth >= 0.9
→ câmera aplicada ao container inteiro
```

Sombra de contato: elipse no SVG do stickman + halo do palco.

## 6. Paleta e gradação

Fundo `#0b1026→#1d1140`; chão `(0.09,0.10,0.15)`; parede `(0.15,0.17,0.26)`;
neon `#19e6f2`; destaque de legenda `#ffd23f`; gradação
`saturate(1.1) contrast(1.05) brightness(0.95)` + vinheta 30%.

## 7. Áudio

| Faixa | Nível | Notas |
|---|---|---|
| Voz | -6 LUFS | por beat, ≤ 85% da duração |
| Trilha | -16 LUFS | ducking -3 dB |
| SFX | pico -12 dBFS | knock, heartbeat, creak+sting, meow, pop |

## 8. Riscos

| Risco | Mitigação |
|---|---|
| prop fora do envelope | `check:bbox` + `calibrate --verify` |
| REX fora do quadro | `check:layout` L2 (limite 1,6 m) |
| legenda na UI | `CAPTION_BAND` + A6/L5 |
| oclusão não exercitada | L3 exige passagem atrás da coluna |
| sem browser no ambiente | G7/G8 SKIP explícito + sheets em `out/proof/` |

## 9. Definição de pronto

`npm run proof` APROVADO + revisão de 3 sheets + `failure-memory.md` atualizado
+ render final em máquina com browser.
