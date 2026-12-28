# CONSTITUIÇÃO DO ESTÚDIO 3D (invariantes — não negociáveis)

1. **Entrega real**: os `.mp4` finais devem existir em disco, ser válidos no ffprobe
   (1080x1920, H.264 yuv420p, áudio AAC 48 kHz, duração > 0) e não ter frames
   pretos/congelados. Código sem renderização não é entrega.
2. **3D de verdade**: todo plano usa malhas 3D rasterizadas por software (C++) com
   profundidade (z-buffer), iluminação + rim light e câmera em movimento.
   Slideshow 2D chapado é proibido.
3. **Orçamento/amostra**: antes de qualquer render completo, renderizar amostra de
   3–5 s e medir s/quadro. Se a estimativa total passar de 10 min, reduzir a
   resolução interna de sombreamento/amostras mantendo a saída 1080x1920.
4. **Áudio**: narração com TTS neural/local de qualidade (tentativa obrigatória);
   fallback robótico só pode ser declarado como item degradado. Pico <= −1,0 dBFS,
   sem clipping.
5. **Legendas**: zona segura do TikTok — X centralizado, Y entre 18% e 78% da
   altura, margem lateral >= 8% da largura, sempre com contorno/sombra legível.
6. **Loop (mini filme)**: 20,0 s exatos (600 quadros @30fps), arco fechado,
   último×primeiro quadro com MAE RGB <= 12,0 medido, áudio com crossfade de 0,25 s.
7. **Auditoria obrigatória**: toda entrega passa por contact sheet inspecionado +
   checagem crítica (ffprobe, blackdetect, freezedetect, volumedetect). Máx. 3
   rodadas de correção; corrections só nos itens reprovados.
8. **Catraca de não-regressão**: nenhuma correção pode quebrar cena já aprovada;
   regras aprendidas ficam registradas em `memory/learned-rules.md`.
9. **Registro**: toda instalação/fallback entra em `build_install.log` (métodos A–D).
   Nada de "parar no primeiro erro".
