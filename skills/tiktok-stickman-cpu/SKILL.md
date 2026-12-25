---
name: tiktok-stickman-cpu
description: Produzir vídeo vertical 1080x1920 (TikTok) de animação 3D stickman com Blender Cycles em CPU-only — roteiro falado, narração pt-BR natural, legendas karaokê, SFX/música sintetizados, render frame a frame retomável. Usar quando o pedido for "animação stickman 3D para TikTok só CPU" ou vídeo vertical narrado com personagens 3D estilizados.
---

# TikTok Stickman 3D (CPU-only)

Entrega sempre o **MP4 renderizado** (1080x1920, 30 fps, áudio), nunca só o plano/código.
Trabalhar até o fim sem pedir confirmação. CPU-only: medir 1 quadro, projetar o total,
reduzir amostras/resolução interna se preciso — nunca trocar animação por slideshow.

## 0. Antes de animar (arquivos obrigatórios em `preproducao/`)
1. `01_REGRAS_FIXAS.md` — formato, estilo visual, aparência imutável de cada personagem.
2. `02_TABELA_DE_PLANOS.md` — tempo, fala, cenário, ação, emoção, câmera, som; 1–3 s/plano, ação = o que a fala diz.
3. `03_TAREFAS.md` — checklist plano por plano.
4. `04_MEMORIA.md` — feito/pendente/erros/soluções; reler ao retomar; atualizar a cada rodada.

Manter o roteiro do usuário. Gancho fraco → sugerir no relatório, sem trocar.

## 1. Ambiente (medir primeiro)
- `nproc`, RAM, disco. Blender via wheel `bpy` em venv separada da voz (versões não brigam).
- Sem GPU/display: stubs X11/GL via `LD_LIBRARY_PATH` (lazy-binding) funcionam para
  importar `bpy` headless. Testar: `import bpy` → imprimir versão.
- Download: um método por vez (A pacote Python → B sistema/conda → C oficial/GitHub →
  D espelho → E equivalente/gerar localmente). Ler o erro, achar a causa, só contar
  como instalado o que passar num teste executado.

## 2. Voz pt-BR natural (ordem obrigatória)
1. edge-tts `pt-BR-AntonioNeural` 2. Kokoro pt-br 3. Piper `pt_BR-faber`.
- Voz robótica reprova. Kokoro int8 ONNX (ex.: `pm_alex`) soa natural; gerar por linha,
  salvar WAV + `timing.json` (início/duração/palavras por frase). VO começa em 0,30 s.
- Medir duração real de cada linha; os planos nascem das durações (nada de chutar tempos).

## 3. Rig stickman 3D detalhado (Babylon/Blender)
- Cabeça com olhos, sobrancelhas e boca que mudam com a emoção; mãos com dedos em close;
  articulações ligadas (esferas nos ombros/cotovelos/joelhos escondem juntas).
- Poses por chaves (`root, yaw, hips, spine/chest/head pitch/yaw, feet, hands, curl` de dedos)
  com `tween` suave/linear/in/out. Movimento = antecipação → ação → reação → assentamento;
  pés plantados (sem deslizar), respiração sempre (ninguém estátua).
- Fulcro de contato: mão encosta no objeto e o objeto acompanha; nada atravessa/flutua.

## 4. Cenários
- Frente/meio/fundo, muitos objetos, materiais variados, luz coerente; local reconhecível em 1 s.
- Regular: chave quente + preenchimento frio + rim. Dojo escuro com papel shoji funciona
  bem em vertical e custa pouco.

## 5. Câmera vertical (1080x1920) — armadilhas medidas
- O sensor 9:16 torna a lente "retrato": 85 mm ≈ close de rosto a 1,15 m cobre ~0,45 m.
  Escolher focal pela **cobertura desejada**, não por hábito de cinema horizontal.
- DOF forte (fstop≈2) destrói close; use fstop 0 (tudo nítido) em planos abertos e ≥5.6 em CUs.
- Para duelo em diagonal: câmera **perto do ombro** do lutador da frente mirando o de trás;
  plano perpendicular distante põe os dois no canto. Testar 1 quadro antes de renderizar o plano.
- Tremor handheld só nos impactos; zoom punch no golpe; whip pan curto.

## 6. Edição que segura
- 0–1,5 s: imagem + fala mais fortes (close extremo + coração + primeira frase).
- Troca visual a cada 1–3 s; alternar aberto/médio/close; pergunta aberta até o fim;
  último plano = enquadramento do primeiro (loop perfeito).
- Legendas: 2–4 palavras por bloco, palavra falada em âmbar via karaokê `\kf` do ASS,
  base em y≈1490/1920, longe das bordas, nunca sobre o rosto.
- 1 SFX por ação (whoosh/impacto/slap/passos); música baixa sob a voz com ducking.

## 7. Áudio local (sem internet)
- Música sintetizada (drone + taiko + hats + pad de tensão), SFX sintetizados
  (whoosh filtrado, impacto sub+crash, slap, passos, vidro, riser, batida de coração).
- Mix 48 kHz: voz na frente (RMS alvo −34 dBFS), música com sidechain sob a voz (−6 dB),
  SFX −26 dBFS, pico ≤0,92. Medir RMS por trecho (gancho/fala/impacto) antes de aprovar.

## 8. Legendas palavra a palavra
- Whisper (faster-whisper base int8, modelo local) nas faixas de voz → tempo por palavra.
- Alinhar ao roteiro canônico (ASR erra "7"/"elicopias"): mapa de dígitos pt,
  casamento por prefixo, teto de 0,45 s/palavra, `\kf` = até a próxima palavra (teto 0,55 s).
- Quebrar em blocos de 2–4 palavras por contagem, não por tempo.

## 9. Render CPU (estratégia)
- 540x960 interno + upscale no encode, 4–8 amostras Cycles + denoise OIDN, máx. de bounces 2,
  `use_persistent_data`. Medir s/quadro em 1 quadro real e projetar o total.
- Animar a 12 poses/s e duplicar poses no encode (30 fps): corta o render pela metade
  sem virar slideshow. Salvar quadro a quadro (`frames/Sxx/fNNNN.png`) com skip dos
  existentes → retomável; trocar amostras no meio é aceitável (denoise mascara).
- Estimativa honesta: 342 poses × 10–15 s ≈ 60–85 min num 2-core. Avisar no relatório.

## 10. Gauntlet (obrigatório, nesta ordem)
1. Rascunho: 1 quadro/plano em folha de contato; corrigir **antes** do render final.
2. Crítico separado: ver só roteiro + regras + imagens; olhar início/meio/fim de cada plano;
   apontar o maior defeito com plano e tempo.
3. Checklist um por um: atravessa/flutua? ação bate com a fala? rosto visível?
   legenda lê no celular? trecho parado/preto? áudio limpo e sincronizado? duração bate?
4. Corrigir só o reprovado (sem regressão no que passava); anotar cada erro como regra nova.
5. Máx. 3 rodadas/plano; falhou → simplificar a ação mantendo o sentido e avisar.
   Nunca declarar aprovado o que não foi verificado.

## 11. Entrega
- `out/<titulo>.mp4` (1080x1920, 30 fps, H.264 yuv420p CRF~16 + AAC 160k, faststart),
  folha de contato do crítico e relatório curto: verificado / imperfeito / a melhorar.
  Erros que viraram regra vão para `04_MEMORIA.md`.
