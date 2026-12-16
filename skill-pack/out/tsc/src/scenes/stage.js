"use strict";
/**
 * stage.ts — catálogo de cenários 3D (Sculta) e seus OCLUIDORES.
 *
 * Cada cenário é um render `front` (ortográfico) do Sculta, já medido por
 * scripts/calibrate.mjs. Todos compartilham o envelope de scenes/envelope.json,
 * portanto px/m e origem do mundo são idênticos — por isso uma única
 * calibração serve para todos os stills.
 *
 * OCLUIDORES: retângulos em coordenadas de MUNDO (x0..x1, z0..z1) + a
 * profundidade (0 = fundo, 1 = colado na câmera). O compositor recorta esse
 * retângulo do próprio still e o repinta SOBRE o stickman quando o stickman
 * está atrás (depth menor). A oclusão sai dos pixels reais do 3D — sem máscara
 * desenhada à mão e sem z-index chutado.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.stageFor = exports.STAGES = void 0;
const COLUNA = {
    id: 'coluna',
    x0: -1.41,
    x1: -0.99,
    z0: 0,
    z1: 5,
    depth: 0.9,
};
exports.STAGES = {
    'door-closed': {
        id: 'door-closed',
        still: 'stills/door-closed-front.png',
        source: 'scenes/door-closed.sculta',
        glb: 'models/door-closed.glb',
        occluders: [COLUNA],
        note: 'Ato 1: portal fechado, gancho. Coluna perto da câmera = teste de oclusão.',
    },
    'door-open': {
        id: 'door-open',
        still: 'stills/door-open-front.png',
        source: 'scenes/door-open.sculta',
        glb: 'models/door-open.glb',
        occluders: [COLUNA],
        note: 'Ato 2: porta aberta 100° e olhos no vão escuro (reveal).',
    },
    room: {
        id: 'room',
        still: 'stills/room-front.png',
        source: 'scenes/room.sculta',
        glb: 'models/room.glb',
        occluders: [],
        note: 'Ato 3: interior do REX (punchline). Sem oclusor: tudo em primeiro plano.',
    },
};
const stageFor = (name) => exports.STAGES[name];
exports.stageFor = stageFor;
