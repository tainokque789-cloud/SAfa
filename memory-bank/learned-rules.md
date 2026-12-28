# Regras aprendidas durante a execução

Regras acumuladas ao executar a skill "O Portal". Cada regra nasceu de um teste real
no ambiente (2 vCPU, 3 GB RAM, sem GPU, sem apt, saída de rede só para
github/npm/pypi). Numeração estável: não renumerar, só acrescentar.

## Ambiente

1. **Não há Blender, ffmpeg de sistema, Chromium nem GPU.** Verificado com `which`:
   só `node 22`, `npm`, `python3`, `gcc/g++/make`. Qualquer plano que dependa de
   `apt-get` morre: o índice de pacotes está vazio (`E: Unable to locate package`).
2. **npm e pypi funcionam; nodejs.org e storagel.googleapis.com não.** `node-gyp`
   falha ao baixar headers do Node ⇒ módulos nativos (`gl`/headless-gl) são
   inviáveis mesmo que houvesse headers de GL (também ausentes).
3. **Chromium via `@sparticuz/chromium` + `puppeteer-core` funciona** (binário vem
   dentro do tarball do npm, sem download externo) e oferece **WebGL2 real** via
   ANGLE/SwiftShader — ou seja, Three.js roda em CPU sem placa de vídeo.
4. **O Chromium do npm não abre sem 3 bibliotecas NSS** (`libnspr4.so`,
   `libnss3.so`, `libnssutil3.so`). Como o binário tem `BIND_NOW` + símbolos
   versionados (`NSS_3.2`, `NSS_3.3`, `NSS_3.4`, `NSS_3.6`, `NSS_3.9.2`, `NSS_3.30`,
   `NSSUTIL_3.12.3`), um stub ingênuo não basta: é preciso gerar as versões com
   `.symver` + `--version-script`. `scripts/nss-stubs.mjs` faz isso a partir do
   próprio binário (readelf) e resolve com 43 símbolos. Só é seguro porque não
   navegamos em HTTPS: TLS real continua inutilizável nesse ambiente.
5. **ffmpeg existe como pacote npm** (`@ffmpeg-installer/ffmpeg`, binário estático
   em `node_modules/@ffmpeg-installer/linux-x64/ffmpeg`) com `libx264` **e** `aac`
   — suficiente para H.264/yuv420p + AAC. Nada de `apt install ffmpeg`.

## Render

6. **Um frame por chamada, tempo absoluto.** O render headless precisa ser
   determinístico: `renderAt(frame)` com PRNG semeado; nada de `requestAnimationFrame`
   nem `performance.now()`. Sem isso, uma nova tentativa de plano não é reprodutível.
7. **Custo manda no design.** Com SwiftShader, cada efeito é pago em CPU: um shadow
   map 1024², nenhum SSAO, bloom em 3 níveis próprios em vez do `UnrealBloomPass`
   (5 mipmaps × 2 passes). O orçamento é ≤ 3,5 s por frame a 1080×1920; se estourar,
   corta-se efeito, **nunca** a resolução (proibido degradar a entrega).
8. **Texturas procedurais em `<canvas>` 2D** (concreto, placas, janelas, grade do AC,
   poeira) evitam qualquer dependência de asset externo e mantêm o repositório leve.
9. **Reflexo úmido barato**: `roughnessMap` de poças + envMap + cópias invertidas
   aditivas dos emissores (portal/janelas/postes) sob um piso semitransparente.
   Ray-marching/cubemap dinâmico custaria mais que o filme inteiro.
10. **Legenda é DOM, não pixel.** Overlay HTML sobre o canvas é capturado no
    `page.screenshot`; garante 44 px exatos, fundo a 60 % e nunca sobre o rosto
    (o terço inferior fica livre em todos os planos).
11. **Recorte ciano + key lateral quente** é o que separa o stickman do fundo escuro:
    sem o rim light 6500 K o corpo branco `#E8EDF7` se funde com a fachada `#0B1020`.

## Rig e animação

12. **Segmento nasce apontando para -Y.** O tronco e o pescoço precisam de `up=true`
    (crescem para +Y). Sem isso o cilindro do tronco desce e o personagem aparece
    decapitado — cabeça flutuando sobre as pernas. Foi o bug mais caro do dia.
13. **Abdução de ombro tem sinal:** com o personagem olhando para +Z, `z < 0` abre o braço
    esquerdo e `z > 0` abre o direito. Com o sinal trocado os braços cruzam na frente do
    rosto e o plano 1 vira um "bigode" branco.
14. **Sem IK, dobrar o joelho levanta o pé.** Solução barata e determinística: depois de
    aplicar a pose, medir a altura mundial do pé mais baixo e descer o `root` até tocar
    y=0 (plantio). Personagem deixa de flutuar em qualquer pose.
15. **Sombra de contato resolve 80% da leitura.** Um decal radial escuro no piso, escalado
    pela altura do objeto, "cola" personagem e arremessado no chão — o shadow map sozinho
    não dá conta de objetos finos (canela de 2 cm projeta um fio de sombra).

## Materiais e lente

16. **Rugosidade de junta = linha brilhante.** Colocar as juntas da calçada no *roughnessMap*
    mais lisas que o concreto transforma o piso numa pista de dança cheia de grades claras.
    Juntas ficam só no albedo; o brilho úmido vem das poças (rugosidade baixa) + envmap.
17. **Em 9:16, 35 mm com sensor de 36 mm na vertical → FOV vertical 54,4°.** Usar o FOV de
    37,8° (sensor "deitado") comprime o cenário: um portal de 2,2 m a 5 m ocupa a largura
    inteira e nenhum enquadramento respira.
18. **Objeto a 6,6 m + chão a 4 m não cabem num 35 mm** (precisaria de ~79° vertical). Em
    plano de queda, a câmera tem que fazer *tilt*: começa na fachada e desce junto com o
    objeto. Aceitar isso no desenho do plano é melhor que forçar um plano impossível.
19. **Captura: `canvas.toDataURL` é o caminho.** `page.screenshot` por CDP travou/demorou
    minutos com SwiftShader; `toDataURL` (JPEG/PNG) é estável. E o custo real do render só
    aparece no primeiro readback — sonda com `gl.readPixels(1×1)` antes de medir, senão o
    tempo "render" parece 5 ms e "encode" parece 6 s (era só o pipeline assíncrono).
