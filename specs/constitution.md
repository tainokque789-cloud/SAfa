# Constitution — SAfa TikTok Stickman 3D Pipeline

## Princípios (invariantes)
1. **Vídeo final sempre válido primeiro**: formato travado 1080x1920, 30 fps, H.264 (yuv420p) + AAC, independente do método de render/voz que tiver sucesso.
2. **Degradação segura CPU-only**: cadeia A→B→C→D documentada; falha nunca é silenciosa — todo fallback vai para `memory-bank/progress.md` com a causa.
3. **Nunca aprovar voz robótica/metálica como PASS**: se TTS neural falhar (A/B/C), o Método D é áudio procedural (música/SFX) e a narração é declarada FALHA, não PASS.
4. **Esquema antes do código (SDD)**: `specs/*` + `scenes/skeleton.json` precedem qualquer script de cena.
5. **Construtor isolado vs. Crítico cego**: quem audita (`audit/critic.json`) não usa histórico de edição; notas 0–10 nos 8 critérios.
6. **Catraca de Karpathy**: máx. 3 correções por cena; patch que faça nota ≥8 regredir é revertido no ato e anotado em `learned-rules.md`.
7. **Safe zones TikTok invioláveis**: topo 150px, base 320px, direita 140px — legendas e HUD nunca nestas faixas.
8. **Sem anexos externos para reproduzir**: referências em MP4 na raiz são só referência visual; o pipeline roda com `scenes/script.txt` + código procedural.
9. **Poda de contexto sem perda**: ao podar logs, preservar 100% fatos, números e caminhos.
10. **Loop infinito**: último frame replica a composição do frame 0 e a última frase religa à primeira.

## Convenções
- Branch de trabalho fixa; commits pequenos por etapa.
- Artefatos pesados (frames soltos) em `work/` (ignorado); entregáveis em `output/`, `audit/`, `scenes/`, `scripts/`, `specs/`, `memory-bank/`.
- Idioma do roteiro/legendas: pt-BR. Medições sempre via `ffmpeg -i` (binário do pacote `imageio-ffmpeg`, sem ffprobe no sistema).
