"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.TechBackground = void 0;
const jsx_runtime_1 = require("react/jsx-runtime");
const tokens_1 = require("../styles/tokens");
const TechBackground = ({ frame }) => {
    const gridOffset = (frame * 0.2) % 72;
    return ((0, jsx_runtime_1.jsxs)("div", { style: { position: 'absolute', inset: 0, overflow: 'hidden' }, children: [(0, jsx_runtime_1.jsx)("div", { style: {
                    position: 'absolute',
                    inset: 0,
                    background: `linear-gradient(180deg, ${tokens_1.COLORS.bgTop} 0%, ${tokens_1.COLORS.bgMid} 52%, ${tokens_1.COLORS.bgBottom} 100%)`,
                } }), (0, jsx_runtime_1.jsx)("div", { style: {
                    position: 'absolute',
                    inset: -72,
                    backgroundImage: `linear-gradient(${tokens_1.COLORS.grid} 2px, transparent 2px), linear-gradient(90deg, ${tokens_1.COLORS.grid} 2px, transparent 2px)`,
                    backgroundSize: '72px 72px',
                    backgroundPosition: `${gridOffset}px ${gridOffset}px`,
                } }), (0, jsx_runtime_1.jsx)("div", { style: {
                    position: 'absolute',
                    left: '50%',
                    top: '58%',
                    width: 1100,
                    height: 1100,
                    transform: 'translate(-50%, -50%)',
                    background: `radial-gradient(circle, ${tokens_1.COLORS.gridStrong} 0%, transparent 62%)`,
                } }), (0, jsx_runtime_1.jsx)("div", { style: {
                    position: 'absolute',
                    inset: 0,
                    background: `radial-gradient(ellipse at 50% 45%, transparent 55%, rgba(0,0,0,0.5) 100%)`,
                } }), (0, jsx_runtime_1.jsx)("div", { style: { width: tokens_1.WIDTH, height: tokens_1.HEIGHT } })] }));
};
exports.TechBackground = TechBackground;
