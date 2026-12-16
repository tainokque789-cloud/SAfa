/**
 * CameraRig.tsx — câmera determinística (função pura de frame).
 *
 * Suporta: static, push, pull, pan, punch (zoom rápido), shake (reveal).
 * Todo o "ruído" é hash determinístico (tokens.hash01) — nunca Math.random.
 *
 * A câmera é aplicada ao PALCO INTEIRO (still 3D + stickmen) com a mesma
 * matriz, então 2D e 3D nunca se separam. O ponto de origem do zoom é
 * sempre um ponto do mundo convertido por `worldToFrame`, o que mantém a
 * linha do chão (z=0) estável durante push/pull.
 */

import React from 'react';
import type {CameraMove} from '../timing';
import {
  STAGE,
  WIDTH,
  clamp01,
  easeInOutCubic,
  hash01,
  pulse,
  worldToFrame,
  type SceneCalibration,
} from '../styles/tokens';

export interface CameraTransform {
  scale: number;
  tx: number;
  ty: number;
  originX: number;
  originY: number;
}

export function cameraFor(
  move: CameraMove,
  frame: number,
  beatStart: number,
  beatEnd: number,
  _cal: SceneCalibration,
  ppm: number = STAGE.ppm,
): CameraTransform {
  const p = clamp01((frame - beatStart) / Math.max(1, beatEnd - beatStart));
  const floorY = worldToFrame(0, 0, ppm).y;
  const base: CameraTransform = {scale: 1, tx: 0, ty: 0, originX: WIDTH / 2, originY: floorY};

  switch (move.type) {
    case 'static':
      return base;

    case 'push':
    case 'pull': {
      const targetX = move.targetX ?? 0;
      return {
        scale: move.from + (move.to - move.from) * easeInOutCubic(p),
        tx: 0,
        ty: 0,
        originX: worldToFrame(targetX, 0, ppm).x,
        originY: floorY,
      };
    }

    case 'pan': {
      const fromPx = worldToFrame(move.fromX, 0, ppm).x;
      const toPx = worldToFrame(move.toX, 0, ppm).x;
      const cur = fromPx + (toPx - fromPx) * easeInOutCubic(p);
      // Segue 60% do alvo: o personagem "entra" no quadro em vez de colar no centro.
      return {
        scale: move.scale ?? 1.12,
        tx: (WIDTH / 2 - cur) * 0.6,
        ty: 0,
        originX: WIDTH / 2,
        originY: floorY,
      };
    }

    case 'punch': {
      const spike = pulse(frame - move.at, 3, 7);
      return {...base, scale: 1 + (move.scale - 1) * spike};
    }

    case 'shake': {
      const decay = Math.exp(-(frame - beatStart) / 9);
      const amp = move.intensity * decay;
      return {
        ...base,
        tx: (hash01(frame * 3 + 1) - 0.5) * 2 * amp,
        ty: (hash01(frame * 5 + 2) - 0.5) * 2 * amp,
      };
    }

    default:
      return base;
  }
}

export interface CameraRigProps {
  move: CameraMove;
  frame: number;
  beatStart: number;
  beatEnd: number;
  calibration: SceneCalibration;
  ppm?: number;
  children: React.ReactNode;
}

/** Wrapper opcional — o Scene3D já aplica a câmera internamente. */
export const CameraRig: React.FC<CameraRigProps> = ({
  move,
  frame,
  beatStart,
  beatEnd,
  calibration,
  ppm = STAGE.ppm,
  children,
}) => {
  const cam = cameraFor(move, frame, beatStart, beatEnd, calibration, ppm);
  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        transform: `translate(${cam.tx}px, ${cam.ty}px) scale(${cam.scale})`,
        transformOrigin: `${cam.originX}px ${cam.originY}px`,
      }}
    >
      {children}
    </div>
  );
};
