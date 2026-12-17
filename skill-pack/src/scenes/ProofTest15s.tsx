/**
 * ProofTest15s.tsx — "A Porta que Não Devia Abrir" (15 s, 450 frames).
 *
 * O golden path da skill: roteiro -> src/timing.ts -> cenários Sculta ->
 * Scene3D (stickmen + oclusão) -> legenda segura -> prova de vídeo.
 * A mecânica de desenho vive em StoryPlayer (compartilhada com as outras
 * histórias); aqui só se escolhe o beat map.
 */

import React from 'react';
import {StoryPlayer} from './StoryPlayer';
import {AudioTimeline} from '../components/AudioTimeline';
import {BEATS, beatAt} from '../timing';

export const ProofTest15s: React.FC = () => (
  <>
    <StoryPlayer beatFor={beatAt} />
    <AudioTimeline beats={BEATS} story="porta" />
  </>
);
