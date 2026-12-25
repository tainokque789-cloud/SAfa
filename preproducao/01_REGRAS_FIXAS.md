# 01 — REGRAS FIXAS (não mudam entre cenas)

Roteiro do usuário (mantido literalmente): **[MENINO QUE SABIA LUTAR COM TOODS]**
Título canônico do filme: **O MENINO QUE SABIA LUTAR COM TODOS**

## Formato
- 1080 x 1920 (9:16), 30 fps, H.264 High, yuv420p, MP4 + áudio AAC 48 kHz estéreo.
- Duração alvo: 26–30 s. Sem barras pretas, sem bordas.
- Render interno: 540x960 (50%) no Cycles → upscale 2x (Lanczos + unsharp) no pós.
  Motivo medido: 47,0 s/quadro em 1080p vs 7,4 s/quadro em 540p (16 vs 8 spp, 2 núcleos).
- Legendas e tipografia SEMPRE desenhadas em 1080x1920 (resolução final), nunca no render 3D.

## Estilo visual (régua de "profissional")
- Diorama estilizado: materiais mate, pouca reflexão, sombras duras de sol + preenchimento frio.
- Paleta por ambiente (contraste quente/frio, uma cor dominante por cena):
  - A — Dojo/arena de treino: madeira quente (#C98B4B), shoji creme, lanternas âmbar, sombra grafite.
  - B — Telhado noturno: azul-petróleo (#123B4A), neon laranja (#FF7A2F), skyline com janelas emissivas.
  - C — Sala do espelho: azul-gelo (#9FC7D8), luz única dura de cima, fundo quase preto.
- Grão fino + vinheta + leve aberração cromática nas bordas (pós). Nada de lens flare exagerado.
- Contraste alto, pretos levemente lavados (lift 3%), realce de laranja/azul (split tone).

## Personagem principal — KAI (fixo)
- Stickman 3D volumétrico, não palito fino: membros = cápsulas afiladas com ombro/cotovelo/joelho/punho visíveis.
- Cabeça esférica (r=0,19) levemente achatada, pescoço curto, corpo preto-carvão (#141416) com shader mate (rough 0.55).
- Rosto: dois olhos (branco + pupila), sobrancelhas grossas (2 caixas finas), boca (cápsula curva) — expressões mudam por cena.
- Identidade: **faixa vermelha na testa (#D8262C)** com duas pontas soltas atrás, munhequeiras vermelhas, faixa de tecido na cintura.
- Mãos: palma + 4 dedos + polegar (ligados, nunca flutuando) — aparecem em closes.
- Altura total 1,72 m. Proporção: cabeça 7,5x o corpo (leitura de "garoto", não de adulto).

## Adversários (fixos)
- Mesma malha base do Kai, sem faixa vermelha, cor de membro variando: 
  - A1/#7A4BD8 (roxo), A2/#2E9E6B (verde), A3/#C7952B (dourado), A4/#8A8F98 (cinza), A5/#B4452E (tijolo), A6/#4A6FD8 (azul), A7/#5B5B63 (fumaça).
- Silhueta mais larga (ombros 1,15x) para leitura imediata "outra pessoa".
- O 8º oponente (final) é o **próprio Kai**: mesma malha, faixa **cinza**, olhos sem brilho.

## Regras de animação (não negociáveis)
- 12 poses por segundo (animação em 2s): pose a cada 2 quadros; interpolação linear entre poses.
- Toda ação tem antecipação → ação → reação → assentamento (settle). Nada começa e termina no mesmo quadro.
- Pés plantados: alvo de pé em coordenada de mundo fixa enquanto plantado (zero deslizamento).
- Contato real: mão/pé resolve IK até o alvo do objeto; objeto acompanha a mão.
- Ninguém parado: todo personagem tem respiração/balanço (mín. 1,5° de oscilação) mesmo em espera.
- Câmera: nunca estática por mais de 1 plano; zoom/tremor nos impactos.

## Áudio (fixo)
- Narrador: Kokoro-82M int8, voz `pm_alex`, pt-BR, 24 kHz → upmix estéreo, EQ, compressão suave.
- Música: sintetizada localmente (numpy), -18 LUFS sob a voz (ducking 4 dB).
- SFX em toda ação: whoosh, impacto (corpo), passo, tecido, riser, batida de coração, "tick" de legenda.
- Mix final: narração -3 dBFS de pico, música -20 dB relativa, limitador final em -1 dBTP.

## Legendas (fixo)
- 2 a 4 palavras por cartela, caixa alta, fonte bold condensada, branco puro.
- Palavra sendo falada em âmbar (#FFB020) com leve escala 1,06x.
- Posição: centro inferior, base em y=1560 px (nunca abaixo de 1700 = zona da UI do TikTok), nunca sobre o rosto.
- Contorno preto grosso (stroke 7 px) + sombra suave → leitura em qualquer fundo.
