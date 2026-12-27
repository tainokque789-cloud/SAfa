# learned_rules — 1 linha por erro real corrigido

- bin de cena: cada triângulo tem 3 int32 (não 4 — o matid foi eliminado; material agora é por vértice) → o C lia 25% a mais e abortava em "read tris".
- shadow map com luz ortográfica: usar z NDC (c[2]*iw) como profundidade; 1/w é constante em projeção ortográfica e anulava todo o sombreamento.
- passe de profundidade da luz: NÃO fazer backface cull (a base do look_at inverte o sinal da área) — culling zerava o shadow map.
- grupo de face do boneco: rotacionar em torno do centro da CABEÇA (translate(head_c) @ euler @ translate(0,-HEAD_Y,0)); girar sobre a origem do espaço local destacava olhos/sobrancelhas em close-ups.
- yaw de braço/perna: aplicar rot_x(pitch) ANTES de rot_z(yaw) e não negar o sinal duas vezes — o dobro de negações quebrava o espelhamento entre lado esquerdo e direito.
- bpy (Blender 5.0.1 wheel do PyPI) importa mas morre em `ImportError: libXrender.so.1`: host sem nenhuma lib X11/GL → Blender/Cycles inviável aqui (registrado, não insistir).
- apt-get/dpkg são inutilizáveis (usuário não-root, /var/lib/apt/lists/partial ausente) → todo binário externo tem de vir do PyPI ou do registry npm.
- imageio-ffmpeg traz só o ffmpeg; ffprobe veio do npm `@ffprobe-installer/linux-x64` (registry.npmjs.org é permitido).
- pilha de vidro do Blender (download.blender.org), playwright CDN, huggingface e edge-tts (speech.platform.bing.com) estão fora da allowlist de rede → TTS neural indisponível, usar rota SFX procedurais do MODO_TESTE_10S.
- legendas: pré-renderizar o bloco em 2× e reduzir com LANCZOS na hora de colar; desenhar texto direto em 1080 px serrilhava o contorno.
- bloom: limiar do bright-pass em 1.05 (espaço linear) — com 0.85 o frame inteiro ficava leitoso e perdia contraste.
