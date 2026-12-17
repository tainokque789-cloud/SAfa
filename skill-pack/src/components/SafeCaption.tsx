/**
 * SafeCaption.tsx — legenda karaokê DENTRO da safe zone do TikTok.
 *
 * Regras (as mesmas que audit-code.mjs verifica):
 *   · nunca sai de CAPTION_BAND (a UI do TikTok cobre a parte de baixo);
 *   · palavra ativa = destaque (cor + leve pop), passadas = esmaecidas;
 *   · 2 linhas balanceadas quando passa de 7 palavras OU da largura segura;
 *   · quebra de linha medida por estimativa de largura (0,52 × font-size),
 *     não por chute — o mesmo cálculo usado no audit.
 */

import React from 'react';
import type {Beat} from '../timing';
import {
  CAPTION_BAND,
  COLORS,
  FONT,
  FONT_SIZE,
  SAFE,
  WIDTH,
  clamp01,
  easeOutBack,
} from '../styles/tokens';

export interface SafeCaptionProps {
  beat: Beat;
  frame: number;
}

const USABLE = WIDTH - SAFE.left - SAFE.right - 24;
export const CAPTION_CHARS_PER_LINE = Math.floor(USABLE / (FONT_SIZE.caption * 0.52));

export const SafeCaption: React.FC<SafeCaptionProps> = ({beat, frame}) => {
  const words = beat.caption.split(/\s+/).filter(Boolean);
  if (words.length === 0) return null;

  const local = frame - beat.start;
  const total = Math.max(1, beat.end - beat.start);
  const reveal = clamp01(local / 4); // entrada rápida, sem "fade lento"
  const activeIdx = Math.min(words.length - 1, Math.floor((local / total) * words.length));
  const wordProgress = ((local / total) * words.length) % 1;

  const twoLines = words.length > 7 || beat.caption.length > CAPTION_CHARS_PER_LINE;
  const mid = Math.ceil(words.length / 2);
  const lines: Array<Array<{word: string; idx: number}>> = twoLines
    ? [
        words.slice(0, mid).map((word, i) => ({word, idx: i})),
        words.slice(mid).map((word, i) => ({word, idx: mid + i})),
      ]
    : [words.map((word, i) => ({word, idx: i}))];

  const renderWord = (word: string, idx: number): React.ReactNode => {
    const isActive = idx === activeIdx;
    const isPast = idx < activeIdx;
    const pop = isActive ? easeOutBack(clamp01(wordProgress)) : 1;
    return (
      <span
        key={`w-${idx}`}
        style={{
          display: 'inline-block',
          margin: '0 11px',
          color: isActive ? COLORS.captionActive : isPast ? COLORS.textDim : COLORS.captionIdle,
          // Só escala VERTICAL: `scale()` em inline-block cresce por cima da
          // palavra vizinha (o layout não reflow) e a legenda vira borrão —
          // erro clássico já visto em render (verification.md).
          transform: `scaleY(${isActive ? 1 + 0.16 * pop : 1}) translateY(${isActive ? -4 * pop : 0}px)`,
          transformOrigin: '50% 100%',
          fontWeight: isActive ? 900 : 700,
          textShadow: isActive
            ? '0 3px 0 rgba(0,0,0,0.6), 0 0 22px rgba(255,210,63,0.5)'
            : '0 3px 0 rgba(0,0,0,0.6)',
          transition: 'none',
        }}
      >
        {word}
      </span>
    );
  };

  return (
    <div
      style={{
        position: 'absolute',
        left: SAFE.left,
        width: WIDTH - SAFE.left - SAFE.right,
        top: CAPTION_BAND.top,
        height: CAPTION_BAND.bottom - CAPTION_BAND.top,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'flex-end',
        alignItems: 'center',
        fontFamily: FONT,
        fontSize: FONT_SIZE.caption,
        lineHeight: 1.16,
        letterSpacing: -0.5,
        opacity: reveal,
        transform: `translateY(${(1 - reveal) * 10}px)`,
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          background: COLORS.captionBg,
          borderRadius: 22,
          padding: '10px 20px 14px',
          maxWidth: '100%',
          textAlign: 'center',
        }}
      >
        {lines.map((line, li) => (
          <div key={`line-${li}`} style={{whiteSpace: 'nowrap'}}>
            {line.map(({word, idx}) => renderWord(word, idx))}
          </div>
        ))}
      </div>
    </div>
  );
};
