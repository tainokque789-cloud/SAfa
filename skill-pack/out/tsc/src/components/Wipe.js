"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.Wipe = void 0;
const jsx_runtime_1 = require("react/jsx-runtime");
const tokens_1 = require("../styles/tokens");
const Wipe = ({ progress, color = tokens_1.COLORS.text, edgeColor = tokens_1.COLORS.accent, }) => {
    const p = (0, tokens_1.clamp01)(progress);
    const eased = (0, tokens_1.easeInOutCubic)(p);
    const x = -100 + eased * 200; // % da largura
    return ((0, jsx_runtime_1.jsx)("div", { style: {
            position: 'absolute',
            inset: 0,
            overflow: 'hidden',
            pointerEvents: 'none',
        }, children: (0, jsx_runtime_1.jsx)("div", { style: {
                position: 'absolute',
                top: 0,
                left: 0,
                width: tokens_1.WIDTH,
                height: tokens_1.HEIGHT,
                backgroundColor: color,
                transform: `translateX(${x}%)`,
                borderRight: `10px solid ${edgeColor}`,
                boxShadow: '0 0 60px rgba(0,0,0,0.4)',
            } }) }));
};
exports.Wipe = Wipe;
