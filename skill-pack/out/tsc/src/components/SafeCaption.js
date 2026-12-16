"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.SafeCaption = exports.CAPTION_CHARS_PER_LINE = void 0;
const jsx_runtime_1 = require("react/jsx-runtime");
const tokens_1 = require("../styles/tokens");
const USABLE = tokens_1.WIDTH - tokens_1.SAFE.left - tokens_1.SAFE.right - 24;
exports.CAPTION_CHARS_PER_LINE = Math.floor(USABLE / (tokens_1.FONT_SIZE.caption * 0.52));
const SafeCaption = ({ beat, frame }) => {
    const words = beat.caption.split(/\s+/).filter(Boolean);
    if (words.length === 0)
        return null;
    const local = frame - beat.start;
    const total = Math.max(1, beat.end - beat.start);
    const reveal = (0, tokens_1.clamp01)(local / 4); // entrada rápida, sem "fade lento"
    const activeIdx = Math.min(words.length - 1, Math.floor((local / total) * words.length));
    const wordProgress = ((local / total) * words.length) % 1;
    const twoLines = words.length > 7 || beat.caption.length > exports.CAPTION_CHARS_PER_LINE;
    const mid = Math.ceil(words.length / 2);
    const lines = twoLines
        ? [
            words.slice(0, mid).map((word, i) => ({ word, idx: i })),
            words.slice(mid).map((word, i) => ({ word, idx: mid + i })),
        ]
        : [words.map((word, i) => ({ word, idx: i }))];
    const renderWord = (word, idx) => {
        const isActive = idx === activeIdx;
        const isPast = idx < activeIdx;
        const pop = isActive ? (0, tokens_1.easeOutBack)((0, tokens_1.clamp01)(wordProgress)) : 1;
        return ((0, jsx_runtime_1.jsx)("span", { style: {
                display: 'inline-block',
                margin: '0 9px',
                color: isActive ? tokens_1.COLORS.captionActive : isPast ? tokens_1.COLORS.textDim : tokens_1.COLORS.captionIdle,
                transform: `scale(${isActive ? 1 + 0.16 * pop : 1}) translateY(${isActive ? -4 * pop : 0}px)`,
                fontWeight: isActive ? 900 : 700,
                textShadow: isActive
                    ? '0 3px 0 rgba(0,0,0,0.6), 0 0 22px rgba(255,210,63,0.5)'
                    : '0 3px 0 rgba(0,0,0,0.6)',
                transition: 'none',
            }, children: word }, `w-${idx}`));
    };
    return ((0, jsx_runtime_1.jsx)("div", { style: {
            position: 'absolute',
            left: tokens_1.SAFE.left,
            width: tokens_1.WIDTH - tokens_1.SAFE.left - tokens_1.SAFE.right,
            top: tokens_1.CAPTION_BAND.top,
            height: tokens_1.CAPTION_BAND.bottom - tokens_1.CAPTION_BAND.top,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'flex-end',
            alignItems: 'center',
            fontFamily: tokens_1.FONT,
            fontSize: tokens_1.FONT_SIZE.caption,
            lineHeight: 1.16,
            letterSpacing: -0.5,
            opacity: reveal,
            transform: `translateY(${(1 - reveal) * 10}px)`,
            pointerEvents: 'none',
        }, children: (0, jsx_runtime_1.jsx)("div", { style: {
                background: tokens_1.COLORS.captionBg,
                borderRadius: 22,
                padding: '10px 20px 14px',
                maxWidth: '100%',
                textAlign: 'center',
            }, children: lines.map((line, li) => ((0, jsx_runtime_1.jsx)("div", { style: { whiteSpace: 'nowrap' }, children: line.map(({ word, idx }) => renderWord(word, idx)) }, `line-${li}`))) }) }));
};
exports.SafeCaption = SafeCaption;
