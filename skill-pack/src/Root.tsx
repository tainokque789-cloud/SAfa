import React from 'react';
import {Composition} from 'remotion';
import {ProofTest15s} from './scenes/ProofTest15s';
import {NaMinhaCidade} from './scenes/NaMinhaCidade';
import {CozinhaDoUrso} from './scenes/CozinhaDoUrso';
import {DURATION_FRAMES} from './timing';
import {CIDADE_DURATION_FRAMES} from './stories/cidade';
import {COZINHA_DURATION_FRAMES} from './stories/cozinha';
import {FPS, HEIGHT, WIDTH} from './styles/tokens';

export const Root: React.FC = () => {
  return (
    <>
      <Composition
        id="ProofTest15s"
        component={ProofTest15s}
        durationInFrames={DURATION_FRAMES}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />
      <Composition
        id="NaMinhaCidade"
        component={NaMinhaCidade}
        durationInFrames={CIDADE_DURATION_FRAMES}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />
      <Composition
        id="CozinhaDoUrso"
        component={CozinhaDoUrso}
        durationInFrames={COZINHA_DURATION_FRAMES}
        fps={FPS}
        width={WIDTH}
        height={HEIGHT}
      />
    </>
  );
};
