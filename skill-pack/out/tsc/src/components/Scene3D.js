"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.Scene3D = void 0;
const jsx_runtime_1 = require("react/jsx-runtime");
const remotion_1 = require("remotion");
const CameraRig_1 = require("./CameraRig");
const tokens_1 = require("../styles/tokens");
/** Crop exato de um retângulo de mundo dentro do still. */
const OccluderPatch = ({ cal, still, occluder, ppm }) => {
    const topLeft = (0, tokens_1.worldToFrame)(occluder.x0, occluder.z1, ppm);
    const bottomRight = (0, tokens_1.worldToFrame)(occluder.x1, occluder.z0, ppm);
    const img = (0, tokens_1.stageImageRect)(cal, ppm);
    return ((0, jsx_runtime_1.jsx)("div", { style: {
            position: 'absolute',
            left: topLeft.x,
            top: topLeft.y,
            width: bottomRight.x - topLeft.x,
            height: bottomRight.y - topLeft.y,
            overflow: 'hidden',
            pointerEvents: 'none',
        }, children: (0, jsx_runtime_1.jsx)("img", { src: (0, remotion_1.staticFile)(still), alt: "", style: {
                position: 'absolute',
                left: img.left - topLeft.x,
                top: img.top - topLeft.y,
                width: img.width,
                height: img.height,
            } }) }));
};
const Scene3D = ({ calibration, stage, frame, beat, characters, ppm = tokens_1.STAGE.ppm, }) => {
    const cam = (0, CameraRig_1.cameraFor)(beat.camera, frame, beat.start, beat.end, calibration, ppm);
    const img = (0, tokens_1.stageImageRect)(calibration, ppm);
    const floor = (0, tokens_1.worldToFrame)(0, 0, ppm).y;
    const sorted = [...characters].sort((a, b) => a.depth - b.depth);
    const renderCharacter = (c) => {
        const h = c.heightM * ppm;
        const w = h * (c.widthFactor ?? 200 / 340);
        const p = (0, tokens_1.worldToFrame)(c.xWorld, 0, ppm);
        return ((0, jsx_runtime_1.jsxs)("div", { style: { position: 'absolute', left: p.x - w / 2, top: p.y - h, width: w, height: h }, children: [c.shadow === false ? null : ((0, jsx_runtime_1.jsx)("div", { style: {
                        position: 'absolute',
                        left: -w * 0.35,
                        top: h - h * 0.02,
                        width: w * 1.7,
                        height: h * 0.1,
                        borderRadius: '50%',
                        background: 'radial-gradient(ellipse at center, rgba(0,0,0,0.62) 0%, rgba(0,0,0,0.28) 45%, rgba(0,0,0,0) 72%)',
                        filter: 'blur(2px)',
                        transform: 'translateY(-2px)',
                    } })), c.node] }, `char-${c.id}-${c.depth}`));
    };
    return ((0, jsx_runtime_1.jsxs)("div", { style: {
            position: 'absolute',
            inset: 0,
            transform: `translate(${cam.tx}px, ${cam.ty}px) scale(${cam.scale})`,
            transformOrigin: `${cam.originX}px ${cam.originY}px`,
        }, children: [(0, jsx_runtime_1.jsx)("div", { style: {
                    position: 'absolute',
                    left: 0,
                    top: floor - ppm * 0.22,
                    width: tokens_1.WIDTH,
                    height: ppm * 0.9,
                    background: 'linear-gradient(to bottom, rgba(46,230,168,0) 0%, rgba(46,230,168,0.10) 42%, rgba(46,230,168,0.02) 78%, rgba(46,230,168,0) 100%)',
                    pointerEvents: 'none',
                } }), (0, jsx_runtime_1.jsx)("img", { src: (0, remotion_1.staticFile)(stage.still), alt: "", style: { position: 'absolute', left: img.left, top: img.top, width: img.width, height: img.height } }), sorted.filter((c) => stage.occluders.every((o) => c.depth < o.depth)).map(renderCharacter), stage.occluders.map((o) => ((0, jsx_runtime_1.jsx)(OccluderPatch, { cal: calibration, still: stage.still, occluder: o, ppm: ppm }, o.id))), sorted.filter((c) => stage.occluders.some((o) => c.depth >= o.depth)).map(renderCharacter)] }));
};
exports.Scene3D = Scene3D;
