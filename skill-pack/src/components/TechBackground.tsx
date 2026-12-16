/**
 * TechBackground.tsx — Fundo gradiente + grid + vinheta (base do palco 3D).
 * O grid desliza 0.2px/frame (determinístico) p/ dar vida sem custo.
 */

import React from 'react';
import {COLORS, HEIGHT, WIDTH} from '../styles/tokens';

export const TechBackground: React.FC<{frame: number}> = ({frame}) => {
  const gridOffset = (frame * 0.2) % 72;
  return (
    <div style={{position: 'absolute', inset: 0, overflow: 'hidden'}}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: `linear-gradient(180deg, ${COLORS.bgTop} 0%, ${COLORS.bgMid} 52%, ${COLORS.bgBottom} 100%)`,
        }}
      />
      <div
        style={{
          position: 'absolute',
          inset: -72,
          backgroundImage: `linear-gradient(${COLORS.grid} 2px, transparent 2px), linear-gradient(90deg, ${COLORS.grid} 2px, transparent 2px)`,
          backgroundSize: '72px 72px',
          backgroundPosition: `${gridOffset}px ${gridOffset}px`,
        }}
      />
      {/* brilho central atrás do palco */}
      <div
        style={{
          position: 'absolute',
          left: '50%',
          top: '58%',
          width: 1100,
          height: 1100,
          transform: 'translate(-50%, -50%)',
          background: `radial-gradient(circle, ${COLORS.gridStrong} 0%, transparent 62%)`,
        }}
      />
      {/* vinheta */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: `radial-gradient(ellipse at 50% 45%, transparent 55%, rgba(0,0,0,0.5) 100%)`,
        }}
      />
      <div style={{width: WIDTH, height: HEIGHT}} />
    </div>
  );
};
