"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
const config_1 = require("@remotion/cli/config");
// Determinismo: sem paralelismo que mude ordem de frames, sem cache opaco.
config_1.Config.setVideoImageFormat('jpeg');
config_1.Config.setOverwriteOutput(true);
config_1.Config.setChromiumOpenGlRenderer('angle');
config_1.Config.setConcurrency(1);
config_1.Config.setPixelFormat('yuv420p');
