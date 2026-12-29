# SKILL — Mini-filme vertical 9:16 com personagem pronto (O Túnel)

> Regra de ouro: **o personagem é asset pronto com rig; o renderizador é o que existir na máquina.**
> Nunca trocar um pelo outro em silêncio.

## 0. Separação obrigatória: deformação (CPU) ≠ renderização

Em ambiente **sem GPU/GL** (sem `libGL`/`libEGL`, Eevee/Workbench impossíveis, Cycles segfalhando):

1. **Deformar no bpy** (CPU pura): importar o `glTF/GLB` com skin+animation e avaliar o esqueleto
   quadro a quadro (`film/pronto_bake.py` → `assets/pronto_anim.npz` com vértices, normais, UVs e triângulos).
2. **Desenhar no rasterizador do repositório**: `film/pronto.py` (UV + textura + luz) alimentado
   pelos vértices deformados. Nenhuma etapa exige GL.

**Proibido**: descartar o personagem pronto porque o motor gráfico falhou. A falha do motor é
motivo para trocar **quem desenha**, nunca para trocar **quem é o personagem**.

Verificação (tem de passar antes de qualquer produção):

```bash
python - <<'EOF'
import numpy as np; d=np.load("assets/pronto_anim.npz")
print(d.files, d["V_run"].shape, len(d["tris"]))
EOF
python film/prova.py           # 8 quadros-chave + folha de contatos + tempo/quadro
```

## 1. Bloqueio anti-atalho (personagem procedural é REPROVAÇÃO automática)

Se o pedido diz *“malha pronta com rig”*, é **proibido** entregar corpo humanoide gerado por código.

| Situação | Ação |
|---|---|
| asset baixado e deformado OK | seguir |
| asset feio/inadequado no close | **trocar de asset** (CC0/CC-BY) e refazer a prova |
| asset importa mas não desenha | seguir a seção 0 (bpy deforma, rasterizador desenha) |
| nada disso funciona | **parar na Prova**, mostrar as imagens e o erro exato ao usuário |

Teste automático de aceitação (falha = não entregar):

```bash
python - <<'EOF'
import sys; sys.path.insert(0,'.')
from film.frame import FrameRenderer
fr=FrameRenderer(W=270,H=480,env_scale=2); st=__import__('film.shots',fromlist=['x']).state_at(0)
assert fr.ch.__class__.__name__ != 'Character' or 'pronto' in dir(sys.modules.get('film.frame')), "personagem procedural!"
import film.frame as F
assert F.USE_PRONTO, "fallback procedural silencioso detectado"
print("OK: personagem pronto em uso")
EOF
```

`film/frame.py` mantém `USE_PRONTO=True`; mudar para `False` exige **declaração explícita no
relatório de entrega** e reprovação registrada.

## 2. Trava contra regressão (o que já passou não pode piorar)

Toda correção tem de re-verificar, no MP4 final:

| Item | Limite | Como medir |
|---|---|---|
| Legenda na faixa segura | y ∈ [1497, 1651] px (78–86%) | caixa real do texto (`PIL.textbbox`) + inspeção no MP4 |
| Loop 600→1 | diff média ≤ passo normal/2 | `python film/verify.py` |
| Cortes secos | 151, 301, 451 apenas | `film/verify.py` (diff alto nos cortes) |
| Áudio sem clipping | pico ≤ −1,0 dBFS após AAC | decodificar o MP4 e medir `max(abs)` |
| Duração/exato | 20,00 s · 600 quadros · 30 fps · 1080×1920 | `ffprobe` |

Nenhuma dessas cinco pode piorar em relação à versão anterior. Se piorar, a correção é rejeitada.

## 3. Folha de contatos obrigatória (critério visual)

Nenhuma entrega é concluída sem **imagens reais extraídas do MP4 final**:

- ≥ 12 quadros cobrindo as 4 cenas;
- os 3 cortes secos (150/151, 300/301, 450/451) e a emenda (600→1);
- close de rosto/mãos (aqui: 90, 165, 195, 245, 420, 450).

```bash
python film/provas.py     # gera provas/*.png a partir do MP4 final
```

Sem inspeção da folha = sem entrega.

## 4. Lições aprendidas (consulta obrigatória)

`memory-bank/licoes_aprendidas.md` lista cada defeito visual/técnico já encontrado, com o
critério objetivo de reprovação. **Toda execução começa lendo esse arquivo** e termina
acrescentando o que descobriu.

## 5. Pipeline (CPU, ~20 min por par de shards)

```bash
./film_setup.sh                                         # numpy, pillow, ffmpeg estático
LD_LIBRARY_PATH=stublibs .venv/bin/python film/pronto_bake.py    # rig -> vértices (CPU)
python film/prova.py                                    # PROVA: 8 quadros + tempo + contatos
python film/build.py --shard N --W 1080 --H 1920 --env-scale 3 --out out/seg_N.mp4
bash film/finish.sh                                     # concat + áudio + legendas
python film/verify.py && python film/provas.py          # réguas + folha de contatos
```

**Regra de tempo**: medir s/quadro na Prova e multiplicar por 600. Se estourar o orçamento,
cortar custo (menos amostras, fundo em cache, `env_scale` maior) — nunca cortar o personagem.

## 6. Régua de reprovação (resumo rápido)

REPROVA na hora: corpo procedural · malha com fresta/junta solta · braço sumindo (coto) ·
cabelo/massa cobrindo o rosto · olhos sem pupila · zíper em blocos brancos · faixa invadindo a
legenda · estouro branco apagando o personagem · mão atravessando/errando o objeto · pé
escorregando no apoio · legenda fora de 78–86% · salto no loop 600→1 · clipping de áudio.
