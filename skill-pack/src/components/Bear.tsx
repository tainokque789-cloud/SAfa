/**
 * Bear.tsx — "o Urso": pelúcia âmbar que mora na cozinha.
 *
 * PERSONAGEM ORIGINAL. Não é o Pooh da Disney (urso amarelo com camisa
 * vermelha); é uma pelúcia de feira: âmbar costurado, sem camisa, avental de
 * estopa sujo de mel, um olho de botão e um olho remendado. A silhueta é que
 * faz o trabalho: orelhas redondas, focinho claro, barriga grande, patas.
 *
 * Tudo é função de (frame, pose, mood, facing): mesmo frame = mesmo pixel.
 * `heightPx` é a altura desenhada (mundo × ppm); o componente nunca decide
 * escala por conta própria — quem manda é o palco (STAGE.ppm).
 */

import React from 'react';

export type BearPose = 'stand' | 'reach' | 'crouch' | 'lift';
export type BearMood = 'grin' | 'stare' | 'sniff' | 'dead';

export interface BearProps {
  frame: number;
  heightPx: number;
  pose?: BearPose;
  mood?: BearMood;
  facing?: 1 | -1;
}

const FUR = '#b07f3c';
const FUR_DARK = '#8d6329';
const MUZZLE = '#c9a871';
const NOSE = '#2a1c12';
const APRON = '#4a4031';
const HONEY = '#e8a33d';
const PAW = '#5b4326'; // mão
const FOOT = '#3a2a18'; // pata (é a cor de "sapato" da ficha do cast)
const STITCH = '#7a5622';

export const Bear: React.FC<BearProps> = ({frame, heightPx, pose = 'stand', mood = 'stare', facing = 1}) => {
  const widthPx = heightPx * (300 / 430);
  // respiração lenta: 1 ciclo a cada ~2,6 s (30 fps)
  const breath = Math.sin((frame / 78) * Math.PI * 2);
  // balanço de cabeça mínimo (ele quase não se mexe — é o que assusta)
  const tilt = Math.sin((frame / 140) * Math.PI * 2) * 2.2;

  const squash = pose === 'crouch' ? 0.9 : 1;
  const widen = pose === 'crouch' ? 1.05 : 1;
  const armReach = pose === 'reach' ? -58 : 0;

  // olhos: botão preto com brilho mel; no "dead" o brilho sobe (não pisca)
  const glow = mood === 'dead' ? 1 : 0.55 + 0.2 * breath;

  // ele NUNCA pisca: o olho parado é o que dá o clima
  const mouth =
    mood === 'grin'
      ? // largo demais para caber na cara: sorriso "errado", não fofo
        'M 114 175 Q 150 192 186 175'
      : mood === 'sniff'
        ? 'M 134 182 Q 150 190 168 180'
        : mood === 'dead'
          ? 'M 132 182 L 172 182'
          : 'M 134 180 L 168 180';

  return (
    <div
      style={{
        width: widthPx,
        height: heightPx,
        transform: `scaleX(${facing})`,
        transformOrigin: '50% 100%',
      }}
    >
      <svg viewBox="0 0 300 430" width={widthPx} height={heightPx} aria-label="urso">
        <defs>
          <radialGradient id="bearFur" cx="38%" cy="26%" r="82%">
            <stop offset="0%" stopColor="#c4924a" />
            <stop offset="62%" stopColor={FUR} />
            <stop offset="100%" stopColor="#6d4c1f" />
          </radialGradient>
          <radialGradient id="bearGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={HONEY} stopOpacity={0.85} />
            <stop offset="100%" stopColor={HONEY} stopOpacity={0} />
          </radialGradient>
        </defs>

        {/* sombra de contato */}
        <ellipse cx={150} cy={424} rx={104} ry={9} fill="rgba(0,0,0,0.55)" />

        {/* squash ancorado na base: o pé fica exatamente no chão (S4) */}
        <g transform={`translate(150 430) scale(${widen} ${squash}) translate(-150 -430)`}>
          {/* pernas */}
          <rect x={96} y={318} width={42} height={100} rx={20} fill={FUR_DARK} />
          <rect x={162} y={318} width={42} height={100} rx={20} fill={FUR_DARK} />
          {/* patas (cor de sapato: é o que a prova de pixel S4 procura no chão) */}
          <ellipse cx={117} cy={416} rx={30} ry={14} fill={FOOT} />
          <ellipse cx={183} cy={416} rx={30} ry={14} fill={FOOT} />

          {/* corpo: barriga grande, respira */}
          <g transform={`translate(150 250) scale(${1 + breath * 0.012} ${1 + breath * 0.018}) translate(-150 -250)`}>
            <ellipse cx={150} cy={246} rx={98} ry={108} fill="url(#bearFur)" />
            {/* costura central + remendo */}
            <path d="M 150 158 L 150 344" stroke={STITCH} strokeWidth={3} strokeDasharray="7 7" fill="none" />
            <path
              d="M 96 268 q 26 -18 52 -2 q 22 14 44 -2"
              stroke={STITCH}
              strokeWidth={2.5}
              strokeDasharray="5 6"
              fill="none"
              opacity={0.7}
            />
            {/* avental de estopa */}
            {/* avental = peitilho + saia com barra curva (não é uma placa) */}
            <path d="M 128 198 L 172 198 L 179 248 L 121 248 Z" fill={APRON} />
            <path
              d="M 117 246 L 183 246 L 190 352 Q 150 366 110 352 Z"
              fill={APRON}
            />
            {/* alças no pescoço */}
            <path d="M 128 198 L 122 182" stroke={APRON} strokeWidth={6} strokeLinecap="round" />
            <path d="M 172 198 L 178 182" stroke={APRON} strokeWidth={6} strokeLinecap="round" />
            {/* costura da barra + manchas de mel */}
            <path d="M 113 348 Q 150 361 187 348" stroke="#2c251b" strokeWidth={2.4} fill="none" opacity={0.8} />
            <circle cx={136} cy={272} r={8} fill={HONEY} opacity={0.35} />
            <circle cx={170} cy={306} r={11} fill={HONEY} opacity={0.22} />
          </g>

          {/* braços */}
          <g transform={`rotate(${armReach} 104 208)`}>
            <rect x={62} y={196} width={44} height={116} rx={22} fill={FUR} />
            <circle cx={84} cy={312} r={26} fill={PAW} />
          </g>
          <g transform={`rotate(${-armReach * 0.25} 196 208)`}>
            <rect x={194} y={196} width={44} height={116} rx={22} fill={FUR} />
            <circle cx={216} cy={312} r={26} fill={PAW} />
          </g>

          {/* cabeça */}
          <g transform={`rotate(${tilt} 150 120)`}>
            {/* orelhas */}
            <circle cx={96} cy={54} r={34} fill={FUR} />
            <circle cx={96} cy={54} r={18} fill={FUR_DARK} />
            <circle cx={204} cy={54} r={34} fill={FUR} />
            <circle cx={204} cy={54} r={18} fill={FUR_DARK} />
            {/* crânio */}
            <circle cx={150} cy={116} r={74} fill="url(#bearFur)" />
            {/* focinho */}
            <ellipse cx={150} cy={158} rx={46} ry={34} fill={MUZZLE} />
            <ellipse cx={150} cy={140} rx={15} ry={11} fill={NOSE} />
            <path d={mouth} stroke={NOSE} strokeWidth={5} fill="none" strokeLinecap="round" />

            {/* olhos: dois botões pretos costurados. O "brilho de mel" é só o
                reflexo — olho vazio é mais assustador do que olho aceso. */}
            <circle cx={124} cy={104} r={26} fill="url(#bearGlow)" opacity={0.10 + 0.16 * glow} />
            <circle cx={176} cy={104} r={26} fill="url(#bearGlow)" opacity={0.10 + 0.16 * glow} />
            <circle cx={124} cy={104} r={12} fill="#140e08" />
            <circle cx={124} cy={104} r={12} fill="none" stroke={STITCH} strokeWidth={2} strokeDasharray="3 3" />
            <circle cx={176} cy={104} r={12} fill="#140e08" />
            <circle cx={176} cy={104} r={12} fill="none" stroke={STITCH} strokeWidth={2} strokeDasharray="3 3" />
            <circle cx={120.5} cy={100} r={2.6} fill={HONEY} opacity={0.55 + 0.3 * glow} />
            <circle cx={172.5} cy={100} r={2.6} fill={HONEY} opacity={0.55 + 0.3 * glow} />
          </g>
        </g>
      </svg>
    </div>
  );
};
