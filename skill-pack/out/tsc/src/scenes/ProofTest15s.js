"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.ProofTest15s = void 0;
const jsx_runtime_1 = require("react/jsx-runtime");
const remotion_1 = require("remotion");
const cast_1 = require("../characters/cast");
const Stickman_1 = require("../components/Stickman");
const FlowParticles_1 = require("../components/FlowParticles");
const SafeCaption_1 = require("../components/SafeCaption");
const Scene3D_1 = require("../components/Scene3D");
const TechBackground_1 = require("../components/TechBackground");
const Wipe_1 = require("../components/Wipe");
const stage_1 = require("./stage");
const timing_1 = require("../timing");
const tokens_1 = require("../styles/tokens");
const scene_calibration_json_1 = __importDefault(require("../scene-calibration.json"));
const CAL = scene_calibration_json_1.default;
/** Título/gancho grande no topo (pop-in nos primeiros frames do beat). */
const BeatTitle = ({ beat, frame }) => {
    if (!beat.title)
        return null;
    const pop = (0, tokens_1.easeOutBack)((0, tokens_1.clamp01)((frame - beat.start) / 14));
    return ((0, jsx_runtime_1.jsx)("div", { style: {
            position: 'absolute',
            left: tokens_1.SAFE.left,
            right: tokens_1.SAFE.right,
            top: tokens_1.TITLE_BAND.top,
            textAlign: 'center',
            fontFamily: tokens_1.FONT,
            fontWeight: 900,
            fontSize: tokens_1.FONT_SIZE.title,
            lineHeight: 1.02,
            letterSpacing: -1,
            color: tokens_1.COLORS.text,
            transform: `scale(${0.62 + 0.38 * pop})`,
            textShadow: '0 6px 0 rgba(0,0,0,0.55), 0 0 40px rgba(255,210,63,0.35)',
            pointerEvents: 'none',
        }, children: beat.title }));
};
const ProofTest15s = () => {
    const frame = (0, remotion_1.useCurrentFrame)();
    const beat = (0, timing_1.beatAt)(frame);
    if (!beat) {
        return (0, jsx_runtime_1.jsx)(remotion_1.AbsoluteFill, { style: { backgroundColor: tokens_1.COLORS.bgTop } });
    }
    const progress = (0, timing_1.beatProgress)(beat, frame);
    const stage = stage_1.STAGES[beat.stage];
    const characters = [];
    for (const action of beat.actions) {
        const cfg = cast_1.CAST[action.characterId];
        if (!cfg)
            continue;
        // No reveal a ameaça é só o olho brilhante no still 3D (sem boneco extra).
        if (action.characterId === 'sombra' && beat.id === 'reveal')
            continue;
        const isCat = action.characterId === 'sombra';
        const heightM = isCat ? 0.5 : cfg.heightM;
        characters.push({
            id: action.characterId,
            xWorld: (0, timing_1.characterX)(action, progress),
            depth: action.depth ?? 0.5,
            heightM,
            widthFactor: isCat ? 1.35 : 200 / 340,
            shadow: !isCat,
            node: isCat ? ((0, jsx_runtime_1.jsx)(Stickman_1.Cat, { frame: frame, heightPx: heightM * tokens_1.STAGE.ppm, facing: action.facing ?? 1 })) : ((0, jsx_runtime_1.jsx)(Stickman_1.Stickman, { config: cfg, pose: action.pose, expression: action.expression, frame: frame, poseT: progress, facing: action.facing ?? 1, heightPx: heightM * tokens_1.STAGE.ppm })),
        });
    }
    const wipeProgress = beat.wipeAt !== undefined && frame >= beat.wipeAt - 6 && frame <= beat.wipeAt + 6
        ? (0, tokens_1.clamp01)((frame - (beat.wipeAt - 6)) / 12)
        : null;
    return ((0, jsx_runtime_1.jsxs)(remotion_1.AbsoluteFill, { style: { width: tokens_1.WIDTH, backgroundColor: tokens_1.COLORS.bgTop }, children: [(0, jsx_runtime_1.jsx)(TechBackground_1.TechBackground, { frame: frame }), (0, jsx_runtime_1.jsx)(Scene3D_1.Scene3D, { calibration: CAL, stage: stage, frame: frame, beat: beat, characters: characters }), (0, jsx_runtime_1.jsx)(FlowParticles_1.FlowParticles, { frame: frame }), (0, jsx_runtime_1.jsx)(BeatTitle, { beat: beat, frame: frame }), (0, jsx_runtime_1.jsx)(SafeCaption_1.SafeCaption, { beat: beat, frame: frame }), wipeProgress !== null ? (0, jsx_runtime_1.jsx)(Wipe_1.Wipe, { progress: wipeProgress }) : null] }));
};
exports.ProofTest15s = ProofTest15s;
