# SPEC v2 — ESTÚDIO 3D STICKMAN URBANO REALISTA (TIKTOK, CPU-ONLY, ZERO ANEXOS)

## Parâmetros numéricos exatos
- Resolução **1080×1920**; render interno em grade rotacionada de **2 amostras/pixel** (AA real, sem super-buffer).
- **30 fps**; duração **10.000 s = 300 frames** (MODO_TESTE_10S; fora do modo: `palavras/2.67` s a 160 WPM, clamp 10–60 s).
- Vídeo: **libx264**, `yuv420p`, `crf 20`, `preset veryfast`, `-profile:v high -level 4.2`, `-movflags +faststart`, `-t 10.0`.
- Áudio: **AAC 48 000 Hz estéreo 192 kb/s**, alvo −14 LUFS, **true peak ≤ −1.0 dBFS** (`max_volume: -1.2 dB`), **mean_volume > −45 dB** (`-17.3 dB`).
- Calibração obrigatória: frame 150 cronometrado → **TOTAL_TIME_S=1.30 s** (gate ≤ 1.5 s); render completo sob `timeout 480` → **real 203 s / TOTAL_TIME_S=202.70**, exit 0.
- Personagem: **1,70 m**, **6,8 cabeças**, pescoço fino visível, ombros 0,39 m > cintura 0,20 m, afunilamento braço>antebraço>punho e coxa>panturrilha>tornozelo; juntas = esferas de raio ≥ segmento adjacente (**vão zero**); pele roughness **0,62**, tecido **0,86–0,88**, metal **≤ 0,10**.
- Rosto: olhos inseridos na superfície do crânio (offset **0,004 m** ≤ 0,01), íris 0,0138 m, sobrancelha em arco a **+0,026 m** sobre a testa, boca em cápsula curva r=0,0048 m (sem dentes), nariz 0,011 m.
- Pé: sola **y = 0.0** exato; tênis 0,098×0,072×0,245 m; sombra de contato (disco elíptico 0,19 m) sob cada pé.
- Cenário (y=0 = calçada; pista y=−0,15; guia z=−1,55; fachadas z=+3,40) com **≥18 elementos distintos**: asfalto com grão, faixa central tracejada, faixa de pedestres (7 listras), guia real, calçada com juntas, **7 fachadas** com janelas rebaixadas/moldura/peitoril, **6 sacadas** com grades, **2 toldos listrados**, **2 letreiros**, **2 postes de luz**, **3 árvores** (copa multi-volume), banco, lixeira, hidrante, placa, **2 jardineiras**, **2 mesas + 4 cadeiras**, **3 carros**, **5 fachadas do outro lado da rua**, **12 blocos distantes** (paralaxe), domo de céu.
- Luz: key quente lateral **#FFD2A1** (1.000,0.828,0.640) intensidade **1.46** com sombra 1536²; fill frio **#9BBCE0** (0.596,0.729,0.886) **0.22**; rim (1.000,0.930,0.870) **0.15**; ambiente de céu (0.152,0.185,0.250); névoa linear leve **0,0068** cor (0.815,0.760,0.680); exposição 0,88; bloom 0,14; vinheta 0,20.
- Câmera: FOV vertical 40–43°; 4 planos com cortes reais em **0,0 / 2,2 / 4,8 / 7,6 s** (≥3 cortes > 0,3 s).

## Lista de cenas (4 planos, 3 cortes reais)
| t_ini | t_fim | câmera | ação | legenda (y) | sfx |
|---|---|---|---|---|---|
| 0,0 | 2,2 | lateral-baixa sobre a calçada, rua/céu ao fundo | Lucas anda rápido (ciclo com bob de quadril e braços contralaterais), freia, tira o celular e olha a tela | `Olha o que ele achou!` (1430) | passos, whoosh, notificação, impacto |
| 2,2 | 4,8 | plano médio dos dois na frente do café | Bia chega da direita e **aponta** para a tela; posturas assimétricas | `Ninguém acreditou na hora.` (1410) | passos leves, tap |
| 4,8 | 7,6 | contra-plano sobre o ombro da Bia, profundidade da rua | Bia escuta com as **mãos soltas à frente** (abaixo da linha do rosto) e sorri; Lucas recua meio passo, **encolhe os ombros rindo** e balança a cabeça (fases independentes) | `Dois estilos, uma cidade.` (1445) | ambiência, sino discreto |
| 7,6 | 10,0 | plano geral com órbita suave, sombras longas | os dois conversam, copas balançam, Lucas inclina-se para frente no fim (fecha o loop de leitura) | `Agora manda o seu roteiro.` (1420) | ambiência, passos |

## Legenda (regra de arte)
Sans bold branca, contorno preto fino (`stroke ≈ size/26`) + sombra gaussiana; **sem caixa opaca**; 4–6 palavras; fonte 46–74 px (≤10% da altura); y ∈ [1320,1520]; nunca sobre rosto/torso; **sem texto meta** ("3D REAL", "CPU", "ZERO GPU", "ZERO ERRO").

## Proibições v2 (verificadas por construção)
Zero neon/grelha espelhada/tubo flutuante/prédio preto com quadrados amarelos; zero personagem monocolor, sem roupa ou sem cabelo; zero membro solto ou fenda em junta; zero TTS robótico (espeak proibido) — em teste, SFX procedurais.

## Critérios de aceite (saída crua em `output/logs/`)
`verify.sh` → FILE_OK=1; h264/yuv420p/1080×1920/30-1/300 frames/10.000000 s; aac/48000/2/10.000000; cortes 2.2/4.8/7.6; BLACK_FRAMES=0; FREEZE_SEGMENTS=0; mean −17.3 dB; max −1.2 dB.
