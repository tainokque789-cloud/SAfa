/**
 * cozinha.ts — beat map de "O URSO NA COZINHA" (70 s, 2100 frames @30fps).
 *
 * Horror estendido em 7 atos, escrito a partir do roteiro do usuário (07
 * blocos de tempo). O QUE MUDOU do roteiro: o personagem não é o Pooh da
 * Disney (design protegido) — é uma pelúcia âmbar original, o "Urso" (ver
 * src/components/Bear.tsx). A estrutura, o textos de tela e a narração seguem
 * o roteiro.
 *
 * REGRA DE OURO DA GRADE: cada beat é dimensionado pela LOCUÇÃO dele. Fala
 * maior que o beat = fala cortada (gate A2 do check-audio reprova). Por isso
 * os tempos aqui foram medidos depois de gerar a voz, não chutados.
 */

import {FPS} from '../styles/tokens';
import type {Beat} from '../timing';

export const COZINHA_DURATION_FRAMES = 70 * FPS; // 2100 frames = 70 s

export const COZINHA_BEATS: Beat[] = [
  {
    id: 'aviso',
    start: 0,
    end: 300,
    narration:
      'Se você ver o urso na sua cozinha no escuro, não corra. Fique imóvel e encoste o mel no chão.',
    emphasis: ['não corra', 'mel'],
    caption: 'Viu o urso na cozinha? Não corra',
    sfx: ['breath.mp3'],
    camera: {type: 'push', from: 1.0, to: 1.18, targetX: 0.55},
    stage: 'cozinha',
    title: 'NÃO SE MOVA',
    actions: [{characterId: 'urso', pose: 'idle', expression: 'deadpan', bear: {pose: 'stand', mood: 'dead'}, fromX: 0.55, toX: 0.55, facing: -1, depth: 0.5}],
  },
  {
    id: 'regra',
    start: 300,
    end: 590,
    narration:
      'Ele não corre atrás de quem foge. Ele segue o som da respiração. E odeia quando você tenta esconder o doce.',
    emphasis: ['respiração', 'doce'],
    caption: 'Ele segue o som da sua respiração',
    sfx: ['breath.mp3', 'riser.mp3'],
    camera: {type: 'pan', fromX: 0.6, toX: -0.5, scale: 1.12},
    stage: 'cozinha',
    actions: [{characterId: 'urso', pose: 'idle', expression: 'deadpan', bear: {pose: 'stand', mood: 'grin'}, fromX: 0.35, toX: -0.35, facing: -1, depth: 0.5}],
  },
  {
    id: 'passos',
    start: 590,
    end: 890,
    narration:
      'A primeira coisa que você vai notar é que não há passos. O chão de cerâmica não faz barulho, mesmo quando ele está a dois metros de você.',
    emphasis: ['não há passos'],
    caption: 'Não há passos. O chão não faz barulho',
    sfx: ['drop.mp3'],
    camera: {type: 'push', from: 1.05, to: 1.42, targetX: 0.0},
    stage: 'cozinha',
    title: 'ESCUTE',
    actions: [],
  },
  {
    id: 'pote-vazio',
    start: 890,
    end: 1220,
    narration:
      'Se o pote estiver vazio, o sorriso dele não muda. Só a cabeça vira devagar na sua direção, como se estivesse escutando o seu pulso.',
    emphasis: ['pote vazio', 'pulso'],
    caption: 'Pote vazio? O sorriso não muda',
    sfx: ['clink.mp3'],
    camera: {type: 'push', from: 1.08, to: 1.45, targetX: -0.05},
    stage: 'cozinha',
    title: 'POTE VAZIO',
    // close-up declarado: em 1,55× o urso é cortado de propósito (crop)
    actions: [
      {characterId: 'urso', pose: 'idle', expression: 'deadpan', bear: {pose: 'stand', mood: 'grin'}, fromX: 0.62, toX: 0.62, facing: -1, depth: 0.5, crop: true},
    ],
  },
  {
    id: 'nao-olhe',
    start: 1220,
    end: 1510,
    narration:
      'Não olhe nos olhos dele quando ele abaixar. Se você desviar o olhar antes da hora, ele sabe que você está com medo.',
    emphasis: ['não olhe', 'medo'],
    caption: 'Não olhe nos olhos quando ele abaixar',
    sfx: ['riser.mp3'],
    camera: {type: 'shake', intensity: 7},
    stage: 'cozinha',
    title: 'NÃO OLHE',
    actions: [{characterId: 'urso', pose: 'idle', expression: 'deadpan', bear: {pose: 'crouch', mood: 'stare'}, fromX: 0.45, toX: 0.45, facing: -1, depth: 0.5}],
  },
  {
    id: 'fareja',
    start: 1510,
    end: 1790,
    narration:
      'Ele vai farejar a tampa devagar. Se a sua mão tremer e o vidro bater, o clima muda na mesma hora.',
    emphasis: ['farejar', 'bater'],
    caption: 'Ele vai farejar a tampa devagar',
    sfx: ['sniff.mp3', 'clink.mp3'],
    camera: {type: 'push', from: 1.15, to: 1.52, targetX: 0.0},
    stage: 'cozinha',
    actions: [
      {characterId: 'urso', pose: 'idle', expression: 'deadpan', bear: {pose: 'reach', mood: 'sniff'}, fromX: 0.6, toX: 0.6, facing: -1, depth: 0.5, crop: true},
    ],
  },
  {
    id: 'fim',
    start: 1790,
    end: 2100,
    narration:
      'Deixe ele levar o pote e não pisque até ouvir a porta bater. Se você ver o urso na sua cozinha, não corra.',
    emphasis: ['não pisque', 'porta bater'],
    caption: 'Não pisque até ouvir a porta bater',
    sfx: ['slam.mp3'],
    camera: {type: 'push', from: 1.0, to: 1.22, targetX: 0.62},
    stage: 'cozinha',
    title: 'NÃO CORRA',
    actions: [{characterId: 'urso', pose: 'idle', expression: 'deadpan', bear: {pose: 'lift', mood: 'dead'}, fromX: 0.62, toX: 0.62, facing: -1, depth: 0.5}],
  },
];

export function cozinhaBeatAt(frame: number): Beat | null {
  for (const beat of COZINHA_BEATS) {
    if (frame >= beat.start && frame < beat.end) return beat;
  }
  return null;
}
