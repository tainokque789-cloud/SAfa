"use strict";
/**
 * cast.ts — Fichas fixas dos personagens (identidade visual constante).
 *
 * REGRA DE OURO: um personagem NUNCA muda de roupa, cor de cabelo ou
 * acessório entre cenas sem motivo explícito no roteiro. Toda a identidade
 * vive AQUI — o componente Stickman só lê esta ficha.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.CAST = exports.SOMBRA = exports.MIA = exports.REX = void 0;
const BASE_PROPS = {
    headR: 26,
    torso: 78,
    upperArm: 34,
    forearm: 30,
    thigh: 40,
    shin: 38,
    limbW: 13,
};
/** REX — protagonista. Moicano azul, moletom vermelho, fone de ouvido. */
exports.REX = {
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
    proportions: { ...BASE_PROPS },
    heightM: 1.75,
};
/** MIA — coadjuvante. Coque rosa, jaqueta verde, óculos. */
exports.MIA = {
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
    proportions: { ...BASE_PROPS, headR: 24, limbW: 12 },
    heightM: 1.68,
};
/**
 * SOMBRA — o "monstro" da porta. Na verdade é o gato do REX:
 * silhueta preta com olhos vermelhos (reveal) — a ficha é a mesma,
 * só a expressão muda (deadpan -> happy).
 */
exports.SOMBRA = {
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
    proportions: { ...BASE_PROPS, headR: 24, limbW: 12 },
    heightM: 1.6,
};
exports.CAST = {
    rex: exports.REX,
    mia: exports.MIA,
    sombra: exports.SOMBRA,
};
