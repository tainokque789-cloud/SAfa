import {Config} from '@remotion/cli/config';

// Determinismo: sem paralelismo que mude ordem de frames, sem cache opaco.
Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);
Config.setChromiumOpenGlRenderer('angle');
Config.setConcurrency(1);
Config.setPixelFormat('yuv420p');
