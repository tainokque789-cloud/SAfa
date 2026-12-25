# Constituição (regras técnicas imutáveis)

- Formato: 1080x1920 (9:16 vertical), 30 fps, progressivo.
- Vídeo: H.264 (libx264, yuv420p, profile high), faststart.
- Áudio: AAC-LC, 48 kHz, estéreo, 192 kbps.
- Loudness: integrado alvo -14 LUFS (faixa aceitável -16 a -12); pico real (true peak) <= -1.0 dBTP.
- Duração alvo: 15,0 s (tolerância ±0,2 s).
- Safe zones TikTok (em pixels no quadro 1080x1920):
  - Topo: 150 px livres (nada de texto em y < 150).
  - Base: 320 px livres (nada de texto/UI em y > 1600).
  - Direita: 140 px livres (nada de texto em x > 940).
  - Texto na tela: 5–8 palavras, alto contraste, dentro da área segura, nunca sobre o rosto dos stickmans.
- Proibido: início com saudação/vinheta/tela preta; encerramento com "Obrigado por assistir", "Até a próxima" ou fade-out preto.
- Proibido: slideshow 2D, imagem estática com zoom, planos de fundo chapados.
- Voz: neural natural pt-BR. Nunca aprovar voz robótica/metálica (espeak/pyttsx3 cru).
- Trilha/SFX: ducking de -14 a -18 dB sob a voz.
- Rebuild determinístico: mesma seed => mesmos frames e mesmo áudio.
