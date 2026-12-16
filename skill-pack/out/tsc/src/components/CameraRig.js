"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.CameraRig = void 0;
exports.cameraFor = cameraFor;
const jsx_runtime_1 = require("react/jsx-runtime");
const tokens_1 = require("../styles/tokens");
function cameraFor(move, frame, beatStart, beatEnd, _cal, ppm = tokens_1.STAGE.ppm) {
    const p = (0, tokens_1.clamp01)((frame - beatStart) / Math.max(1, beatEnd - beatStart));
    const floorY = (0, tokens_1.worldToFrame)(0, 0, ppm).y;
    const base = { scale: 1, tx: 0, ty: 0, originX: tokens_1.WIDTH / 2, originY: floorY };
    switch (move.type) {
        case 'static':
            return base;
        case 'push':
        case 'pull': {
            const targetX = move.targetX ?? 0;
            return {
                scale: move.from + (move.to - move.from) * (0, tokens_1.easeInOutCubic)(p),
                tx: 0,
                ty: 0,
                originX: (0, tokens_1.worldToFrame)(targetX, 0, ppm).x,
                originY: floorY,
            };
        }
        case 'pan': {
            const fromPx = (0, tokens_1.worldToFrame)(move.fromX, 0, ppm).x;
            const toPx = (0, tokens_1.worldToFrame)(move.toX, 0, ppm).x;
            const cur = fromPx + (toPx - fromPx) * (0, tokens_1.easeInOutCubic)(p);
            // Segue 60% do alvo: o personagem "entra" no quadro em vez de colar no centro.
            return {
                scale: move.scale ?? 1.12,
                tx: (tokens_1.WIDTH / 2 - cur) * 0.6,
                ty: 0,
                originX: tokens_1.WIDTH / 2,
                originY: floorY,
            };
        }
        case 'punch': {
            const spike = (0, tokens_1.pulse)(frame - move.at, 3, 7);
            return { ...base, scale: 1 + (move.scale - 1) * spike };
        }
        case 'shake': {
            const decay = Math.exp(-(frame - beatStart) / 9);
            const amp = move.intensity * decay;
            return {
                ...base,
                tx: ((0, tokens_1.hash01)(frame * 3 + 1) - 0.5) * 2 * amp,
                ty: ((0, tokens_1.hash01)(frame * 5 + 2) - 0.5) * 2 * amp,
            };
        }
        default:
            return base;
    }
}
/** Wrapper opcional — o Scene3D já aplica a câmera internamente. */
const CameraRig = ({ move, frame, beatStart, beatEnd, calibration, ppm = tokens_1.STAGE.ppm, children, }) => {
    const cam = cameraFor(move, frame, beatStart, beatEnd, calibration, ppm);
    return ((0, jsx_runtime_1.jsx)("div", { style: {
            position: 'absolute',
            inset: 0,
            transform: `translate(${cam.tx}px, ${cam.ty}px) scale(${cam.scale})`,
            transformOrigin: `${cam.originX}px ${cam.originY}px`,
        }, children: children }));
};
exports.CameraRig = CameraRig;
