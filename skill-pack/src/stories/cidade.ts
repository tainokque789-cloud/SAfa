/**
 * cidade.ts — beat map de "Na Minha Cidade Tem Uma Rua Que Não Existe".
 *
 * 60 s = 1800 frames @30fps. Roteiro literal em `examples/roteiro-cidade.md`.
 * Estrutura de retenção do TikTok: gancho (0-3,6 s) → promessa → aviso →
 * decisão → travessia → porta → batida → silêncio → reveal → virada cômica
 * (era o gato) → explicação (fundo da padaria) → "eu avisei" → CTA.
 *
 * Regras que o `audit-code.mjs` cobra (A3/A4/A7) e que `check-layout.mjs`
 * prova (L1/L2/L3/L6):
 *   · beats contíguos cobrindo [0, 1800), sem buraco;
 *   · locução ≤ ~2,8 palavras/s; legenda ≤ 52 chars por linha;
 *   · personagem inteiro dentro do frame SOB a câmera (|x| ≤ 1,05 m mesmo em
 *     push 1,2×), distância mínima de 0,67 m entre silhuetas;
 *   · uma cena por ato: door-closed (rua) → door-open (reveal) → room (padaria).
 */

import {FPS} from '../styles/tokens';
import type {Beat} from '../timing';

export const CIDADE_DURATION_FRAMES = 60 * FPS; // 1800 frames = 60 s

export const CIDADE_BEATS: Beat[] = [
  {
    id: 'gancho',
    start: 0,
    end: 108,
    narration: 'Na minha cidade tem uma rua que não existe no mapa.',
    emphasis: ['não existe'],
    caption: 'Na minha cidade tem uma rua que não existe',
    sfx: ['pop.mp3'],
    camera: {type: 'punch', scale: 1.12, at: 12},
    stage: 'door-closed',
    title: 'A RUA QUE NÃO EXISTE',
    actions: [
      {characterId: 'rex', pose: 'idle', expression: 'focus', fromX: -0.65, toX: -0.65, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'idle', expression: 'deadpan', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'gps',
    start: 108,
    end: 216,
    narration: 'O GPS erra o endereço. Sempre errou.',
    emphasis: ['Sempre'],
    caption: 'O GPS erra o endereço',
    sfx: ['pop.mp3'],
    camera: {type: 'static'},
    stage: 'door-closed',
    actions: [
      {characterId: 'rex', pose: 'point', expression: 'focus', fromX: -0.65, toX: -0.65, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'idle', expression: 'deadpan', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'aviso',
    start: 216,
    end: 330,
    narration: 'A Mia disse: não vai. Quem entra, volta estranho.',
    emphasis: ['não vai'],
    caption: 'Quem entra, volta estranho',
    sfx: [],
    camera: {type: 'push', from: 1.0, to: 1.1, targetX: 0.92},
    stage: 'door-closed',
    actions: [
      {characterId: 'rex', pose: 'idle', expression: 'focus', fromX: -0.65, toX: -0.65, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'point', expression: 'angry', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'decisao',
    start: 330,
    end: 432,
    narration: 'Eu fui. Claro que eu fui.',
    emphasis: ['Claro'],
    caption: 'Eu fui. Obviamente',
    sfx: ['pop.mp3'],
    camera: {type: 'pan', fromX: -0.1, toX: 0.1, scale: 1.04},
    stage: 'door-closed',
    actions: [
      {characterId: 'rex', pose: 'walk', expression: 'smirk', fromX: -0.65, toX: -0.2, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'idle', expression: 'sad', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'travessia',
    start: 432,
    end: 600,
    narration: 'Três quadras. Nenhum cachorro latiu.',
    emphasis: ['Nenhum'],
    caption: 'Nenhum cachorro latiu',
    sfx: [],
    camera: {type: 'pan', fromX: -0.1, toX: 0.3, scale: 1.04},
    stage: 'door-closed',
    actions: [
      {characterId: 'rex', pose: 'walk', expression: 'focus', fromX: -0.92, toX: -0.35, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'idle', expression: 'deadpan', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'porta',
    start: 600,
    end: 750,
    narration: 'No fim da rua: uma porta sem número.',
    emphasis: ['sem número'],
    caption: 'Uma porta sem número',
    sfx: [],
    camera: {type: 'push', from: 1.0, to: 1.14, targetX: 0.35},
    stage: 'door-closed',
    actions: [
      {characterId: 'rex', pose: 'point', expression: 'focus', fromX: 0.35, toX: 0.35, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'idle', expression: 'deadpan', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'batida',
    start: 750,
    end: 882,
    narration: 'Bati três vezes.',
    emphasis: ['três'],
    caption: 'Bati três vezes',
    sfx: ['knock-1.mp3', 'knock-2.mp3'],
    camera: {type: 'punch', scale: 1.14, at: 804},
    stage: 'door-closed',
    actions: [
      {characterId: 'rex', pose: 'point', expression: 'focus', fromX: 0.35, toX: 0.35, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'idle', expression: 'surprised', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'silencio',
    start: 882,
    end: 1020,
    narration: 'Silêncio. Do tipo que tem dono.',
    emphasis: ['dono'],
    caption: 'Silêncio do tipo que tem dono',
    sfx: ['heartbeat.mp3'],
    camera: {type: 'push', from: 1.05, to: 1.14, targetX: 0.0},
    stage: 'door-closed',
    actions: [
      {characterId: 'rex', pose: 'idle', expression: 'focus', fromX: 0.35, toX: 0.35, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'idle', expression: 'surprised', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'reveal',
    start: 1020,
    end: 1200,
    narration: 'A porta abriu sozinha.',
    emphasis: ['sozinha'],
    caption: 'A porta abriu sozinha',
    sfx: ['creak.mp3', 'sting.mp3'],
    camera: {type: 'shake', intensity: 9},
    stage: 'door-open',
    wipeAt: 1026,
    actions: [
      // Reveal: os dois saem da boca do vão. Em 0,35/0,92 eles tapavam
      // exatamente os olhos (z=0,82) e o payoff do beat sumia.
      {characterId: 'rex', pose: 'shock', expression: 'shocked', fromX: -0.94, toX: -0.94, facing: 1, depth: 0.7},
      {characterId: 'mia', pose: 'idle', expression: 'surprised', fromX: -0.35, toX: -0.35, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'gato',
    start: 1200,
    end: 1380,
    narration: 'Era um gato. Preto. Com cara de dono da rua.',
    emphasis: ['gato'],
    caption: 'Era um gato preto e mandão',
    sfx: ['meow.mp3'],
    camera: {type: 'push', from: 1.0, to: 1.16, targetX: 0.1},
    stage: 'door-open',
    actions: [
      {characterId: 'rex', pose: 'crouch', expression: 'surprised', fromX: -0.94, toX: -0.94, facing: 1, depth: 0.7},
      {characterId: 'sombra', pose: 'idle', expression: 'smirk', fromX: 0.55, toX: 0.55, facing: 1, depth: 0.5},
      {characterId: 'mia', pose: 'idle', expression: 'surprised', fromX: -0.35, toX: -0.35, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'padaria',
    start: 1380,
    end: 1560,
    narration: 'A rua sem mapa era o fundo da padaria. O gato mora lá.',
    emphasis: ['padaria'],
    caption: 'A rua era o fundo da padaria',
    sfx: ['pop.mp3'],
    camera: {type: 'pull', from: 1.14, to: 1.0, targetX: 0.0},
    stage: 'room',
    wipeAt: 1386,
    actions: [
      {characterId: 'rex', pose: 'celebrate', expression: 'happy', fromX: -0.6, toX: -0.6, facing: 1, depth: 0.7},
      {characterId: 'sombra', pose: 'idle', expression: 'happy', fromX: 0.1, toX: 0.1, facing: 1, depth: 0.5},
      {characterId: 'mia', pose: 'idle', expression: 'deadpan', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'eu-avisei',
    start: 1560,
    end: 1692,
    narration: 'A Mia: eu avisei.',
    emphasis: ['avisei'],
    caption: 'A Mia: eu avisei',
    sfx: [],
    camera: {type: 'static'},
    stage: 'room',
    actions: [
      {characterId: 'rex', pose: 'wave', expression: 'happy', fromX: -0.6, toX: -0.6, facing: 1, depth: 0.7},
      {characterId: 'sombra', pose: 'idle', expression: 'smirk', fromX: 0.1, toX: 0.1, facing: 1, depth: 0.5},
      {characterId: 'mia', pose: 'point', expression: 'smirk', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
  {
    id: 'cta',
    start: 1692,
    end: 1800,
    narration: 'Parte dois? Comenta aí.',
    emphasis: ['Parte dois'],
    caption: 'Parte 2? Comenta aí',
    sfx: ['pop.mp3'],
    camera: {type: 'punch', scale: 1.1, at: 1700},
    stage: 'room',
    title: 'PARTE 2?',
    actions: [
      {characterId: 'rex', pose: 'wave', expression: 'happy', fromX: -0.6, toX: -0.6, facing: 1, depth: 0.7},
      {characterId: 'sombra', pose: 'idle', expression: 'smirk', fromX: 0.1, toX: 0.1, facing: 1, depth: 0.5},
      {characterId: 'mia', pose: 'idle', expression: 'smirk', fromX: 0.92, toX: 0.92, facing: -1, depth: 0.4},
    ],
  },
];

/** Beat ativo em um frame da história da cidade (null fora do range). */
export function cidadeBeatAt(frame: number): Beat | null {
  return CIDADE_BEATS.find((b) => frame >= b.start && frame < b.end) ?? null;
}
