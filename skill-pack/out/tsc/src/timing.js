"use strict";
/**
 * timing.ts — mapa de batidas (beat map) da mini-história de exemplo.
 *
 * GERADO a partir do roteiro (examples/roteiro-porta.md) e mantido como
 * contrato: cada beat = uma unidade de retenção do TikTok (gancho, ação,
 * tensão, virada, punchline, CTA), com narração, legenda, câmera, ações e
 * cenário. `audit-code.mjs` reprova buraco, sobreposição ou beat incompleto.
 *
 * COMO EDITAR (fluxo do agente, ver SKILL.md §Ritmo):
 *   - 15 s = 450 frames @30fps. Gancho <= 1,2 s. Nada de beat > 3,5 s.
 *   - caption é o que aparece na tela; narration é o que é falado (podem
 *     diferir: a legenda encurta, a locução completa).
 *   - emphasis = palavras que recebem ênfase na locução e destaque visual.
 *   - depth: 0 = fundo, 1 = colado na câmera. Define oclusão no Scene3D.
 *   - x em METROS no mundo Sculta. O frame mostra x em [-1,9, +1,9]
 *     (STAGE.ppm=280). Personagem inteiro precisa caber: |x| <= 1,6.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.BEATS = exports.DURATION_FRAMES = void 0;
exports.beatAt = beatAt;
exports.beatProgress = beatProgress;
exports.actionFor = actionFor;
exports.characterX = characterX;
exports.beatSeconds = beatSeconds;
exports.stagesUsed = stagesUsed;
const tokens_1 = require("./styles/tokens");
exports.DURATION_FRAMES = 15 * tokens_1.FPS; // 450 frames = 15 s
// ---------------------------------------------------------------------------
// Beat map — "A Porta que Não Devia Abrir" (15 s)
// ---------------------------------------------------------------------------
exports.BEATS = [
    {
        id: 'hook',
        start: 0,
        end: 56,
        narration: 'Ele ouviu um barulho... atrás da porta.',
        emphasis: ['barulho', 'porta'],
        caption: 'Ele ouviu um barulho atrás da porta',
        sfx: ['knock-1.mp3', 'knock-2.mp3'],
        camera: { type: 'punch', scale: 1.16, at: 8 },
        stage: 'door-closed',
        title: 'A PORTA QUE NÃO DEVIA ABRIR',
        actions: [
            { characterId: 'rex', pose: 'idle', expression: 'focus', fromX: -1.35, toX: -1.35, facing: 1, depth: 0.7 },
            { characterId: 'mia', pose: 'idle', expression: 'deadpan', fromX: 1.35, toX: 1.35, facing: -1, depth: 0.4 },
        ],
    },
    {
        id: 'warn',
        start: 56,
        end: 140,
        narration: 'A MIA disse: não abre isso, REX.',
        emphasis: ['não abre'],
        caption: 'A MIA disse: não abre isso',
        sfx: [],
        camera: { type: 'pan', fromX: -1.4, toX: 0.6, scale: 1.08 },
        stage: 'door-closed',
        actions: [
            // Passa ATRÁS da coluna (depth 0.55 < 0.9): oclusão real no compositor.
            { characterId: 'rex', pose: 'walk', expression: 'focus', fromX: -1.35, toX: -0.45, facing: 1, depth: 0.7 },
            { characterId: 'mia', pose: 'point', expression: 'smirk', fromX: 1.35, toX: 1.35, facing: -1, depth: 0.4 },
        ],
    },
    {
        id: 'tension',
        start: 140,
        end: 228,
        narration: 'Mas ele já tinha decidido. A mão no puxador.',
        emphasis: ['decidido', 'puxador'],
        caption: 'Mas ele já tinha decidido',
        sfx: ['heartbeat.mp3'],
        camera: { type: 'push', from: 1.0, to: 1.22, targetX: 0.55 },
        stage: 'door-closed',
        actions: [
            { characterId: 'rex', pose: 'point', expression: 'focus', fromX: 0.55, toX: 0.55, facing: 1, depth: 0.7 },
            { characterId: 'mia', pose: 'idle', expression: 'angry', fromX: 1.35, toX: 1.35, facing: -1, depth: 0.4 },
        ],
    },
    {
        id: 'reveal',
        start: 228,
        end: 332,
        narration: 'E o que saiu de lá... não era um monstro.',
        emphasis: ['saiu', 'monstro'],
        caption: 'E o que saiu de lá...',
        sfx: ['creak.mp3', 'sting.mp3'],
        camera: { type: 'shake', intensity: 9 },
        stage: 'door-open',
        wipeAt: 240,
        actions: [
            { characterId: 'rex', pose: 'shock', expression: 'shocked', fromX: 0.55, toX: 0.55, facing: 1, depth: 0.7 },
            { characterId: 'mia', pose: 'idle', expression: 'surprised', fromX: 1.35, toX: 1.35, facing: -1, depth: 0.4 },
        ],
    },
    {
        id: 'punchline',
        start: 332,
        end: 412,
        narration: 'Era só o gato dele. A MIA: eu avisei.',
        emphasis: ['gato', 'avisei'],
        caption: 'Era só o gato dele. Eu avisei',
        sfx: ['meow.mp3'],
        camera: { type: 'pull', from: 1.18, to: 1.0, targetX: 0.0 },
        stage: 'room',
        wipeAt: 336,
        actions: [
            { characterId: 'rex', pose: 'celebrate', expression: 'happy', fromX: -0.6, toX: -0.6, facing: 1, depth: 0.7 },
            { characterId: 'sombra', pose: 'idle', expression: 'happy', fromX: 0.1, toX: 0.1, facing: 1, depth: 0.5 },
            { characterId: 'mia', pose: 'wave', expression: 'smirk', fromX: -1.35, toX: -1.35, facing: 1, depth: 0.4 },
        ],
    },
    {
        id: 'cta',
        start: 412,
        end: exports.DURATION_FRAMES,
        narration: 'Parte dois? Comenta aí.',
        emphasis: ['Parte dois'],
        caption: 'Parte 2? Comenta aí',
        sfx: ['pop.mp3'],
        camera: { type: 'static' },
        stage: 'room',
        title: 'PARTE 2?',
        actions: [
            { characterId: 'rex', pose: 'wave', expression: 'happy', fromX: -0.6, toX: -0.6, facing: 1, depth: 0.7 },
            { characterId: 'sombra', pose: 'idle', expression: 'smirk', fromX: 0.1, toX: 0.1, facing: 1, depth: 0.5 },
            { characterId: 'mia', pose: 'idle', expression: 'smirk', fromX: -1.35, toX: -1.35, facing: 1, depth: 0.4 },
        ],
    },
];
// ---------------------------------------------------------------------------
// Helpers (puros, sem estado — o frame manda)
// ---------------------------------------------------------------------------
/** Beat ativo em um frame (null se fora do range). */
function beatAt(frame) {
    return exports.BEATS.find((b) => frame >= b.start && frame < b.end) ?? null;
}
/** Progresso 0..1 dentro do beat. */
function beatProgress(beat, frame) {
    return (frame - beat.start) / Math.max(1, beat.end - beat.start);
}
/** Ação de um personagem dentro de um beat (null se ele não aparece). */
function actionFor(beat, characterId) {
    return beat.actions.find((a) => a.characterId === characterId) ?? null;
}
/** X (mundo, metros) de um personagem no frame, interpolado no beat. */
function characterX(action, progress) {
    const from = action.fromX ?? 0;
    const to = action.toX ?? from;
    return from + (to - from) * progress;
}
/** Duração em segundos de um beat. */
function beatSeconds(beat) {
    return (beat.end - beat.start) / tokens_1.FPS;
}
/** Todos os cenários usados, na ordem em que aparecem. */
function stagesUsed() {
    const seen = [];
    for (const b of exports.BEATS) {
        if (!seen.includes(b.stage))
            seen.push(b.stage);
    }
    return seen;
}
