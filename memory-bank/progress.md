# Progress (versão podada — 100% dos fatos, números e caminhos preservados)

## Fatos-base
- Repo `/home/user/SAfa`, branch `arena/5acf0efc-safa` @ `4741cc5`. Entrada do pedido veio `[PREENCHER]` → roteiro-padrão pt-BR 24s em `scenes/script.txt`.
- Ambiente: sem ffmpeg/ffprobe/blender/espeak no PATH; venv `.venv` (PyPI): pillow 13.0.0, numpy 2.4.6, imageio-ffmpeg (ffmpeg acessado via `work/ffmpeg`), edge-tts 7.4.2, piper-tts, moderngl/pyrender/trimesh (teste C).
- Referências (só consulta): `estilo3.mp4` 73,67s 576x1022@30 + AAC; `ssstik.io_1797105653019.mp4` 122,99s 576x1024@30.
- SDD: `specs/constitution.md`, `specs/spec.md` (AC-1..AC-8), `specs/plan.md`, `specs/tasks.md`. Esqueleto: `scenes/skeleton.json` (4 cenas × 6s, câmera/XYZ/props, 69 palavras = 172,5 WPM, gancho 0–3s = 3,0 WPS "13º dragão", re-gancho 12s, loop frame0≈frame719).

## Log de fallbacks A→B→C→D (literal, logs completos em work/tts_log.txt e work/render_log.txt)
- **Voz A** (API neural via env): FALHA — nenhuma de OPENAI_API_KEY/ELEVENLABS_API_KEY/AZURE_SPEECH_KEY configurada.
- **Voz B** (edge-tts pt-BR-AntonioNeural): FALHA — `Cannot connect to host speech.platform.bing.com:443`.
- **Voz C** (piper-tts pt_BR-fabes-medium via huggingface.co): FALHA — 0 bytes; retry 240s → `curl (35) OpenSSL SSL_ERROR_SYSCALL in connection to huggingface.co:443`.
- **Voz D**: áudio procedural (música Am–F–C–G + SFX) em `scripts/make_audio.py` → `work/audio_final.wav` peak −1,5 dB. **Narração = FALHA DECLARADA** (constitution §3), legenda carrega o roteiro.
- **Render A** (Blender): FALHA — ausente do PATH. **B** (Three.js/Playwright): FALHA — sem browsers/Chromium, download fora dos hosts permitidos. **C** (moderngl/pyrender): FALHA — sem contexto GL standalone headless. **D**: renderer procedural `scripts/stickman3d.py` + `scripts/scene_01..04.py` → 720 frames PNG em 129s → ffmpeg.

## Gauntlet (Construtor × Crítico cego) — `scripts/audit.py`, `audit/critic.json`
- Rodada 1: enquadramento 9:16 (imperador cortado), jarro-tubo, dragões flutuantes → corrigido (X comprimido p/ ±1,8m, sprite recortado, dragões na boca).
- Rodada 2: câmera espelhada (`right` invertido), `cy + h*0.30` desalinhava o jarro, fosso antes do chão, tempos globais≠locais nas cenas 2/3 → corrigido.
- Rodada 3: pescoços dos dragões longos/tilt ignorado, losango flutuante, conselheiro cortado → corrigido.
- Pós-render: `freezedetect` flagrou hold estático 21,5–22,7s (cena 4) → correção mínima (bola rola, push-in, braço relaxa) → freeze = 0. Nenhuma regressão de nota ≥8 (catraca OK).

## Resultado final medido (`audit/audio_check.txt`)
- `output/final_tiktok.mp4`: 24,00s, 720 frames, 1080x1920 30fps H.264 yuv420p + AAC 160k, 7,5 MB.
- Áudio: peak −1,8 dB (AC-3 ≤ −1,0 PASS), mean −15,7 dB. Loop MAD composição frame0×719 = 1,00/255 (full 3,62). Freeze ≥1s = 0.
- Crítico (0–10): silhueta 8, cenário 7, iluminação/câmera 7, gancho 9, safe zones 9, fluidez 8, áudio 3, loop 9 → média 7,50. `maior_lacuna` = narração ausente (Método D); correção mínima (sem re-render) em `audit/critic.json`.

## Rodada 2 (pedido do usuário)
- Pedido: cenário mais detalhado, stickmans 3D de verdade, tudo 3D bem-feito e com iluminação.
- Ação: novo `scripts/renderer3d.py` (rasterizador 3D CPU via numba 0.68.1, z-buffer, shading por pixel c/ 3 luzes direcionais + pontuais, texturas procedurais, malhas de personagens/jarro/dragões/palácio), reusando poses/câmeras do skeleton. Ver specs/spec.md Rodada 2.

## Rodada 2 — resultado (3D detalhado c/ iluminação)
- Novo `scripts/renderer3d.py`: malhas (esferas/cilindros/lathe do jarro/torus/cones), roster cheio de personagens (robe em anéis, rosto em textura UV), dragões em círculo completo, palácio texturizado (piso/tapete/pedra/fluting/bronze), fosso c/ lava+chamas, muralhas c/ torres+bandeiras animadas. Rasterizador numba: z-buffer + normais interpoladas + 3 luzes direcionais e pontuais (chandeliers c/ flicker, fogo, bola) por pixel + especular Blinn-Phong + fog.
- Bugs corrigidos nas 3 rodadas v2: olhos da textura fora do canvas (`ey=-8`), superexposição (luzes/emissivos), dragões-coroa (pescocos flutuantes->superficie, circulo completo), tapete cobrindo o fosso, torres fora do enquadramento, losango flutuante do trono.
- Render v2: 720 frames em 1077s (4 blocos de 180 via `scripts/render_all_v2.py`), encode CRF21 = 16 MB (CRF18 era 23 MB). Auditoria: 24,00s/720f, peak -1,8 dB, mean -15,7 dB, freeze=0, loop MAD comp 8,60/255 (residual = fase do flicker/glow; composição idêntica), Crítico média 7,75 (cenário 8, iluminação 8, áudio segue 3).
