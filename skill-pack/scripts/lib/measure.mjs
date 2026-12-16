/**
 * measure.mjs — medição do still `front` do Sculta (fonte única).
 *
 * Usada por:
 *   scripts/calibrate.mjs  -> escreve src/scene-calibration.json
 *   scripts/key-still.mjs  -> recorta o alfa do still
 *   scripts/render-proof.sh (via os dois)
 *
 * A régua é a parte `rodape` (rodapé neon) do envelope: base em z=0 e largura
 * declarada em scenes/envelope.json. Vista `front` do Sculta é ortográfica,
 * então px/m é constante na imagem.
 */

import {columns, clusters} from './png.mjs';

const REF_THICKNESS_M = 0.12;

const isNeon = ([r, g, b]) => g > 110 && b > 110 && r < 130 && g - r > 70 && b - r > 70;

/**
 * @returns {{scale:number, originX:number, originY:number, blankBox:{left:number,top:number,right:number,bottom:number},
 *            stripWidthPx:number, thicknessPx:number, thicknessExpectedPx:number, thicknessErr:number,
 *            groups:Array<{center:number,width:number}>, problems:string[]}}
 */
export function measureStill(img, envelope) {
  const problems = [];
  const refWidthM = envelope.reference.widthM;
  const floorDropM = -envelope.min[2];

  const {counts, total} = columns(img, isNeon);
  if (total.n < 200) {
    return {
      problems: [
        `rodapé neon não encontrado (${total.n} px). A cena perdeu a parte "${envelope.reference.part}" ` +
          'ou ela mudou de cor/emissivo.',
      ],
      groups: [],
    };
  }

  const groups = clusters(counts, Math.max(8, img.height * 0.01))
    .slice(0, 3)
    .map((g) => ({center: Number(g.center.toFixed(1)), width: g.width}));

  const stripWidthPx = total.maxX - total.minX;
  const scale = stripWidthPx / refWidthM;
  const thicknessPx = total.maxY - total.minY;
  const thicknessExpectedPx = REF_THICKNESS_M * scale;
  const thicknessErr = Math.abs(thicknessPx - thicknessExpectedPx) / thicknessExpectedPx;

  if (thicknessErr > 0.35) {
    problems.push(
      `espessura do rodapé ${thicknessPx}px != ${thicknessExpectedPx.toFixed(1)}px ` +
        `(erro ${(thicknessErr * 100).toFixed(0)}%) — vista não ortográfica ou rodapé com tamanho errado`,
    );
  }
  if (scale < 20 || scale > 1200) problems.push(`escala ${scale.toFixed(2)} px/m implausível`);

  const originX = (total.minX + total.maxX) / 2;
  if (Math.abs(originX - img.width / 2) > img.width * 0.01) {
    problems.push(`rodapé descentralizado: centro ${originX.toFixed(1)}px vs imagem ${img.width}px`);
  }

  const originY = total.maxY;
  const blankBox = {
    left: Math.round(total.minX),
    top: Math.round(originY - envelope.max[2] * scale),
    right: Math.round(total.maxX),
    bottom: Math.round(originY + floorDropM * scale),
  };
  if (blankBox.top < 0 || blankBox.bottom > img.height) {
    problems.push(
      `envelope não cabe na imagem (blankBox ${blankBox.top}..${blankBox.bottom} de ${img.height}px) — ` +
        'algum prop passou dos limites e mudou o enquadramento',
    );
  }

  return {
    scale,
    originX,
    originY,
    blankBox,
    stripWidthPx,
    thicknessPx,
    thicknessExpectedPx,
    thicknessErr,
    groups,
    problems,
  };
}
