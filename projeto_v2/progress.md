# v2 — entrega final_10s_v2.mp4

Filme vertical 9:16, 10,0 s, loop, renderizado **inteiramente em CPU** (sem GPU,
sem Blender, sem Chromium) por um rasterizador próprio em numpy.

## Cadeia de motores (registro de decisão)

| # | motor previsto | resultado | motivo |
|---|----------------|-----------|--------|
| 1 | Blender 4.x CPU + OIDN | **inviável** | `which blender` vazio, `apt` bloqueado, download externo bloqueado |
| 2 | Three.js / WebGL2 headless (Chromium/SwiftShader) | **inviável** | sem `chromium` e sem `libEGL/libGLESv2/libgbm` no sistema |
| 3 | Python + moderngl / raymarch | **moderngl inviável** (sem `libGL`), então **rasterizador SDF→malha + numpy** | não há contexto OpenGL de nenhum tipo |

Motor executado: `scripts/v2_render.py` — rasterizador por triângulos (z-buffer
por 1/z, acúmulo de normais), G-buffer, BRDF GGX, IBL com mips por rugosidade,
SSR alongado, volumetria integrada por raio, sombra de contato, bloom contido,
ACES, grão e vinheta.

## Pipeline

```
scripts/v2_geom.py    primitivas com bevel (superelipsoide, cápsula cônica, toro
                      modulado p/ pneu sulcado, lathe, quad_strip, disco)
scripts/v2_scene.py   MAT (21 materiais PBR), moto+piloto articulados, cidade
scripts/v2_render.py  motor: 5 planos, luzes, partículas, legendas, encode
scripts/v2_audio.py   voz (5 frases) + chuva/vento/motor/atrito/impacto/whoosh
                      com ducking; loudnorm 2 passagens
scripts/v2_finish.py  mux, medições, contact_sheet_v2.jpg, audit_v2.txt
```

## Geometria

| grupo | triângulos |
|-------|-----------|
| moto + piloto + capacete | 9.428 |
| roda dianteira | 1.040 |
| roda traseira | 944 |
| cidade (prédios, postes, guard-rail, meio-fio) | 4.004 |
| **total** | **15.416** |

Nenhuma primitiva nua: tudo passa por bevel (superelipsoide `e>0,3`), o capacete é
um casco deformado (mandíbula estreitada, coroa alargada) com viseira derivada
analiticamente da superfície, o pneu é um toro com sulcos e as carenagens vêm de
perfis. Cores hierarquizadas: chassi, tanque, carenagem, para-lamas, garfo,
disco, escape, banco, retrovisores, manetes.

## Planos (cortes 2,00 / 4,00 / 6,20 / 8,20 s)

| plano | duração | câmera | conteúdo |
|-------|---------|--------|----------|
| P1 | 0,00–2,00 | 3/4 frontal baixa (0,27 m), dolly-in | roda dianteira, farol, cone de luz na chuva |
| P2 | 2,00–4,00 | lateral tracking, tilt e roll | moto inclinando 0→38°, fachadas com janelas |
| P3 | 4,00–6,20 | rasante traseira (0,14 m) | derrapagem, faíscas 3D com rastro, suspensão comprimida |
| P4 | 6,20–8,20 | contra-plongée no capacete | impacto, shake amortecido `exp(-5,2·dt)` |
| P5 | 8,20–10,00 | chicote + zoom 60°→41° | retorna **exatamente** ao estado de P1 (loop frame-a-frame) |

## Loop

O estado em `t=9,9583` (quadro 239) e em `t=0` coincidem em câmera, alvo, FOV,
roll, inclinação e altura da suspensão; a roda dá 3 voltas inteiras em 10 s e a
chuva usa módulo periódico de 14 m, então ambos continuam o movimento sem salto.

## Orçamento de render (Etapa 3)

`render_metrics.json`: 12 quadros amostrados a cada 20 (cobrindo P1..P5),
**2.347 ms/quadro** em 480×854 interno → **563 s** projetados para 240 quadros,
dentro do teto de 600 s. Render final medido: **552,9 s** para 240 quadros.

Cortes de custo aplicados para caber: volumetria 3 passos (era 4), SSR com 5
amostras verticais + 3 horizontais (era 14 rolagens), resolução interna 480×854
(upscale Lanczos + unsharp para 1080×1920).

## Áudio

Voz: fallback **D+** documentado — `edge-tts` instalado mas
`speech.platform.bing.com` inacessível (rede bloqueada), `piper` e `espeak-ng`
ausentes; usada a **voz neural da plataforma** (masculina pt-BR), 5 frases, uma
por plano, **6,77 s** de fala (≤9,6 s), ritmo ~1,9 palavras/s.

Camadas do bed: chuva (ruído filtrado + 520 gotas), vento (ruído marrom com LFO),
motor (harmônicos com f0 46→164 Hz seguindo o regime), atrito (banda 0,7–3,8 kHz
com envelope), impacto (2×: 6,20 s e 8,20 s), whoosh nos 4 cortes + fechamento.
Ducking de −7,5 dB com ataque 12 ms e liberação 280 ms.

Medido no arquivo final: **−15,6 LUFS integrado, −1,4 dBTP, LRA 2,3 LU**.

## Legislação de legendas

10 legendas de 2–4 palavras, sans bold com contorno preto e sombra, entre
x 8–92% e y 15–72% (verificado por medição do bbox de cada uma — ver
`audit_v2.txt`).

## Reprovações da v1 tratadas

moto-caixa → chassi/tanque/carenagem bevelados e hierarquizados; cabeça-esfera →
casco deformado com viseira/queixeira/aerofólio; luz estourada → clamp de
especular, ACES e teto de 2% de pixels em 255 (medido 0,00%); asfalto chapado →
material procedural com poças (rugosidade 0,028) e SSR alongado; partículas 2D
coladas → pontos 3D com atenuação pelo farol, fog e rastro; edição estática →
5 planos com câmera em movimento e shake no impacto.
