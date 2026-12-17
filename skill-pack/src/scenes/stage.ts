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

export type StageName = 'door-closed' | 'door-open' | 'room' | 'cozinha';

export interface Occluder {
  id: string;
  x0: number;
  x1: number;
  z0: number;
  z1: number;
  /** Profundidade do prop; personagens com depth < isto são ocluídos. */
  depth: number;
}

/**
 * Ponto de luz do cenário (olho no escuro, lâmpada). Desenhado por cima do
 * still com `mix-blend-mode: screen`: é o bloom que o render ortogonal do
 * Sculta não tem (não existe filtro de glow no Sculta). Coordenadas de MUNDO.
 */
export interface GlowDot {
  x: number;
  z: number;
  rM: number;
  color: string;
}

/**
 * Ponto de luz do cenário (olho no escuro, lâmpada). Desenhado por cima do
 * still com `mix-blend-mode: screen`: é o bloom que o render ortogonal do
 * Sculta não tem (o Sculta não tem filtro de glow). Coordenadas de MUNDO.
 */
export interface GlowDot {
  x: number;
  z: number;
  rM: number;
  color: string;
}

export interface StageDef {
  id: StageName;
  /** Arquivo em public/ (PNG com alfa gerado por key-still.mjs). */
  still: string;
  /** Cenário .sculta de origem (documentação/auditoria). */
  source: string;
  /** .glb exportado (para quem quiser abrir em Blender/engine). */
  glb: string;
  occluders: Occluder[];
  /** Bloom aditivo por cima do still (mundo). Sem isto o olho é um ponto seco. */
  glow?: GlowDot[];
  /** Nota de arte para o agente (por que esta cena existe). */
  note: string;
}

// Retângulo derivado do próprio .sculta (align(x, center, -1.45) + box 0.42):
// x0/x1 = centro -/+ largura/2. Nunca "no olho" — se o .sculta mudar, isto muda.
const COLUNA: Occluder = {
  id: 'coluna',
  x0: -1.66,
  x1: -1.24,
  z0: 0,
  z1: 5,
  depth: 0.9,
};

export const STAGES: Record<StageName, StageDef> = {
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
    // Olhos medidos no .sculta: (0.45, z=0.82) e (0.67, z=0.82), r=0.085 m.
    // O raio do glow (0.26 m) é ~3x o do olho: é o halo, não a pupila.
    glow: [
      {x: 0.45, z: 0.82, rM: 0.26, color: 'rgba(255,70,90,0.55)'},
      {x: 0.67, z: 0.82, rM: 0.26, color: 'rgba(255,70,90,0.55)'},
    ],
    note: 'Ato 2: porta aberta 100° e olhos no vão escuro (reveal).',
  },
  cozinha: {
    id: 'cozinha',
    still: 'stills/cozinha-front.png',
    source: 'scenes/cozinha.sculta',
    glb: 'models/cozinha.glb',
    occluders: [],
    // Luz quente da fresta da porta + arandela fria: é o que dá "cozinha à
    // noite" sem iluminação real (o render do Sculta é flat).
    glow: [
      {x: 1.75, z: 0.06, rM: 0.42, color: 'rgba(255,168,80,0.42)'},
      {x: 0.55, z: 2.0, rM: 0.55, color: 'rgba(150,190,255,0.20)'},
    ],
    note: 'Horror: cozinha escura (bancada, pia, pote de mel, porta ao fundo).',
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

export const stageFor = (name: StageName): StageDef => STAGES[name];
