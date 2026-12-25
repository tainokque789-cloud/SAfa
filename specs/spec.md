# Especificação audiovisual — "Oficina Cyberpunk: conserto de 47 segundos"

Tema: um mecânico stickman conserta um drone em 47 segundos. Revelação: o próprio mecânico derrubou o drone de propósito.
Duração: 15 s. Cenário: oficina cyberpunk noturna (neon ciano/magenta, chuva, props metálicos).
Personagens: MECÂNICO (preto fosco, rim light ciano, óculos emissivos, chave inglesa) e CLIENTE (branco cerâmico, boné magenta).
Narração (pt-BR, voz neural): "Em 47 segundos, ele voltou a voar. Estava morto ontem, juro. Cronômetro ligado. Peça por peça. Mas isso nem é o pior. Fui eu que derrubei. E em 47 segundos, tudo recomeça."

| Tempo/Batida | Visual 3D, Câmera, Props e SFX | Narração e Legenda |
|---|---|---|
| 0,00–2,80 (Gancho, payoff-first) | Drone decola do banco com faísca em close-up. Mecânico de chave inglesa na mão. Câmera: dolly-in lento 1,00→1,15 de zoom, shake leve no impacto em 0,00 s. Props: faíscas, chuva em primeiro plano, painel de neon. SFX: impacto metálico em 0,00 s, whoosh em 0,30 s. | VO: "Em 47 segundos, ele voltou a voar." Legenda: "EM 47 SEGUNDOS" (topo do centro, y≈330). |
| 2,80–6,00 (Interrupção de padrão: corte) | Plano aberto, pan lateral da oficina: bancadas, prateleiras, caixas, cabos, monitor, poças no chão. CLIENTE de boné aponta para o drone. Câmera: pan 35 px/s com parallax. SFX: passos, chuva. | VO: "Estava morto ontem, juro." Legenda: "O DRONE ESTAVA MORTO ONTEM" (y≈330). |
| 6,00–9,20 (Corte + zoom) | Tilt até o monitor com cronômetro emissivo (00:47). Mecânico aperta parafuso com giro visível. Câmera: corte seco em 6,00 s, depois dolly lateral. SFX: tique de catraca a cada 0,4 s, clique de parafuso. | VO: "Cronômetro ligado. Peça por peça." Legenda: "O CRONÔMETRO ESTAVA LIGADO" (y≈330). |
| 9,20–12,40 (Re-gancho em 10 s) | Close-up nos olhos emissivos do drone, glitch/shake em 10,0 s, corte para o mecânico virando a cabeça. Câmera: shake forte 0,3 s em 10,0 s, depois push-in. SFX: glitch eletrônico em 10,0 s. | VO (10,0 s): "Mas isso nem é o pior." Legenda: "MAS ISSO NEM É O PIOR" (y≈330). |
| 12,40–15,00 (Loop) | Drone volta a pousar no banco, mesmo enquadramento e mesma posição do frame 0, faísca mínima no pouso. Câmera: volta ao enquadramento inicial (dolly-out para o mesmo zoom do frame 0). SFX: pouso metálico em 14,7 s. | VO: "Fui eu que derrubei. E em 47 segundos, tudo recomeça." Legenda: "EU DERRUBEI O DRONE DE PROPÓSITO" (y≈330). |

Ritmo: cortes em 2,80 / 6,00 / 9,20 / 12,40 s (intervalos de 2,8–3,2 s). Re-gancho verbal em 10,0 s. Loop: última frase termina em "tudo recomeça" e o início começa com "Em 47 segundos" — conexão gramatical; último frame = pose do frame 0.

## Critérios de aceitação
- AC-1 Especificação técnica: 1080x1920, 30 fps, H.264 + AAC, duração 15,0 ± 0,2 s (ffprobe).
- AC-2 Gancho: primeiros 3 s mostram o payoff (drone decolando) e a fala inicial tem <10 palavras.
- AC-3 Stickmans 3D: silhueta articulada, pés ancorados no chão (sem flutuação), sombra de contato, dois materiais distintos.
- AC-4 Cenário: >=3 camadas de profundidade (primeiro plano chuva/faíscas, plano médio ação, fundo neblina/arquitetura) e >=12 props.
- AC-5 Iluminação: key light, fill frio e rim light visíveis.
- AC-6 Câmera: movimento a cada 2,5–3,5 s; nenhum frame congelado (freezedetect).
- AC-7 Áudio: voz neural pt-BR não robótica; pico <= -1,0 dB; LUFS integrado entre -16 e -12; SFX em ducking.
- AC-8 Safe zones: nenhum texto em y<150, y>1600, x>940 nem sobre rostos; loop sem saudação/encerramento proibido.
