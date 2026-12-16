/**
 * FlowParticles.tsx — Partículas determinísticas (mulberry32, função do frame).
 * Subem/flutuam pelo frame; nunca usam Math.random.
 */

import React from 'react';
import {COLORS, HEIGHT, WIDTH, mulberry32} from '../styles/tokens';

export interface FlowParticlesProps {
  frame: number;
  count?: number;
  seed?: number;
  color?: string;
}

export const FlowParticles: React.FC<FlowParticlesProps> = ({
  frame,
  count = 42,
  seed = 1337,
  color = COLORS.accent2,
}) => {
  const particles: React.ReactNode[] = [];
  for (let i = 0; i < count; i++) {
    const rng = mulberry32(seed + i * 7919);
    const x0 = rng() * WIDTH;
    const y0 = rng() * HEIGHT;
    const speed = 0.4 + rng() * 1.4; // px por frame (subindo)
    const size = 3 + rng() * 7;
    const phase = rng() * Math.PI * 2;
    const drift = 14 + rng() * 26;

    const y = ((y0 - frame * speed) % HEIGHT + HEIGHT) % HEIGHT;
    const x = x0 + Math.sin(frame * 0.02 + phase) * drift;
    const twinkle = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(frame * 0.11 + phase * 3));

    particles.push(
      <circle
        key={i}
        cx={x}
        cy={y}
        r={size}
        fill={color}
        opacity={twinkle * 0.55}
      />,
    );
  }
  return (
    <svg
      width={WIDTH}
      height={HEIGHT}
      style={{position: 'absolute', inset: 0, pointerEvents: 'none'}}
      aria-hidden
    >
      {particles}
    </svg>
  );
};
