"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FlowParticles = void 0;
const jsx_runtime_1 = require("react/jsx-runtime");
const tokens_1 = require("../styles/tokens");
const FlowParticles = ({ frame, count = 42, seed = 1337, color = tokens_1.COLORS.accent2, }) => {
    const particles = [];
    for (let i = 0; i < count; i++) {
        const rng = (0, tokens_1.mulberry32)(seed + i * 7919);
        const x0 = rng() * tokens_1.WIDTH;
        const y0 = rng() * tokens_1.HEIGHT;
        const speed = 0.4 + rng() * 1.4; // px por frame (subindo)
        const size = 3 + rng() * 7;
        const phase = rng() * Math.PI * 2;
        const drift = 14 + rng() * 26;
        const y = ((y0 - frame * speed) % tokens_1.HEIGHT + tokens_1.HEIGHT) % tokens_1.HEIGHT;
        const x = x0 + Math.sin(frame * 0.02 + phase) * drift;
        const twinkle = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(frame * 0.11 + phase * 3));
        particles.push((0, jsx_runtime_1.jsx)("circle", { cx: x, cy: y, r: size, fill: color, opacity: twinkle * 0.55 }, i));
    }
    return ((0, jsx_runtime_1.jsx)("svg", { width: tokens_1.WIDTH, height: tokens_1.HEIGHT, style: { position: 'absolute', inset: 0, pointerEvents: 'none' }, "aria-hidden": true, children: particles }));
};
exports.FlowParticles = FlowParticles;
