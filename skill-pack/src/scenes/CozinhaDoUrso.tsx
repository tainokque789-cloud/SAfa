/**
 * CozinhaDoUrso.tsx — "O URSO NA COZINHA" (70 s, 2100 frames).
 *
 * Horror estendido: mesma mecânica (StoryPlayer + AudioTimeline) e outro beat
 * map. Desenho e som saem da MESMA lista de beats — se a grade mudar, imagem e
 * áudio continuam presos um ao outro.
 */

import React from 'react';
import {StoryPlayer} from './StoryPlayer';
import {AudioTimeline} from '../components/AudioTimeline';
import {COZINHA_BEATS, cozinhaBeatAt} from '../stories/cozinha';

export const CozinhaDoUrso: React.FC = () => (
  <>
    <StoryPlayer beatFor={cozinhaBeatAt} particles={false} />
    <AudioTimeline beats={COZINHA_BEATS} story="cozinha" bed="audio/bed-horror.mp3" bedVolume={0.34} />
  </>
);
