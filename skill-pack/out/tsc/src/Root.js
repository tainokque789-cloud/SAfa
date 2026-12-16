"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.Root = void 0;
const jsx_runtime_1 = require("react/jsx-runtime");
const remotion_1 = require("remotion");
const ProofTest15s_1 = require("./scenes/ProofTest15s");
const timing_1 = require("./timing");
const tokens_1 = require("./styles/tokens");
const Root = () => {
    return ((0, jsx_runtime_1.jsx)(jsx_runtime_1.Fragment, { children: (0, jsx_runtime_1.jsx)(remotion_1.Composition, { id: "ProofTest15s", component: ProofTest15s_1.ProofTest15s, durationInFrames: timing_1.DURATION_FRAMES, fps: tokens_1.FPS, width: tokens_1.WIDTH, height: tokens_1.HEIGHT }) }));
};
exports.Root = Root;
