# 04 — MEMÓRIA DE PRODUÇÃO (ler antes de retomar)

## Máquina medida (25/12)
- 2 núcleos Intel Xeon @2.60 GHz, 3,8 GB RAM, 20 GB livres, **sem GPU** (`/dev/dri` ausente).
- Internet com allowlist: `pypi.org`, `files.pythonhosted.org`, `github.com`, `codeload.github.com`, `api.github.com`.
  Bloqueados: huggingface.co, raw.githubusercontent.com, release-assets.githubusercontent.com, media.githubusercontent.com, deb.debian.org, conda.anaconda.org, speech.platform.bing.com.

## Ferramentas instaladas (todas testadas rodando)
| Ferramenta | Método | Versão | Teste |
|---|---|---|---|
| Blender (módulo `bpy`) | A) pip/uv — PyPI | 4.5.18 LTS | render Cycles CPU OK |
| Stubs X11/GL | E) criado localmente (gcc) | 30 símbolos | `import bpy` OK sem X libs |
| ffmpeg | A) pip `imageio-ffmpeg` | binário estático | encode OK |
| Voz Kokoro-82M int8 | A) wheels `vrp-kokoro-model` + `vrp-kokoro-voices` | v1.0 | pt-BR, RTF 0,71 |
| espeak-ng (G2P) | A) pip `espeakng-loader` | 0.2.4 | fonemas pt-br OK |
| numpy/pillow/matplotlib(scipy não) | A) pip | — | OK |
| Fonte legendas | DejaVuSans-Bold (matplotlib) | — | OK |

## Falhas registradas (para não repetir)
1. `pip install` global → **PEP 668** (externally managed). Solução: `uv venv` + `uv pip install --python .venv/bin/python`.
2. `import bpy` → `libXrender.so.1` ausente. Sem apt/root. Solução: stubs `.so` gerados com gcc exportando os 30 símbolos X11/GL usados por `__init__.so` (o pipeline headless não chama nenhum deles). Usar `LD_LIBRARY_PATH=/home/user/SAfa/tools/stublibs`.
3. `edge-tts` → `ClientConnectorError speech.platform.bing.com` (allowlist). **Método B/C/E falharam**: sem rota.
4. Kokoro oficial (HF) e releases do GitHub → 403/SSL (host bloqueado). Solução: wheels PyPI que embutem os pesos.
5. Piper vozes em repo GitHub → **todas LFS** (133 bytes de ponteiro). Descartado (mas `piper-tts` 1.9.2 fica instalado como plano B).
6. Render 1080p Cycles: 47,0 s/q. → estratégia: 540x960 + upscale 2x (7,4 s/q a 8 spp).
7. `xxd`, `ldconfig`, `fc-list` não existem na imagem — não usar em scripts.

## Decisões de produção
- 12 poses/s (chave a cada 2 quadros, interpolação linear), câmera por quadro.
- Render por plano com retomada (`frames/SXX_####.png`); nada é refeito.
- Espelho da cena C é um **clone físico** do rig (não é reflexo real): mais barato e permite o reflexo agir sozinho.
- Legendas/tipografia só no pós, em 1080x1920.

## Status
- [x] Medição da máquina e do render
- [x] Blender importando headless (stubs)
- [x] Voz pt-BR (Kokoro pm_alex) — 10 linhas, 21,91 s de fala
- [x] Regras fixas, tabela de planos
- [ ] Rig + cenários + animação
- [ ] Rascunho (1 quadro por plano) + crítica
- [ ] Render final
- [ ] Música/SFX/mix
- [ ] Legendas, pós, encode, relatório

## Rodada 4 (final) — 2026-12-25
- Áudio construído: `build/audio_build.py` (música/SFX sintetizados, mix 48kHz) → VO −34,1 / música −28,6 (duck) / SFX −26,1 dBFS, pico 0,835. Medido por trecho (gancho −64 dBFS int16).
- Legendas: `build/sub_build.py` — Whisper base int8 (faster-whisper, kanali via `autovisual_whisper_base.model_path()`); bugs corrigidos: chave `"1"` vs `"01"`, offset da linha nos tempos do ASR, dígitos pt ("7"→"sete"), `\kf` até a próxima palavra. 19 eventos, blocos de 2–4 palavras.
- QC de quadros renderizados: S01 close OK (olhos abrem, faixa em foco). S02 REPROVADO: círculo completo com câmera fora → oponente roxo gigante bloqueando o Kai, herói pequeno, um lutador "flutuando". Correção: staging novo (Kai de costas 3/4 em (0,−0.55) yaw 175, 7 em arco atrás a 2,15 m) — regra nova: nunca círculo completo com câmera fora; arco atrás do herói.
- Ritmo: S01 14,6 s/q @6spp; S02 degradou p/ 19–28 s/q (contenção de CPU c/ Whisper). Reiniciado 4spp (reaproveita quadros prontos; denoise mascara a troca).
- Lição lente 9:16: focal por cobertura, não por hábito (85 mm horizontal ≈ tele extremo vertical).
- BUG RAIZ (rodada 4): tronco Rz(+yaw) vs membros Rz(−yaw) no rig → lutadores de yaw≠0/180 saíam tortos/flutuando (diagnóstico yaw −68°). Correção: Rz=rz(−yaw) em lib_rig.pose() (1 linha, preserva yaws ajustados). REGRA NOVA: testar pose em yaw extremo (±68°, ±170°) antes de renderizar plano com vários personagens.
- BUG RAIZ 2: alvos pé/mão de film.py são ABSOLUTOS (wz) mas pose() somava a raiz → personagens longe da origem flutuavam/tombavam. Correção em pose(): ankle/wrist − root; hand_world absoluto. Verificado em S02 f0022: grupo inteiro plantado, Kai em guarda de costas. REGRA: diagnosticar rig em root≠origem E yaw extremo.
- S01 (root 0,0) não afetado pelas duas correções → quadros mantidos.
- BUG RAIZ 3: hips de S07/S08/S11 em coordenadas absolutas (make_pose espera local) → troncos deslocados, membros soltos. Corrigido p/ (0,0,z). REGRA: hips/pés/mãos — conferir convenção (local vs absoluto) a cada atribuição manual.
- S08: A4 começava caído (sem causa→efeito) + câmera cortava o Kai → A4 em guarda até t=0.50, desaba no cotovelo; câmera recuada.
- S12: loop igualado ao S01 (pose final = inicial, respiração contínua).
- Legendas validadas em frame: karaokê \kf OK, base ~1490px, não cobre olhos/boca.

## Rodada final — encode e entrega (2026-12-25)
- BUG RAIZ 4 (legendas): neste libass (ffmpeg 9.0.2), `\kf` pinta a parte JÁ CANTADA com PrimaryColour e a que falta com SecondaryColour (invertido do esperado). Diagnosticado com ASS sintético (AAA BBB CCC DDD); correção: trocar as cores no estilo + normalize() reescrito (interpolação de lacunas) + clamp anti-overlap entre eventos. Verificado no MP4 final em 7 tempos extraídos (0,40/0,62/10,45/10,70/20,35/20,70/21,15): palavra falada em verde, varredura progressiva. REGRA NOVA: testar \kf em vídeo sintético antes de confiar na semântica.
- Encode: `out/o_menino_que_sabia_lutar_com_todos.mp4` (15,1 MB) — 1080x1920, 30 fps, 22,80 s, H.264 CRF16 + AAC 160k, faststart. Conferido com ffprobe e frames extraídos.
- Gauntlet final: folha `out/contato_critico.png` (início/meio/fim × 12) aprovada sem defeito bloqueante; S07/S08/S10/S11/S12 corrigidos e re-renderizados (hips local, A4 desaba no cotovelo, câmera S10 recuada, loop S12=S01).
- Limpeza: seq/ (353 MB) e draft2–7 apagados (regeneráveis); frames/ (184 MB) fora do git via .gitignore.
- Entrega completa: MP4 + contato_critico.png + RELATORIO.md + skill (skills/tiktok-stickman-cpu/SKILL.md).
