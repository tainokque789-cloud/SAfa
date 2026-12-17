/**
 * plan.js — O PLANO do vídeo, em dados puros (sem THREE, sem DOM).
 *
 * Aqui ficam as duas únicas coisas que decidem se o vídeo presta:
 *   1. o trajeto da CÂMERA (`PATH`) — função pura de t;
 *   2. o trajeto do URSO (`BEAR_CUES`) — onde ele entra, por onde anda, onde para.
 *
 * Por que um módulo separado: o mesmo dado tem de ser lido por
 *   · o preview/render (`preview.js`),
 *   · o portão de qualidade (`scripts/analyze-path.mjs`),
 *   · o planejador (`scripts/plan-bear.mjs`), que roda em node sem navegador.
 * Quando o plano morava dentro do preview, cada correção exigia renderizar
 * 60 minutos para descobrir que o urso entrava de dentro do quadro.
 *
 * REGRAS que este arquivo tem de respeitar (ver SKILL.md §13.3.4):
 *   · o urso nunca chega a menos de 3 m da câmera;
 *   · o urso ENTRA ANDANDO, de fora do quadro ou de trás de uma parede, e sai
 *     andando — nunca aparece/some no meio do quadro;
 *   · a câmera não atravessa objeto e não dá zoom sem motivo.
 */

export const FOV_V = 68; // vertical, no enquadramento 9:16
export const ASPECT = 9 / 16;
export const TOTAL = 93; // segundos
/** Meia-abertura HORIZONTAL do quadro, em radianos (é ela que decide o corte). */
export const HALF_FOV_H = Math.atan(Math.tan((FOV_V * Math.PI) / 360) * ASPECT);

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = (x) => {
  const t = clamp(x, 0, 1);
  return t * t * (3 - 2 * t);
};

// ─────────────────────────────────────────────────────────── roteiro de câmera
// pos = olho (y é sempre a altura do olho), look = alvo do olhar.
export const PATH = [
  // ── INTRO (0–23 s): sala → porta → corredor → porta da cozinha → entra
  // O primeiro quadro é o que decide se o vídeo é assistido: a câmera começa
  // SENTADA no sofá, atrás do encosto, olhando a TV (é o que a narração diz:
  // "a televisão perde o sinal"). A versão anterior começava em (x=-3,4 z=6,2)
  // e o encosto do sofá cortava o quadro na diagonal.
  // PUSH-IN: a primeira versão ficava 3,5 s parada na TV — o gate de retenção
  // proíbe plano parado acima de 2 s, e os 3 primeiros segundos são justamente
  // os que decidem se o vídeo é assistido. Agora a lente avança 0,67 m.
  {t: 0.0, pos: [-4.05, 1.56, 3.64], look: [-8.3, 1.10, 3.60]},
  {t: 1.6, pos: [-4.38, 1.58, 3.57], look: [-8.3, 1.13, 3.57]},
  {t: 3.2, pos: [-4.72, 1.60, 3.48], look: [-8.3, 1.16, 3.54]},
  // levanta e GIRA no lugar (sem passar por cima do sofá): o olhar varre a
  // parede do fundo e para na porta do corredor
  // levantar e girar 180° em 4,4 s, com o alvo SEMPRE a 3 m: na v3 o alvo
  // encostava na lente (0,95 m) e o giro virava um chicote de 192°/s
  {t: 4.6, pos: [-4.3, 1.68, 3.8], look: [-7.0, 1.5, 5.5]},
  {t: 6.4, pos: [-4.35, 1.72, 4.0], look: [-6.2, 1.55, 6.6]},
  {t: 8.0, pos: [-4.25, 1.72, 4.12], look: [-2.6, 1.58, 5.5]},
  {t: 9.0, pos: [-4.2, 1.72, 4.2], look: [-1.9, 1.6, 3.9]},
  {t: 11.5, pos: [-2.4, 1.72, 3.9], look: [-1.1, 1.6, 3.9]},
  {t: 13.5, pos: [-1.2, 1.72, 3.9], look: [0, 1.6, 2.8]},
  {t: 15.2, pos: [-0.8, 1.72, 3.9], look: [0, 1.6, 2.4]},
  {t: 16.8, pos: [-0.2, 1.72, 2.2], look: [0, 1.55, -0.4]},
  {t: 19.5, pos: [-0.25, 1.72, 0.2], look: [-0.9, 1.6, -3.2]},
  // passa pelo VÃO da cozinha (z = -4,2), não pela parede
  {t: 21.3, pos: [-0.45, 1.72, -4.15], look: [-1.6, 1.6, -4.2]},
  {t: 23.0, pos: [-2.0, 1.72, -4.2], look: [-4.4, 1.55, -4.2]},
  // ── aviso (23–33): o urso já está plantado entre a ilha e a bancada; a
  // câmera abre o quadro aos poucos e PARA (zoom só até o fim do movimento)
  {t: 24.5, pos: [-2.5, 1.72, -4.12], look: [-5.0, 1.52, -3.3]},
  {t: 26.0, pos: [-3.0, 1.72, -4.0], look: [-6.4, 1.5, -2.9]},
  // a câmera PARA a 3,8 m do urso: na v3 ela avançava até 2,57 m e ele virava
  // um paredão de pelo no quadro ("se aproxima do urso demais")
  {t: 29.5, pos: [-4.2, 1.72, -3.9], look: [-7.2, 1.45, -2.3]},
  {t: 33.0, pos: [-4.6, 1.72, -3.8], look: [-7.6, 1.4, -2.0]},
  // ── regra: bancada e ilha (o olhar desce para o pote; o urso sai por ali)
  {t: 35.5, pos: [-4.4, 1.72, -3.0], look: [-6.2, 1.25, -2.5]},
  {t: 38.5, pos: [-4.2, 1.7, -2.6], look: [-5.5, 1.05, -3.2]},
  // meia-volta do pote para o corredor, em dois tempos (o alvo do pote está a
  // 1,4 m: sem os nós intermediários, o giro de 217° chicoteava em 40 s)
  {t: 39.8, pos: [-3.9, 1.71, -2.9], look: [-5.9, 1.1, -4.4]},
  {t: 41.2, pos: [-3.4, 1.72, -3.1], look: [-1.4, 1.5, -5.6]},
  {t: 42.667, pos: [-3.0, 1.72, -2.9], look: [0.2, 1.6, -3.6]},
  // ── passos: corredor → garagem
  // o giro de 180° é feito em DOIS tempos, com alvo a 3-6 m: na v3 o alvo
  // passava pelo eixo da lente (0,6 → -6,0 com a câmera em -1,5) e o quadro
  // chicoteava a 587°/s em 45,2 s
  {t: 44.2, pos: [-2.8, 1.72, -3.3], look: [-3.4, 1.6, -6.2]},
  {t: 46.2, pos: [-1.6, 1.72, -3.9], look: [-6.4, 1.5, -4.6]},
  // a bancada da cozinha ocupa x -8,9..-8,3 em z -4,9..-1,1 e fica na frente
  // da porta da garagem: o trajeto passa pela FOLGA ao norte dela (z ≈ -5,1),
  // senão a câmera atravessava armário e fogão (era o "atravessa a parede")
  {t: 48.5, pos: [-4.2, 1.72, -4.2], look: [-9.4, 1.4, -4.2]},
  // A GARAGEM TEM UM CARRO NO MEIO (4,2 x 1,8 m em -13,-4,2). Mirando a -14,4,
  // o carro tapava o urso: sobrava um borrão amarelo acima do teto do carro.
  // A câmera contorna o carro pela FAIXA NORTE (z ≈ -2) e olha para o oeste —
  // aí a linha de visão passa livre e o urso aparece inteiro, de frente.
  {t: 50.0, pos: [-7.9, 1.72, -4.2], look: [-10.4, 1.35, -2.6]},
  {t: 51.4, pos: [-10.05, 1.72, -4.0], look: [-13.4, 1.3, -2.2]}, // cruza o vão pelo MEIO
  {t: 52.667, pos: [-11.55, 1.72, -2.4], look: [-15.2, 1.25, -1.65]},
  // ── pote vazio: volta pelo mesmo vão e encara a ilha
  // A virada é feita em DOIS tempos, com alvo longe da lente. Na v3 o alvo do
  // olhar passava POR DENTRO da câmera (de -14,4 para -6,4 com a lente em
  // -10,6) e a direção girava 719°/s — era um "chicote" de câmera.
  {t: 54.0, pos: [-11.7, 1.72, -2.2], look: [-15.3, 1.25, -1.6]},
  // Segura o urso em quadro até o CORTE (56,4): antes a câmera voltava
  // caminhando 5 s pelo vão — era o maior trecho sem nada acontecendo.
  {t: 55.1, pos: [-11.25, 1.70, -3.05], look: [-15.2, 1.28, -1.9]},
  {t: 56.4, pos: [-11.05, 1.70, -2.85], look: [-15.3, 1.28, -1.7]},
  // ── CORTE 1 (56,4 s): garagem → cozinha, no pote do chão
  {t: 56.4001, pos: [-7.2, 1.62, -3.95], look: [-5.5, 1.05, -3.25]},
  {t: 58.0, pos: [-6.4, 1.55, -3.9], look: [-5.45, 1.02, -3.2]},
  // O POTE: a câmera contorna a ilha pelo LESTE e se inclina até ~1,0 m do
  // vidro — é a distância em que a MÃO alcança. Do lado oeste (v3) a lente
  // ficava em cima da louça da ilha: um borrão branco no canto do quadro.
  {t: 60.0, pos: [-4.85, 1.46, -3.75], look: [-5.45, 1.0, -3.15]},
  // o olhar sobe do pote (0,95 m) para a bancada (3,2 m) ANTES de girar: girar
  // com alvo curto é o que produz o chicote
  {t: 63.0, pos: [-4.7, 1.44, -3.7], look: [-7.4, 1.3, -4.6]},
  {t: 63.667, pos: [-4.6, 1.48, -3.62], look: [-6.6, 1.35, -5.4]},
  // ── CORTE 2 (63,667 s): pote → corredor, na virada do bloco "não olhe".
  // Antes eram 3,2 s de meia-volta + 3 s caminhando num corredor vazio.
  // O OLHAR VAI PELO EIXO DO CORREDOR (z ≈ -4,4). Mirar em z=-5,6 daqui
  // atravessava a parede do fundo: o corte caía num retângulo de reboco.
  // o corte cai JÁ DENTRO do vão do corredor, com a porta do banheiro no meio
  // do quadro — cortar de fora deixava só reboco e batente na tela
  // o corte salta 5 m: do pote (close) para o eixo do corredor, com a porta
  // do banheiro no fim do quadro — é o enquadramento que já estava validado
  {t: 63.6671, pos: [0.4, 1.72, -4.26], look: [3.4, 1.55, -4.8]},
  // passa pelo MEIO do vão do corredor (z = -4,2): pela beirada do batente a
  // folga caía para 0,23 m e a parede raspava na lente
  {t: 66.0, pos: [1.6, 1.72, -4.28], look: [3.8, 1.52, -5.2]},
  {t: 68.4, pos: [2.8, 1.72, -4.32], look: [4.2, 1.5, -5.8]},
  {t: 70.6, pos: [3.7, 1.72, -4.4], look: [4.5, 1.52, -6.4]},
  {t: 73.333, pos: [4.3, 1.7, -5.72], look: [4.62, 1.5, -6.92]},
  // ── ele fareja: colado no espelho (é o momento em que o urso aparece no
  // reflexo — o espelho devolve QUEM ESTÁ ATRÁS de você, não você)
  {t: 76.0, pos: [4.42, 1.62, -6.02], look: [4.6, 1.46, -6.94]},
  {t: 77.7, pos: [4.3, 1.66, -6.06], look: [4.58, 1.45, -6.95]},
  {t: 79.3, pos: [4.48, 1.57, -6.1], look: [4.58, 1.44, -6.95]},
  // ── CORTE 3 (79,3 s): o vidro bate e o filme PISCA — o quadro salta 0,35 m
  // para o lado e o olhar desce para a pia. É o susto do bloco "ele fareja".
  {t: 79.3001, pos: [4.52, 1.6, -6.1], look: [4.6, 1.44, -6.94]},
  {t: 81.0, pos: [4.54, 1.58, -6.18], look: [4.6, 1.49, -6.94]},
  {t: 82.667, pos: [4.56, 1.56, -6.26], look: [4.6, 1.53, -6.94]},
  // ── fim: quarto
  // o 180° do espelho para o quarto, em três tempos e com alvo sempre a 2,5 m+
  // (na v3 o alvo do espelho estava a 0,95 m da lente: qualquer giro virava
  // chicote de 317°/s em 83,3 s)
  {t: 83.4, pos: [4.5, 1.62, -5.4], look: [4.7, 1.5, -6.9]},
  {t: 85.0, pos: [4.7, 1.68, -4.6], look: [7.4, 1.6, -4.4]},
  {t: 86.4, pos: [5.4, 1.7, -3.4], look: [7.6, 1.6, -1.0]},
  {t: 87.5, pos: [6.95, 1.7, -1.2], look: [7.2, 1.5, 2.6]},
  // o urso aparece na porta e a lente avança nele: sem este nó eram 5,5 s
  // com o mesmo enquadramento
  {t: 90.4, pos: [7.02, 1.7, 0.2], look: [7.3, 1.42, 3.5]},
  {t: 93.0, pos: [7.05, 1.7, 1.2], look: [7.4, 1.1, 4.6]},
];

/**
 * CORTES SECOS (jump cuts). Cada nó daqui tem um gêmeo em t+0,0001 com outro
 * enquadramento: o trajeto "salta" num quadro. Os gates de velocidade e de
 * tranco IGNORAM esses quadros — senão o corte vira "aceleração infinita".
 */
export const CUTS = [56.4, 63.667, 79.3];

/**
 * Efeitos de luz presos ao tempo (determinísticos, sem Math.random):
 *  · corredor: duas quedas curtas — "o corredor está mais escuro do que ontem";
 *  · garagem: o pendente balança devagar (antes do urso aparecer, o quadro tem
 *    de estar vivo; o gate proíbe plano parado em trecho sem personagem).
 */
export function lightFx(t) {
  let corridor = 1;
  for (const [at, dur] of [[12.1, 0.22], [12.46, 0.14], [14.75, 0.18]]) {
    if (t >= at && t < at + dur) corridor = 0.16;
  }
  // cozinha: duas quedas no trecho "não há passos" (a câmera está na cozinha
  // entre 42 e 48 s — piscar o corredor ali era piscar fora do quadro)
  let kitchen = 1;
  for (const [at, dur] of [[45.5, 0.2], [46.05, 0.12], [47.3, 0.16]]) {
    if (t >= at && t < at + dur) kitchen = 0.2;
  }
  // garagem: o pendente balança quando ele está EM QUADRO (48,5–52,5 s)
  const sway = t > 48.0 && t < 52.5 ? Math.sin((t - 48.0) * 1.45) * 0.1 : 0;
  // exposição: a queda de luz tem de valer para o QUADRO inteiro. Só o
  // SpotLight não bastava — a cozinha também é iluminada pela sala, e o bulbo
  // emissivo é fundido no mergeStatic (não dá para apagar peça por peça).
  const exposure = Math.min(corridor, kitchen) < 1 ? 0.38 : 1;
  return {corridor, kitchen, garageSway: sway, exposure};
}

/**
 * STORY-TO-SHOT: cada frase de ação da narração tem seu instante, e cada
 * instante tem de virar um still de conferência em out/stills/. Os gates de
 * vídeo medem câmera; só o olho confere se a AÇÃO narrada está na tela.
 * `node scripts/action-stills.mjs` renderiza esta lista.
 */
export const ACTIONS = [
  {t: 1.0, id: 'tv-sem-sinal', phrase: 'a televisão perde o sinal'},
  {t: 11.5, id: 'corredor-escuro', phrase: 'o corredor está mais escuro que ontem'},
  {t: 18.4, id: 'porta-cozinha', phrase: 'a porta da cozinha está aberta e a luz acesa'},
  {t: 30.5, id: 'urso-na-cozinha', phrase: 'se você ver o urso na sua cozinha'},
  {t: 33.4, id: 'urso-imovel', phrase: 'fique imóvel'},
  {t: 37.2, id: 'mel-no-chao', phrase: 'encoste o mel no chão'},
  {t: 45.2, id: 'chao-sem-passos', phrase: 'não há passos'},
  {t: 47.6, id: 'dois-metros', phrase: 'ele está a dois metros de você'},
  {t: 53.6, id: 'sorriso-nao-muda', phrase: 'o sorriso dele não muda'},
  {t: 55.4, id: 'cabeca-vira', phrase: 'só a cabeça vira devagar na sua direção'},
  {t: 59.9, id: 'pega-o-pote', phrase: 'a mão alcança o pote'},
  {t: 66.6, id: 'nao-olhe-nos-olhos', phrase: 'não olhe nos olhos dele'},
  {t: 76.6, id: 'espelho-urso', phrase: 'ele vai farejar a tampa'},
  {t: 79.4, id: 'vidro-bate', phrase: 'se a sua mão tremer e o vidro bater'},
  {t: 88.9, id: 'urso-na-porta', phrase: 'se você ver o urso na sua cozinha'},
  {t: 92.2, id: 'nao-pisque', phrase: 'não pisque'},
];

/** Câmera do tour: função pura de t (segundos) → {pos:[x,y,z], look:[x,y,z]}. */
export function cameraAt(t) {
  const tt = clamp(t, 0, TOTAL);
  let i = 0;
  while (i < PATH.length - 2 && PATH[i + 1].t < tt) i++;
  const a = PATH[i];
  const b = PATH[i + 1];
  const k = smooth((tt - a.t) / Math.max(0.0001, b.t - a.t));
  const pos = [
    a.pos[0] + (b.pos[0] - a.pos[0]) * k,
    a.pos[1] + (b.pos[1] - a.pos[1]) * k,
    a.pos[2] + (b.pos[2] - a.pos[2]) * k,
  ];
  const look = [
    a.look[0] + (b.look[0] - a.look[0]) * k,
    a.look[1] + (b.look[1] - a.look[1]) * k,
    a.look[2] + (b.look[2] - a.look[2]) * k,
  ];
  // respiração/andada: micro-oscilação determinística
  pos[1] += Math.sin(tt * 2.1) * 0.0035;
  pos[0] += Math.sin(tt * 1.3) * 0.002;
  return {pos, look};
}

// ───────────────────────────────────────────────────── onde o urso APARECE
// Cada cue é uma LISTA DE NÓS no tempo: [t, x, z, off?]. `off: true` marca o nó
// que o planejador considera "ainda fora do quadro / atrás da parede". O urso
// só existe entre o primeiro e o último nó — e os dois têm de estar escondidos,
// senão ele pisca na frente da lente (defeito do v3: aparecia do nada em 23 s e
// em 50 s, e saía do nada em 53 s).
//
// Regra de ouro: o nó de entrada fica ATRÁS de alguma coisa (parede, ilha,
// bancada) ou fora da abertura da lente; o de saída idem. No meio, ele anda.
export const BEAR_CUES = [
  {
    id: 'cozinha',
    nodes: [
      // Escondido atrás da parede do corredor quando a câmera ainda está no vão.
      {t: 21.2, x: -3.6, z: -0.6, off: true},
      {t: 22.4, x: -5.3, z: -1.0},
      {t: 23.6, x: -7.4, z: -1.35},
      // planta no chão entre a ilha e a bancada e vira a cabeça para você
      {t: 32.6, x: -7.5, z: -1.3, face: 'cam'},
      // sai andando para o canto noroeste, enquanto a câmera desce o olhar para
      // o pote: ele deixa o quadro pelas costas, sem sumir na frente da lente
      {t: 34.6, x: -8.2, z: -0.6},
      {t: 36.4, x: -8.6, z: -0.3, off: true},
    ],
  },
  {
    id: 'garagem',
    occluded: true, // entra/sai ESCONDIDO PELO CARRO — quem prova é analyze-path.mjs,
    // que testa oclusão com os colliders; plan-bear só mede ângulo e distância
    nodes: [
      // Ele está ATRÁS DO CARRO (a linha de visão passa por dentro do carro nos
      // dois pontos de vista) e sai andando de lá para a faixa norte: o carro
      // revela ele aos poucos, de frente para a câmera. Na v3 ele ficava de
      // costas atrás do capô — sobrava um borrão amarelo sem cara de urso.
      {t: 49.2, x: -15.5, z: -4.0, off: true},
      {t: 51.2, x: -15.4, z: -2.6},
      {t: 53.2, x: -15.3, z: -1.55, face: 'cam'},
      {t: 54.4, x: -15.3, z: -1.55, face: 'cam'},
      {t: 56.4, x: -15.6, z: -3.2, off: true},
    ],
  },
  {
    id: 'quarto',
    nodes: [
      // último plano: entra pela porta do quarto e caminha devagar até a cama
      {t: 85.6, x: 3.2, z: 6.2, off: true},
      {t: 88.4, x: 5.4, z: 5.6},
      {t: 90.6, x: 7.6, z: 5.0, face: 'cam'},
      // fica em quadro até o ÚLTIMO quadro (sair em 92,6 deixava 0,4 s de
      // sala vazia antes do fade — era o "urso some do nada" de novo)
      {t: 93.0, x: 7.6, z: 5.0, face: 'cam', final: true},
    ],
    final: true, // o vídeo ACABA com ele em quadro (fade no fim), não é pop
  },
];

const STRIDE = 0.8; // metros por passo (meio ciclo = π rad)

/**
 * Estado do urso em t: `null` se ele não está em cena.
 * `{pos:[x,y,z], yaw, phase, speed, walking, index}` — `phase` alimenta
 * `bearPose()` (passada) e `speed` decide a amplitude do balanço.
 */
export function bearAt(t, cam = cameraAt(t)) {
  for (let c = 0; c < BEAR_CUES.length; c++) {
    const cue = BEAR_CUES[c];
    const n = cue.nodes;
    if (t < n[0].t || t > n[n.length - 1].t) continue;
    let i = 0;
    while (i < n.length - 2 && n[i + 1].t < t) i++;
    const a = n[i];
    const b = n[i + 1];
    const span = Math.max(0.0001, b.t - a.t);
    const k = clamp((t - a.t) / span, 0, 1);
    const x = a.x + (b.x - a.x) * k;
    const z = a.z + (b.z - a.z) * k;
    const dist = Math.hypot(b.x - a.x, b.z - a.z);
    const speed = dist / span;
    // fase acumulada desde o nó 0 (passada contínua, sem reiniciar a cada nó)
    let walked = 0;
    for (let j = 0; j < i; j++) walked += Math.hypot(n[j + 1].x - n[j].x, n[j + 1].z - n[j].z);
    walked += dist * k;
    const phase = (walked / STRIDE) * Math.PI;
    // yaw: anda olhando para onde vai; parado, olha para a câmera se pedido
    const moving = speed > 0.05;
    const faceCam = (a.face === 'cam' && b.face === 'cam') || (!moving && (a.face === 'cam' || b.face === 'cam'));
    let yaw;
    if (faceCam || (b.face === 'cam' && k > 0.999)) {
      yaw = Math.atan2(cam.pos[0] - x, cam.pos[2] - z);
    } else if (moving) {
      yaw = Math.atan2(b.x - a.x, b.z - a.z);
    } else {
      yaw = Math.atan2(cam.pos[0] - x, cam.pos[2] - z);
    }
    return {pos: [x, 0, z], yaw, phase, speed, walking: speed > 0.05, index: c};
  }
  return null;
}

/**
 * Converte um ponto do MUNDO para o espaço da CÂMERA em t — a mesma conta que
 * `camera.worldToLocal`, mas pura (sem THREE), para poder ser avaliada em
 * qualquer t, inclusive fora do laço de render. É o que permite a mão agarrar
 * o pote exatamente onde ele está, sem depender do estado do quadro anterior.
 */
export function toCam(t, p) {
  const cam = cameraAt(t);
  const f = [cam.look[0] - cam.pos[0], cam.look[1] - cam.pos[1], cam.look[2] - cam.pos[2]];
  const fl = Math.hypot(f[0], f[1], f[2]) || 1;
  // a câmera olha para -z no próprio espaço → eixo z = -frente
  const zc = [-f[0] / fl, -f[1] / fl, -f[2] / fl];
  const up = [0, 1, 0];
  let xc = [up[1] * zc[2] - up[2] * zc[1], up[2] * zc[0] - up[0] * zc[2], up[0] * zc[1] - up[1] * zc[0]];
  const xl = Math.hypot(xc[0], xc[1], xc[2]) || 1;
  xc = [xc[0] / xl, xc[1] / xl, xc[2] / xl];
  const yc = [zc[1] * xc[2] - zc[2] * xc[1], zc[2] * xc[0] - zc[0] * xc[2], zc[0] * xc[1] - zc[1] * xc[0]];
  const d = [p[0] - cam.pos[0], p[1] - cam.pos[1], p[2] - cam.pos[2]];
  return [
    d[0] * xc[0] + d[1] * xc[1] + d[2] * xc[2],
    d[0] * yc[0] + d[1] * yc[1] + d[2] * yc[2],
    d[0] * zc[0] + d[1] * zc[1] + d[2] * zc[2],
  ];
}

/**
 * A PEGADA do pote de mel (defeito do v3: "o personagem não pega nada na mão").
 * Tudo aqui é função de t — nada de estado acumulado, senão o quadro deixa de
 * ser determinístico e o render (que pula quadros) mostra outra coisa.
 */
export const POT_BEAT = {
  ready: 56.8, // a mão sai do repouso e vai em direção ao pote
  grab: 59.6, // AGARRA (o pote passa a ser filho da mão: nada se move no mundo)
  rise: 61.2, // ERGUE ~0,4 m e traz para perto da lente
  hold: 63.0, // segura
  drop: 64.6, // abaixa fora do quadro (o resto do vídeo é corredor/banheiro)
};

/** Ângulo (rad) entre o eixo da lente e o urso — > HALF_FOV_H = fora do quadro. */
export function bearAngle(t, cam = cameraAt(t)) {
  const b = bearAt(t, cam);
  if (!b) return null;
  const dx = b.pos[0] - cam.pos[0];
  const dz = b.pos[2] - cam.pos[2];
  const fx = cam.look[0] - cam.pos[0];
  const fz = cam.look[2] - cam.pos[2];
  const fl = Math.hypot(fx, fz) || 1;
  const bl = Math.hypot(dx, dz) || 1;
  const cos = clamp((dx * fx + dz * fz) / (fl * bl), -1, 1);
  return {angle: Math.acos(cos), dist: bl, bear: b};
}
