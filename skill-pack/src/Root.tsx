import React from 'react';
import {Composition} from 'remotion';
import {ProofTest15s} from './scenes/ProofTest15s';
import {DURATION_FRAMES} from './timing';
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
    </>
  );
};
