# Spec v2 — Recriação 20s (acabamento elevado) · Av. Paulista / ar-condicionado

## Objetivo
Recriar os primeiros 20s do vídeo de referência (9:16, 1080×1920) com acabamento
elevado: stickmen 3D polidos/proporcionais, texturas procedurais ricas (calçada,
concreto, capas), AC detalhado em todas as cenas, hook próximo no 00:00, legendas
perfeitamente espaçadas, narração masculina jovem PT-BR e site local HTTP 200.

## Erros proibidos (contrastes obrigatórios)
- Calçada **não** pode ser xadrez de quadrados retos → pedra portuguesa orgânica em ondas (Mar Largo) c/ variação tonal e rejunte.
- Fachada **não** pode ser parede lisa + janelas planas + placas brancas coladas → concreto procedural c/ escorridos, janelas recuadas 3D (moldura/vidro/cortina), varandas c/ gradil+vasos, estênceis `8º/9º/10º` **pintados entre janelas** (sem caixa).
- AC **não** pode ser cubo liso → `buildACUnit3D`: caixa chanfrada off-white c/ sujeira, grade circular c/ pás, adesivo `35 kg` nítido em todas as cenas, tubos/cabos curvos animados, suporte em L parafusado.
- Stickmen **sem clipping** (membros/roupas/andaime), proporções polidas, rosto sem deformação; Cena 5 **sem pernas de técnicos na frente** (câmera no suporte + mão na base).
- Banca/ônibus/árvores **detalhados** (capas, para-brisa/espelhos/faróis/letreiro; tronco ramificado + copa de esferas).
- Legendas **palavra por palavra com espaço real validado** (zero palavras grudadas), ≤2 linhas.
- Céu c/ disco solar + halo, fog dourado, Vitor em plano médio-próximo (~40% da altura) no 00:00.

## Cenas (7, ordem fixa)
| # | Tempo | Descrição | Fala |
|---|-------|-----------|------|
| 1 | 00:00–00:02,35 | Dolly-in baixo: Vitor próximo (~40% altura) p/ câmera; ônibus 675A entrando à esquerda; placa legível; pedra portuguesa orgânica; pôr do sol+glow. | "E se tu tivesse andando pelas ruas de São Paulo e, do nada..." |
| 2 | 00:02,35–00:05,5 | Whip tilt + streaks pela fachada manchada até a unidade se desprender (cabos balançando); corte zenital da queda sobre Vitor. | "...um ar-condicionado caísse na tua cabeça?" |
| 3 | 00:05,5–00:08,5 | Plano médio 3/4 frontal: Vitor olha p/ celular (cabeça acompanha), BANCA rica atrás, transeunte azul perto do ônibus. | "O Vitor só tava passando na calçada." |
| 4 | 00:08,5–00:12,5 | Pan vertical pelos estênceis 8º/9º/10º pintados entre janelas até balancim (cabos tensos), 2 técnicos apoiados, unidade 35 kg. | "Dez andares acima, dois caras faziam a manutenção da máquina." |
| 5 | 00:12,5–00:15,5 | Close limpo do suporte em L: trincas, buchas cedendo, fragmentos, mão tocando a base. Sem pernas na frente. | "Daí o suporte soltou da parede." |
| 6 | 00:15,5–00:17,5 | Plano médio do balancim: suporte rompe, técnicos recuam assustados (mãos abertas), unidade tomba, shake sutil. | "Trinta e cinco quilos no ar." |
| 7 | 00:17,5–00:20 | Tracking da queda (AC 100% texturizado, `35 kg`+grade visíveis), riscas de ar, HUD velocímetro ligado por linha: 26→33→35→48→62. | "No primeiro segundo, ela já tá a trinta e cinco por hora." |

## Critérios de aceitação
- **AC-1:** `video_final.mp4` 1080×1920 H.264/AAC, 20s (±0,5s).
- **AC-2:** 7 cenas na ordem, bem enquadradas (hook próximo no 00:00; close limpo do suporte na Cena 5).
- **AC-3:** Stickmen consistentes/proporcionais/expressivos, **sem clipping**.
- **AC-4:** Pedra portuguesa orgânica, fachada c/ manchas/varandas/estênceis fora das janelas, BANCA rica, ônibus detalhado, árvores orgânicas, pôr do sol c/ glow.
- **AC-5:** AC mantém grade circular + `35 kg` legível **inclusive na Cena 7**.
- **AC-6:** Edição dinâmica (cortes, whip, easing, shake, velocímetro 26→62).
- **AC-7:** Legendas espaçadas (zero grudadas), contorno escuro, destaque amarelo/laranja sincronizado.
- **AC-8:** Voz masculina jovem natural PT-BR + SFX sutis, pico ≤ −1,0 dB (−14 LUFS).
- **AC-9:** `learned-rules.md` preenchido + site HTTP 200 com porta informada (+ `contact_sheet.jpg` e `debug_cena_1..7.png`).
