# Relatório — O Menino que Sabia Lutar com Todos

Vídeo vertical de animação 3D (stickmans volumétricos no Blender/Cycles, só CPU) com o roteiro do usuário mantido palavra por palavra: narração pt-BR natural (Kokoro `pm_alex`), legendas karaokê palavra a palavra, música e SFX sintetizados localmente, 12 planos de 1,2–3,0 s e final em loop (S12 = enquadramento do S01).

## Entregáveis
- `out/o_menino_que_sabia_lutar_com_todos.mp4` — **1080×1920, 30 fps, 22,80 s, 15,1 MB**, H.264 + AAC, pronto para postar.
- `out/contato_critico.png` — folha do crítico (início/meio/fim dos 12 planos).
- `preproducao/` — regras fixas, tabela de planos, tarefas e memória (erros viraram regra).
- `skills/tiktok-stickman-cpu/SKILL.md` — o método salvo como skill reutilizável.

## Números do processo
- 684 quadros @30 fps a partir de 342 poses únicas (12 poses/s duplicadas no encode) — estratégia CPU aprovada no brief.
- Amostras Cycles 4–6 + denoise OIDN, resolução interna 540×960 com upscale no encode; ~12 s/quadro em 2 núcleos (≈70 min de render no total, com re-renders).
- Áudio medido: voz −34 dBFS RMS, música −28,6 (com ducking sob a voz), SFX −26,1, pico 0,835.

## O que foi verificado (um por um, com evidência)
- **Formato/duração**: ffprobe do MP4 — 1080×1920, 30 fps, 22,80 s exatos. ✔
- **Ação bate com a fala**: os 12 planos conferidos contra a tabela `02_TABELA_DE_PLANOS.md` (jab desviado com contato da palma, soco copiado, chute, cotovelo, duplo que congela). ✔
- **Nada flutua/atravessa**: 3 bugs de rig encontrados e corrigidos com re-render (yaw do tronco × membros; alvos de pé/mão absolutos somando a raiz; `hips` absoluto em vez de local). Diagnósticos em yaw extremo e root fora da origem. ✔
- **Rosto visível**: closes S01/S12 com olhos e sobrancelhas legíveis; legenda na base (~1490 px), nunca sobre olhos/boca. ✔
- **Legendas**: Whisper palavra a palavra alinhadas ao roteiro; karaokê conferido em 7 tempos extraídos do MP4 final (palavra falada em verde com varredura). Um defeito real foi achado e corrigido: neste libass o `\kf` pinta a parte cantada com a cor primária — inverti as cores do estilo. ✔
- **Áudio limpo e sincronizado**: RMS medido por trecho (gancho, falas, impactos); VO começa aos 0,30 s e cada efeito cai no frame da ação. ✔
- **Loop**: S12 termina exatamente na pose/enquadramento inicial do S01 (olhos fecham ao fim). ✔
- **Crítico separado**: folha início/meio/fim aprovada sem defeito bloqueante após as correções. ✔

## O que ficou imperfeito (honesto)
- **12 poses/s duplicadas**: em ações muito rápidas (chute do S07, cotovelo do S08) o movimento tem leve aspecto "em degraus" ao ser duplicado para 30 fps.
- **Sala do espelho abandonada**: após 6 rodadas sem saída (vidro/portal/câmera), o duelo final S10/S11 acontece no dojo contra o duplo de faixa cinza — o sentido ("ele mesmo", o espelho que não acompanha) foi mantido, o cenário não.
- **Amostras mistas no meio do render** (6 spp nos primeiros planos, 4 spp depois): o denoise mascara, mas há leve diferença de textura entre planos.
- **Upscale 540→1080**: leve suavização da imagem final; trocar por render nativo 1080×1920 custaria ~4× o tempo.
- **Tempos de palavra do Whisper**: em 1–2 palavras o destaque do karaokê pode adiantar/atrasar ~0,1–0,2 s (ex.: "copia", fundido no ASR).
- **Música/SFX 100% sintetizados** localmente (sem biblioteca): cumprem a função (tensão, impactos, whoosh), timbres simples.
- **Voz única**: Kokoro `pm_alex` soa natural, mas a prosódia da pergunta final é suave; outra voz/expressividade exigiria nova síntese.

## Para melhorar numa próxima versão
- Renderizar as cenas de ação rápida (S07/S08/S11) a 24 poses/s só nesses planos.
- Sala do espelho com material de espelho real (Metallic 1.0 + roughness 0.03) e câmera ortogonal testada em 1 quadro antes.
- Misturar amostras uniformes (6 spp) com mais tempo de máquina, ou usar 1080p nativo em render noturno.
- Trilha com camada de percussão gravada/sintetizada mais rica e riser de cordas real.

## Sugestão de gancho (sem trocar o roteiro — só para teste A/B)
O gancho atual ("Ele nunca perdeu uma luta.") é claro, mas pode testar mais forte nos primeiros 1,5 s: **"Ele nunca perdeu. Porque ele copia qualquer lutador."** — mantém as duas frases do roteiro, só reordena a promessa para o primeiro segundo. Se publicar de novo, vale comparar retenção com a abertura atual.
