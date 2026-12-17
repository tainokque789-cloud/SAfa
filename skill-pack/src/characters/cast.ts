/**
 * cast.ts — Fichas fixas dos personagens (identidade visual constante).
 *
 * REGRA DE OURO: um personagem NUNCA muda de roupa, cor de cabelo ou
 * acessório entre cenas sem motivo explícito no roteiro. Toda a identidade
 * vive AQUI — o componente Stickman só lê esta ficha.
 */

export type HairStyle =
  | 'mohawk'
  | 'spiky'
  | 'bun'
  | 'long'
  | 'ponytail'
  | 'cap'
  | 'curly'
  | 'bald';

export type OutfitStyle = 'hoodie' | 'jacket' | 'tee' | 'suit';

export type Accessory = 'none' | 'headphones' | 'backpack' | 'glasses' | 'scarf';

export interface Palette {
  skin: string;
  hair: string;
  top: string;
  bottom: string;
  shoes: string;
  accent: string;
}

export interface Proportions {
  headR: number; // raio da cabeça (unidades do viewBox)
  torso: number; // tronco (ombro -> quadril)
  upperArm: number;
  forearm: number;
  thigh: number;
  shin: number;
  limbW: number; // espessura dos membros
}

export interface CharacterConfig {
  id: string;
  name: string;
  palette: Palette;
  hair: HairStyle;
  outfit: OutfitStyle;
  accessory: Accessory;
  proportions: Proportions;
  /** Altura total em metros no mundo Sculta (p/ escala no palco). */
  heightM: number;
}

const BASE_PROPS: Proportions = {
  headR: 26,
  torso: 78,
  upperArm: 34,
  forearm: 30,
  thigh: 40,
  shin: 38,
  limbW: 13,
};

/** REX — protagonista. Moicano azul, moletom vermelho, fone de ouvido. */
export const REX: CharacterConfig = {
  id: 'rex',
  name: 'REX',
  palette: {
    skin: '#ffd9b3',
    hair: '#2b6cb0',
    top: '#e53e3e',
    bottom: '#1a202c',
    shoes: '#f7fafc',
    accent: '#f6e05e',
  },
  hair: 'mohawk',
  outfit: 'hoodie',
  accessory: 'headphones',
  proportions: {...BASE_PROPS},
  heightM: 1.75,
};

/** MIA — coadjuvante. Coque rosa, jaqueta verde, óculos. */
export const MIA: CharacterConfig = {
  id: 'mia',
  name: 'MIA',
  palette: {
    skin: '#f2c29b',
    hair: '#e84393',
    top: '#2f9e44',
    bottom: '#3b2f2f',
    shoes: '#ffd43b',
    accent: '#74c0fc',
  },
  hair: 'bun',
  outfit: 'jacket',
  accessory: 'glasses',
  proportions: {...BASE_PROPS, headR: 24, limbW: 12},
  heightM: 1.68,
};

/**
 * SOMBRA — o "monstro" da porta. Na verdade é o gato do REX:
 * silhueta preta com olhos vermelhos (reveal) — a ficha é a mesma,
 * só a expressão muda (deadpan -> happy).
 */
export const SOMBRA: CharacterConfig = {
  id: 'sombra',
  name: 'SOMBRA',
  palette: {
    skin: '#23232b',
    hair: '#23232b',
    top: '#23232b',
    bottom: '#23232b',
    shoes: '#23232b',
    accent: '#ff4d6d',
  },
  hair: 'bald',
  outfit: 'tee',
  accessory: 'none',
  proportions: {...BASE_PROPS, headR: 24, limbW: 12},
  heightM: 1.6,
};

/**
 * O Urso — pelúcia âmbar da cozinha (personagem ORIGINAL, ver Bear.tsx).
 * 2,0 m: ele tem de dominar o quadro quando entra.
 */
export const URSO: CharacterConfig = {
  id: 'urso',
  name: 'O Urso',
  palette: {
    // Cores REAIS do Bear.tsx: a prova de pixel (S3/S4) procura a cor da
    // pelúcia no corpo e a cor da pata no chão. Divergir daqui = gate falha.
    skin: '#c9a871',
    hair: '#6d4c1f',
    top: '#b07f3c',
    bottom: '#8d6329',
    shoes: '#3a2a18',
    accent: '#ffb347',
  },
  hair: 'bald',
  outfit: 'tee',
  accessory: 'none',
  proportions: BASE_PROPS,
  heightM: 2.0,
};

export const CAST: Record<string, CharacterConfig> = {
  rex: REX,
  mia: MIA,
  sombra: SOMBRA,

  urso: URSO,
};
