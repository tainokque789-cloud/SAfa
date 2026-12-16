/**
 * Wipe.tsx — Transição de tela cheia (porta abrindo, troca de cena).
 * progress 0..1: 0 = fora (esquerda), 0.5 = cobertura total, 1 = fora (direita).
 */

import React from 'react';
import {COLORS, HEIGHT, WIDTH, clamp01, easeInOutCubic} from '../styles/tokens';

export interface WipeProps {
  progress: number;
  color?: string;
  edgeColor?: string;
}

export const Wipe: React.FC<WipeProps> = ({
  progress,
  color = COLORS.text,
  edgeColor = COLORS.accent,
}) => {
  const p = clamp01(progress);
  const eased = easeInOutCubic(p);
  const x = -100 + eased * 200; // % da largura
  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        overflow: 'hidden',
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          width: WIDTH,
          height: HEIGHT,
          backgroundColor: color,
          transform: `translateX(${x}%)`,
          borderRight: `10px solid ${edgeColor}`,
          boxShadow: '0 0 60px rgba(0,0,0,0.4)',
        }}
      />
    </div>
  );
};
