/**
 * NaMinhaCidade.tsx — "Na Minha Cidade Tem Uma Rua Que Não Existe" (60 s).
 *
 * 1800 frames @30fps. Mesma mecânica do golden path (StoryPlayer), outro beat
 * map (`src/stories/cidade.ts`): gancho → aviso → travessia → porta sem número
 * → reveal → virada cômica (era o gato) → "eu avisei" → CTA.
 */

import React from 'react';
import {StoryPlayer} from './StoryPlayer';
import {AudioTimeline} from '../components/AudioTimeline';
import {CIDADE_BEATS, cidadeBeatAt} from '../stories/cidade';

/**
 * Desenho (StoryPlayer) + mixagem (AudioTimeline) da MESMA lista de beats:
 * se o beat map mudar de duração, imagem e som continuam amarrados.
 */
export const NaMinhaCidade: React.FC = () => (
  <>
    <StoryPlayer beatFor={cidadeBeatAt} />
    <AudioTimeline beats={CIDADE_BEATS} story="cidade" />
  </>
);
