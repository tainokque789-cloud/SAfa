/**
 * Stickman.tsx — Stickman estilizado paramétrico (SVG, determinístico).
 *
 * Toda a identidade visual vem de CharacterConfig (src/characters/cast.ts):
 * paleta, cabelo, roupa, acessório e proporções. O componente só articula
 * (poses) e expressa (expression sheet) — NUNCA muda a identidade.
 *
 * Determinismo: a pose é função pura de (frame, poseT). Sem Math.random.
 */

import React from 'react';
import type {CharacterConfig} from '../characters/cast';
import type {ExpressionName, PoseName} from '../timing';
import {clamp01} from '../styles/tokens';

export interface StickmanProps {
  config: CharacterConfig;
  pose: PoseName;
  expression: ExpressionName;
  /** Frame global (ciclo de caminhada, respiração, aceno). */
  frame: number;
  /** Progresso 0..1 dentro do beat atual (arcos de pulo etc.). */
  poseT: number;
  facing?: 1 | -1;
  /** Altura em px na tela. */
  heightPx: number;
}

// ---------------------------------------------------------------------------
// Geometria do esqueleto (FK 2D, viewBox 200x340, pés em y=340, olha p/ +x)
// ---------------------------------------------------------------------------

interface Pt {
  x: number;
  y: number;
}

interface Skeleton {
  hip: Pt;
  shoulder: Pt;
  head: Pt;
  kneeL: Pt;
  footL: Pt;
  kneeR: Pt;
  footR: Pt;
  elbowL: Pt;
  handL: Pt;
  elbowR: Pt;
  handR: Pt;
  footAngleL: number;
  footAngleR: number;
}

const GROUND_Y = 340;
const CX = 100; // eixo vertical do personagem

function limb(
  from: Pt,
  len1: number,
  ang1: number,
  len2: number,
  ang2: number,
): {mid: Pt; end: Pt} {
  const mid: Pt = {
    x: from.x + len1 * Math.sin(ang1),
    y: from.y + len1 * Math.cos(ang1),
  };
  const end: Pt = {
    x: mid.x + len2 * Math.sin(ang1 + ang2),
    y: mid.y + len2 * Math.cos(ang1 + ang2),
  };
  return {mid, end};
}

function computeSkeleton(
  cfg: CharacterConfig,
  pose: PoseName,
  frame: number,
  poseT: number,
): Skeleton {
  const p = cfg.proportions;
  const legLen = p.thigh + p.shin;

  // Parâmetros da pose (ângulos em radianos, 0 = p/ baixo, + = p/ frente)
  let legSwing = 0;
  let kneeBend = 0.25;
  let armSwing = 0;
  let elbowBend = 0.35;
  let lean = 0;
  let bob = 0;
  let armRaiseL = 0;
  let armRaiseR = 0;
  let jump = 0;

  const walkPhase = (frame / 22) % 1; // ciclo de 22 frames
  const w = walkPhase * Math.PI * 2;

  switch (pose) {
    case 'walk':
      legSwing = 0.55;
      kneeBend = 0.9;
      armSwing = 0.45;
      elbowBend = 0.6;
      lean = 0.08;
      bob = Math.abs(Math.cos(w)) * 4;
      break;
    case 'run':
      legSwing = 0.95;
      kneeBend = 1.5;
      armSwing = 0.8;
      elbowBend = 1.1;
      lean = 0.28;
      bob = Math.abs(Math.cos(w)) * 7;
      break;
    case 'point':
      armRaiseR = Math.PI / 2 - 0.15; // braço direito horizontal p/ frente
      lean = 0.12;
      bob = Math.sin((frame / 90) * Math.PI * 2) * 1.5;
      break;
    case 'shock':
      armRaiseL = Math.PI + 0.35; // braços p/ cima
      armRaiseR = Math.PI - 0.35;
      jump = Math.sin(Math.PI * clamp01(poseT)) * 20;
      lean = -0.1;
      break;
    case 'celebrate':
      armRaiseL = Math.PI + 0.55;
      armRaiseR = Math.PI - 0.55;
      bob = Math.abs(Math.sin((frame / 14) * Math.PI)) * 7;
      break;
    case 'wave':
      armRaiseR = Math.PI - 0.25;
      bob = Math.sin((frame / 90) * Math.PI * 2) * 1.5;
      break;
    case 'crouch':
      lean = 0.35;
      kneeBend = 1.3;
      bob = 0;
      break;
    case 'idle':
    default:
      bob = Math.sin((frame / 90) * Math.PI * 2) * 1.6; // respiração
      armSwing = 0.05;
      break;
  }

  const hip: Pt = {x: CX, y: GROUND_Y - legLen + bob - jump};
  const shoulder: Pt = {
    x: CX + Math.sin(lean) * p.torso,
    y: hip.y - Math.cos(lean) * p.torso,
  };
  const head: Pt = {
    x: shoulder.x + Math.sin(lean) * (p.headR + 8),
    y: shoulder.y - Math.cos(lean) * (p.headR + 8),
  };

  // Pernas (fase oposta)
  const a1L = legSwing * Math.sin(w);
  const a1R = legSwing * Math.sin(w + Math.PI);
  const a2L = kneeBend * Math.max(0, -Math.sin(w + 0.6)) + 0.08;
  const a2R = kneeBend * Math.max(0, -Math.sin(w + Math.PI + 0.6)) + 0.08;
  const legL = limb(hip, p.thigh, a1L, p.shin, -a2L);
  const legR = limb(hip, p.thigh, a1R, p.shin, -a2R);

  // Braços (opostos às pernas; raise sobrepõe)
  const b1L = -armSwing * Math.sin(w) + armRaiseL;
  const b1R = -armSwing * Math.sin(w + Math.PI) + armRaiseR;
  let b2L = -(elbowBend + 0.25);
  let b2R = -(elbowBend + 0.25);
  if (pose === 'wave') {
    b2R = -0.4 + Math.sin((frame / 9) * Math.PI * 2) * 0.55; // aceno
  }
  if (pose === 'point') {
    b2R = -0.05; // dedo apontando
  }
  const armL = limb(shoulder, p.upperArm, b1L, p.forearm, b2L);
  const armR = limb(shoulder, p.upperArm, b1R, p.forearm, b2R);

  return {
    hip,
    shoulder,
    head,
    kneeL: legL.mid,
    footL: legL.end,
    kneeR: legR.mid,
    footR: legR.end,
    elbowL: armL.mid,
    handL: armL.end,
    elbowR: armR.mid,
    handR: armR.end,
    footAngleL: a1L - a2L,
    footAngleR: a1R - a2R,
  };
}

// ---------------------------------------------------------------------------
// Rosto (expression sheet)
// ---------------------------------------------------------------------------

function Face({
  head,
  r,
  expression,
  skin,
}: {
  head: Pt;
  r: number;
  expression: ExpressionName;
  skin: string;
}): React.ReactElement {
  const eyeY = head.y - 2;
  const eyeDX = r * 0.38;
  const mouthY = head.y + r * 0.52;
  const ink = '#1a1a22';

  const eyes = (): React.ReactNode => {
    switch (expression) {
      case 'surprised':
      case 'shocked': {
        const er = expression === 'shocked' ? r * 0.26 : r * 0.22;
        return (
          <>
            <circle cx={head.x - eyeDX} cy={eyeY} r={er} fill="#fff" stroke={ink} strokeWidth={2} />
            <circle cx={head.x + eyeDX} cy={eyeY} r={er} fill="#fff" stroke={ink} strokeWidth={2} />
            <circle cx={head.x - eyeDX} cy={eyeY + 1} r={er * 0.42} fill={ink} />
            <circle cx={head.x + eyeDX} cy={eyeY + 1} r={er * 0.42} fill={ink} />
          </>
        );
      }
      case 'happy':
        return (
          <>
            <path d={`M ${head.x - eyeDX - 5} ${eyeY} Q ${head.x - eyeDX} ${eyeY - 6} ${head.x - eyeDX + 5} ${eyeY}`} stroke={ink} strokeWidth={3} fill="none" strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX - 5} ${eyeY} Q ${head.x + eyeDX} ${eyeY - 6} ${head.x + eyeDX + 5} ${eyeY}`} stroke={ink} strokeWidth={3} fill="none" strokeLinecap="round" />
          </>
        );
      case 'sleepy':
        return (
          <>
            <path d={`M ${head.x - eyeDX - 5} ${eyeY} Q ${head.x - eyeDX} ${eyeY + 4} ${head.x - eyeDX + 5} ${eyeY}`} stroke={ink} strokeWidth={3} fill="none" strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX - 5} ${eyeY} Q ${head.x + eyeDX} ${eyeY + 4} ${head.x + eyeDX + 5} ${eyeY}`} stroke={ink} strokeWidth={3} fill="none" strokeLinecap="round" />
          </>
        );
      case 'angry':
      case 'focus':
        return (
          <>
            <path d={`M ${head.x - eyeDX - 5} ${eyeY + 1} L ${head.x - eyeDX + 5} ${eyeY + 1}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX - 5} ${eyeY + 1} L ${head.x + eyeDX + 5} ${eyeY + 1}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
          </>
        );
      default:
        return (
          <>
            <circle cx={head.x - eyeDX} cy={eyeY} r={3.2} fill={ink} />
            <circle cx={head.x + eyeDX} cy={eyeY} r={3.2} fill={ink} />
          </>
        );
    }
  };

  const brows = (): React.ReactNode => {
    const by = head.y - r * 0.42;
    const wdt = 7;
    switch (expression) {
      case 'angry':
        return (
          <>
            <path d={`M ${head.x - eyeDX - wdt} ${by - 4} L ${head.x - eyeDX + wdt} ${by + 2}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX + wdt} ${by - 4} L ${head.x + eyeDX - wdt} ${by + 2}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
          </>
        );
      case 'sad':
        return (
          <>
            <path d={`M ${head.x - eyeDX - wdt} ${by + 2} L ${head.x - eyeDX + wdt} ${by - 4}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX + wdt} ${by + 2} L ${head.x + eyeDX - wdt} ${by - 4}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
          </>
        );
      case 'surprised':
      case 'shocked':
        return (
          <>
            <path d={`M ${head.x - eyeDX - wdt} ${by - 5} L ${head.x - eyeDX + wdt} ${by - 5}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX - wdt} ${by - 5} L ${head.x + eyeDX + wdt} ${by - 5}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
          </>
        );
      case 'focus':
        return (
          <>
            <path d={`M ${head.x - eyeDX - wdt} ${by - 1} L ${head.x - eyeDX + wdt} ${by + 2}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX + wdt} ${by - 1} L ${head.x + eyeDX - wdt} ${by + 2}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
          </>
        );
      case 'smirk':
        return (
          <>
            <path d={`M ${head.x - eyeDX - wdt} ${by - 3} L ${head.x - eyeDX + wdt} ${by - 3}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX - wdt} ${by - 6} L ${head.x + eyeDX + wdt} ${by - 6}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
          </>
        );
      default:
        return (
          <>
            <path d={`M ${head.x - eyeDX - wdt} ${by} L ${head.x - eyeDX + wdt} ${by}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
            <path d={`M ${head.x + eyeDX - wdt} ${by} L ${head.x + eyeDX + wdt} ${by}`} stroke={ink} strokeWidth={3.5} strokeLinecap="round" />
          </>
        );
    }
  };

  const mouth = (): React.ReactNode => {
    const mw = r * 0.42;
    switch (expression) {
      case 'surprised':
        return <ellipse cx={head.x} cy={mouthY} rx={mw * 0.55} ry={mw * 0.7} fill={ink} />;
      case 'shocked':
        return <ellipse cx={head.x} cy={mouthY} rx={mw * 0.7} ry={mw * 0.95} fill={ink} />;
      case 'happy':
        return (
          <path
            d={`M ${head.x - mw} ${mouthY - 2} Q ${head.x} ${mouthY + mw} ${head.x + mw} ${mouthY - 2} Z`}
            fill={ink}
          />
        );
      case 'smirk':
        return (
          <path
            d={`M ${head.x - mw} ${mouthY + 2} Q ${head.x + mw * 0.4} ${mouthY + 5} ${head.x + mw} ${mouthY - 3}`}
            stroke={ink}
            strokeWidth={3.5}
            fill="none"
            strokeLinecap="round"
          />
        );
      case 'angry':
      case 'sad':
        return (
          <path
            d={`M ${head.x - mw} ${mouthY + 5} Q ${head.x} ${mouthY - 2} ${head.x + mw} ${mouthY + 5}`}
            stroke={ink}
            strokeWidth={3.5}
            fill="none"
            strokeLinecap="round"
          />
        );
      case 'sleepy':
        return <ellipse cx={head.x} cy={mouthY} rx={mw * 0.4} ry={mw * 0.5} fill={ink} />;
      default:
        return (
          <path
            d={`M ${head.x - mw} ${mouthY} L ${head.x + mw} ${mouthY}`}
            stroke={ink}
            strokeWidth={3.5}
            strokeLinecap="round"
          />
        );
    }
  };

  void skin;
  return (
    <g>
      {brows()}
      {eyes()}
      {mouth()}
    </g>
  );
}

// ---------------------------------------------------------------------------
// Cabelo (estilos fixos por personagem)
// ---------------------------------------------------------------------------

function Hair({
  head,
  r,
  style,
  color,
}: {
  head: Pt;
  r: number;
  style: CharacterConfig['hair'];
  color: string;
}): React.ReactElement | null {
  const top = head.y - r;
  switch (style) {
    case 'mohawk': {
      const pts: string[] = [];
      const n = 7;
      for (let i = 0; i <= n; i++) {
        const x = head.x - r * 0.75 + (i / n) * r * 1.5;
        const y = top - (i % 2 === 0 ? r * 0.85 : r * 0.35);
        pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
      }
      return (
        <polygon
          points={`${head.x - r * 0.75},${top + 4} ${pts.join(' ')} ${head.x + r * 0.75},${top + 4}`}
          fill={color}
        />
      );
    }
    case 'spiky': {
      const pts: string[] = [];
      const n = 9;
      for (let i = 0; i <= n; i++) {
        const ang = Math.PI * (1 + i / n); // topo da cabeça
        const rr = r * (i % 2 === 0 ? 1.28 : 1.05);
        pts.push(`${(head.x + Math.cos(ang) * rr).toFixed(1)},${(head.y + Math.sin(ang) * rr).toFixed(1)}`);
      }
      return <polygon points={pts.join(' ')} fill={color} />;
    }
    case 'bun':
      return (
        <g>
          <path d={`M ${head.x - r} ${head.y} A ${r} ${r} 0 0 1 ${head.x + r} ${head.y} L ${head.x + r} ${head.y - r * 0.25} A ${r} ${r} 0 0 0 ${head.x - r} ${head.y - r * 0.25} Z`} fill={color} />
          <circle cx={head.x} cy={top - r * 0.35} r={r * 0.42} fill={color} />
        </g>
      );
    case 'long':
      return (
        <path
          d={`M ${head.x - r} ${head.y + r * 0.9} L ${head.x - r} ${head.y} A ${r} ${r} 0 0 1 ${head.x + r} ${head.y} L ${head.x + r} ${head.y + r * 0.9} Q ${head.x} ${head.y + r * 1.25} ${head.x - r} ${head.y + r * 0.9} Z`}
          fill={color}
        />
      );
    case 'ponytail':
      return (
        <g>
          <path d={`M ${head.x - r} ${head.y} A ${r} ${r} 0 0 1 ${head.x + r} ${head.y} L ${head.x + r} ${head.y - r * 0.3} A ${r} ${r} 0 0 0 ${head.x - r} ${head.y - r * 0.3} Z`} fill={color} />
          <path d={`M ${head.x - r * 0.9} ${head.y - r * 0.4} Q ${head.x - r * 1.5} ${head.y + r * 0.6} ${head.x - r * 1.15} ${head.y + r * 1.5} Q ${head.x - r * 0.7} ${head.y + r * 0.8} ${head.x - r * 0.55} ${head.y - r * 0.2} Z`} fill={color} />
        </g>
      );
    case 'cap':
      return (
        <g>
          <path d={`M ${head.x - r * 1.05} ${head.y - r * 0.15} A ${r * 1.05} ${r * 1.05} 0 0 1 ${head.x + r * 1.05} ${head.y - r * 0.15} Z`} fill={color} />
          <rect x={head.x + r * 0.55} y={head.y - r * 0.32} width={r * 0.95} height={r * 0.28} rx={r * 0.14} fill={color} />
        </g>
      );
    case 'curly': {
      const bumps: React.ReactNode[] = [];
      for (let i = 0; i < 6; i++) {
        const ang = Math.PI * (1.05 + (i / 5) * 0.9);
        bumps.push(
          <circle
            key={i}
            cx={head.x + Math.cos(ang) * r * 0.95}
            cy={head.y + Math.sin(ang) * r * 0.95}
            r={r * 0.34}
            fill={color}
          />,
        );
      }
      return <g>{bumps}</g>;
    }
    case 'bald':
    default:
      return null;
  }
}

// ---------------------------------------------------------------------------
// Roupa / acessórios
// ---------------------------------------------------------------------------

function shade(hex: string, factor: number): string {
  const n = parseInt(hex.slice(1), 16);
  const r = Math.min(255, Math.max(0, Math.round(((n >> 16) & 255) * factor)));
  const g = Math.min(255, Math.max(0, Math.round(((n >> 8) & 255) * factor)));
  const b = Math.min(255, Math.max(0, Math.round((n & 255) * factor)));
  return `#${((r << 16) | (g << 8) | b).toString(16).padStart(6, '0')}`;
}

function OutfitDetails({
  cfg,
  sk,
}: {
  cfg: CharacterConfig;
  sk: Skeleton;
}): React.ReactElement | null {
  const {top, accent} = cfg.palette;
  const midY = (sk.shoulder.y + sk.hip.y) / 2;
  switch (cfg.outfit) {
    case 'hoodie':
      return (
        <g>
          <path d={`M ${sk.shoulder.x - 14} ${sk.shoulder.y - 4} Q ${sk.shoulder.x} ${sk.shoulder.y - 18} ${sk.shoulder.x + 14} ${sk.shoulder.y - 4}`} stroke={shade(top, 0.8)} strokeWidth={10} fill="none" strokeLinecap="round" />
          <rect x={sk.shoulder.x - 16} y={midY + 6} width={32} height={22} rx={8} fill={shade(top, 0.85)} />
          <path d={`M ${sk.shoulder.x - 6} ${sk.shoulder.y + 6} L ${sk.shoulder.x - 8} ${sk.shoulder.y + 20}`} stroke={accent} strokeWidth={3} strokeLinecap="round" />
          <path d={`M ${sk.shoulder.x + 6} ${sk.shoulder.y + 6} L ${sk.shoulder.x + 8} ${sk.shoulder.y + 20}`} stroke={accent} strokeWidth={3} strokeLinecap="round" />
        </g>
      );
    case 'jacket':
      return (
        <g>
          <path d={`M ${sk.shoulder.x} ${sk.shoulder.y + 2} L ${sk.shoulder.x} ${sk.hip.y - 4}`} stroke={shade(top, 0.75)} strokeWidth={4} strokeLinecap="round" />
          <path d={`M ${sk.shoulder.x - 12} ${sk.shoulder.y + 2} L ${sk.shoulder.x} ${sk.shoulder.y + 16} L ${sk.shoulder.x + 12} ${sk.shoulder.y + 2}`} stroke={shade(top, 0.8)} strokeWidth={5} fill="none" strokeLinecap="round" />
        </g>
      );
    case 'suit':
      return (
        <g>
          <path d={`M ${sk.shoulder.x} ${sk.shoulder.y + 4} L ${sk.shoulder.x - 5} ${sk.shoulder.y + 22} L ${sk.shoulder.x} ${sk.shoulder.y + 30} L ${sk.shoulder.x + 5} ${sk.shoulder.y + 22} Z`} fill={accent} />
          <path d={`M ${sk.shoulder.x - 13} ${sk.shoulder.y + 2} L ${sk.shoulder.x} ${sk.shoulder.y + 18} L ${sk.shoulder.x + 13} ${sk.shoulder.y + 2}`} stroke={shade(top, 0.8)} strokeWidth={5} fill="none" strokeLinecap="round" />
        </g>
      );
    case 'tee':
    default:
      return null;
  }
}

function AccessoryLayer({
  cfg,
  sk,
}: {
  cfg: CharacterConfig;
  sk: Skeleton;
}): React.ReactElement | null {
  const {accent} = cfg.palette;
  const {head, shoulder} = sk;
  const r = cfg.proportions.headR;
  switch (cfg.accessory) {
    case 'headphones':
      return (
        <g>
          <path d={`M ${head.x - r} ${head.y} A ${r} ${r} 0 0 1 ${head.x + r} ${head.y}`} stroke={accent} strokeWidth={7} fill="none" strokeLinecap="round" />
          <rect x={head.x - r - 5} y={head.y - 6} width={12} height={22} rx={6} fill={accent} />
          <rect x={head.x + r - 7} y={head.y - 6} width={12} height={22} rx={6} fill={accent} />
        </g>
      );
    case 'backpack':
      return (
        <rect
          x={shoulder.x - 34}
          y={shoulder.y - 2}
          width={26}
          height={52}
          rx={10}
          fill={accent}
          stroke={shade(accent, 0.7)}
          strokeWidth={3}
        />
      );
    case 'glasses':
      return (
        <g stroke="#1a1a22" strokeWidth={3.5} fill="rgba(255,255,255,0.18)">
          <rect x={head.x - r * 0.62} y={head.y - r * 0.32} width={r * 0.52} height={r * 0.42} rx={5} />
          <rect x={head.x + r * 0.1} y={head.y - r * 0.32} width={r * 0.52} height={r * 0.42} rx={5} />
          <path d={`M ${head.x - r * 0.1} ${head.y - r * 0.15} L ${head.x + r * 0.1} ${head.y - r * 0.15}`} fill="none" />
        </g>
      );
    case 'scarf':
      return (
        <g>
          <rect x={shoulder.x - 15} y={shoulder.y - 8} width={30} height={12} rx={6} fill={accent} />
          <path d={`M ${shoulder.x + 8} ${shoulder.y + 2} L ${shoulder.x + 12} ${shoulder.y + 30}`} stroke={accent} strokeWidth={9} strokeLinecap="round" />
        </g>
      );
    case 'none':
    default:
      return null;
  }
}

// ---------------------------------------------------------------------------
// Componente principal
// ---------------------------------------------------------------------------

export const Stickman: React.FC<StickmanProps> = ({
  config,
  pose,
  expression,
  frame,
  poseT,
  facing = 1,
  heightPx,
}) => {
  const sk = computeSkeleton(config, pose, frame, poseT);
  const p = config.proportions;
  const pal = config.palette;
  const limbW = p.limbW;
  const torsoW = limbW + 9;

  const line = (
    a: Pt,
    b: Pt,
    color: string,
    width: number,
    key: string,
  ): React.ReactElement => (
    <line
      key={key}
      x1={a.x}
      y1={a.y}
      x2={b.x}
      y2={b.y}
      stroke={color}
      strokeWidth={width}
      strokeLinecap="round"
    />
  );

  const shoe = (foot: Pt, ang: number, key: string): React.ReactElement => (
    <g key={key} transform={`translate(${foot.x} ${foot.y}) rotate(${(ang * 180) / Math.PI})`}>
      <rect x={-4} y={-6} width={30} height={13} rx={6.5} fill={pal.shoes} stroke={shade(pal.shoes, 0.65)} strokeWidth={2.5} />
    </g>
  );

  const aspect = 200 / 340;
  const widthPx = heightPx * aspect;

  return (
    <div
      style={{
        width: widthPx,
        height: heightPx,
        transform: `scaleX(${facing})`,
        transformOrigin: '50% 100%',
      }}
    >
      <svg viewBox="0 0 200 340" width={widthPx} height={heightPx} aria-label={config.name}>
        {/* sombra de contato (elipse no chão) */}
        <ellipse cx={CX} cy={GROUND_Y + 4} rx={42} ry={9} fill="rgba(0,0,0,0.35)" />

        {/* mochila atrás do tronco */}
        <AccessoryLayer cfg={config} sk={sk} />

        {/* perna de trás (mais escura = profundidade) */}
        {line(sk.hip, sk.kneeR, shade(pal.bottom, 0.7), limbW + 3, 'legR-o')}
        {line(sk.kneeR, sk.footR, shade(pal.bottom, 0.7), limbW + 3, 'shinR-o')}
        {shoe(sk.footR, sk.footAngleR, 'shoeR')}

        {/* braço de trás */}
        {line(sk.shoulder, sk.elbowR, shade(pal.top, 0.72), limbW + 3, 'armR-o')}
        {line(sk.elbowR, sk.handR, shade(pal.top, 0.72), limbW + 3, 'foreR-o')}
        <circle cx={sk.handR.x} cy={sk.handR.y} r={limbW * 0.52} fill={pal.skin} />

        {/* tronco (contorno + cor) */}
        {line(sk.shoulder, sk.hip, shade(pal.top, 0.55), torsoW + 4, 'torso-o')}
        {line(sk.shoulder, sk.hip, pal.top, torsoW, 'torso')}

        {/* perna da frente */}
        {line(sk.hip, sk.kneeL, pal.bottom, limbW, 'legL')}
        {line(sk.kneeL, sk.footL, pal.bottom, limbW, 'shinL')}
        {shoe(sk.footL, sk.footAngleL, 'shoeL')}

        {/* braço da frente */}
        {line(sk.shoulder, sk.elbowL, pal.top, limbW, 'armL')}
        {line(sk.elbowL, sk.handL, pal.top, limbW, 'foreL')}
        <circle cx={sk.handL.x} cy={sk.handL.y} r={limbW * 0.52} fill={pal.skin} />

        {/* detalhes da roupa */}
        <OutfitDetails cfg={config} sk={sk} />

        {/* cabeça */}
        <circle cx={sk.head.x} cy={sk.head.y} r={p.headR} fill={pal.skin} stroke={shade(pal.skin, 0.7)} strokeWidth={3} />
        <Hair head={sk.head} r={p.headR} style={config.hair} color={pal.hair} />
        <Face head={sk.head} r={p.headR} expression={expression} skin={pal.skin} />
      </svg>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Gato (reveal da punchline) — silhueta simples, determinística
// ---------------------------------------------------------------------------

export interface CatProps {
  frame: number;
  heightPx: number;
  color?: string;
  eyeColor?: string;
  facing?: 1 | -1;
}

export const Cat: React.FC<CatProps> = ({
  frame,
  heightPx,
  color = '#23232b',
  eyeColor = '#ffd23f',
  facing = 1,
}) => {
  const wag = Math.sin((frame / 16) * Math.PI * 2) * 10;
  const blink = frame % 90 < 4 ? 0.15 : 1; // pisca a cada ~3s
  const widthPx = heightPx * 1.35;
  return (
    <div
      style={{
        width: widthPx,
        height: heightPx,
        transform: `scaleX(${facing})`,
        transformOrigin: '50% 100%',
      }}
    >
      <svg viewBox="0 0 270 200" width={widthPx} height={heightPx} aria-label="gato">
        <ellipse cx={135} cy={192} rx={80} ry={10} fill="rgba(0,0,0,0.35)" />
        {/* rabo */}
        <path
          d={`M 60 150 Q ${20} ${120 + wag} 30 ${70 + wag}`}
          stroke={color}
          strokeWidth={16}
          fill="none"
          strokeLinecap="round"
        />
        {/* corpo */}
        <ellipse cx={135} cy={140} rx={78} ry={42} fill={color} />
        {/* cabeça */}
        <circle cx={185} cy={105} r={38} fill={color} />
        {/* orelhas */}
        <polygon points="158,78 168,48 186,70" fill={color} />
        <polygon points="192,70 210,48 218,80" fill={color} />
        {/* olhos */}
        <ellipse cx={172} cy={102} rx={5} ry={7 * blink} fill={eyeColor} />
        <ellipse cx={198} cy={102} rx={5} ry={7 * blink} fill={eyeColor} />
        {/* focinho */}
        <path d="M 178 118 Q 185 124 192 118" stroke={eyeColor} strokeWidth={3} fill="none" strokeLinecap="round" />
      </svg>
    </div>
  );
};
