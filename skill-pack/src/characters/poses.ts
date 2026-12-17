/**
 * poses.ts — grandezas de pose em UNIDADES DO VIEWBOX (200x340).
 *
 * Fica fora do componente de propósito: o render (Stickman.tsx) e a prova de
 * pixel (scripts/check-stills.mjs) precisam do MESMO número. Quando o pulo do
 * `shock` estava só dentro do componente, o verificador acusava "pé flutuando"
 * num frame em que o personagem estava pulando de propósito — ou seja, duas
 * fontes de verdade iam divergir na primeira mudança de arte.
 */

import {clamp01} from '../styles/tokens';
import type {PoseName} from '../timing';

/** Altura máxima do pulo da pose `shock` (unidades do viewBox). */
export const SHOCK_JUMP_UNITS = 20;

/**
 * Quanto o corpo sobe em relação ao chão nesta pose.
 * 0 = pé plantado (idle, walk, point, celebrate, wave, crouch).
 */
export function poseLiftUnits(pose: PoseName, poseT: number): number {
  if (pose === 'shock') return Math.sin(Math.PI * clamp01(poseT)) * SHOCK_JUMP_UNITS;
  return 0;
}
