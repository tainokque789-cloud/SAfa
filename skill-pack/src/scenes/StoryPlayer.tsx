/**
 * StoryPlayer.tsx — o motor de uma história em vídeo (genérico).
 *
 * Recebe o beat map (`beats`) e a função que resolve o beat do frame
 * (`beatFor`). Toda composição da skill — 15 s de exemplo, 1 min de TikTok —
 * é este componente com outro beat map. Assim as regras visuais (título na
 * faixa, legenda segura, câmera pura por frame, wipe na troca de cenário)
 * existem UMA vez só.
 *
 * Regras visíveis aqui:
 *   · título/gancho só dentro de TITLE_BAND;
 *   · legenda só dentro de CAPTION_BAND (SafeCaption);
 *   · todo movimento é função pura do frame (sem estado, sem timer);
 *   · troca de cenário só com wipe + cue de SFX (nunca corte seco sem intenção).
 */

import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {CAST} from '../characters/cast';
import {Cat, Stickman} from '../components/Stickman';
import {Bear, type BearMood, type BearPose} from '../components/Bear';
import {FlowParticles} from '../components/FlowParticles';
import {SafeCaption} from '../components/SafeCaption';
import {Scene3D, type StageCharacter} from '../components/Scene3D';
import {TechBackground} from '../components/TechBackground';
import {Wipe} from '../components/Wipe';
import {STAGES} from './stage';
import {beatProgress, characterX, type Beat} from '../timing';
import {
  COLORS,
  FONT,
  FONT_SIZE,
  SAFE,
  STAGE,
  TITLE_BAND,
  WIDTH,
  clamp01,
  easeOutBack,
} from '../styles/tokens';
import calibrationJson from '../scene-calibration.json';
import type {SceneCalibration} from '../styles/tokens';

const CAL = calibrationJson as SceneCalibration;


/** Título/gancho grande no topo (pop-in nos primeiros frames do beat). */
const BeatTitle: React.FC<{beat: Beat; frame: number}> = ({beat, frame}) => {
  if (!beat.title) return null;
  const pop = easeOutBack(clamp01((frame - beat.start) / 14));
  return (
    <div
      style={{
        position: 'absolute',
        left: SAFE.left,
        right: SAFE.right,
        top: TITLE_BAND.top,
        textAlign: 'center',
        fontFamily: FONT,
        fontWeight: 900,
        fontSize: FONT_SIZE.title,
        lineHeight: 1.02,
        letterSpacing: -1,
        color: COLORS.text,
        transform: `scale(${0.62 + 0.38 * pop})`,
        textShadow: '0 6px 0 rgba(0,0,0,0.55), 0 0 40px rgba(255,210,63,0.35)',
        pointerEvents: 'none',
      }}
    >
      {beat.title}
    </div>
  );
};

export interface StoryPlayerProps {
  /** Beat ativo neste frame (null fora do range) — vem do beat map da história. */
  beatFor: (frame: number) => Beat | null;
  /**
   * Partículas de fundo (default: ligadas). No horror elas viram "vaga-lumes
   * verdes" e quebram o clima — a história desliga.
   */
  particles?: boolean;
}

export const StoryPlayer: React.FC<StoryPlayerProps> = ({beatFor, particles = true}) => {
  const frame = useCurrentFrame();
  const beat = beatFor(frame);
  if (!beat) {
    return <AbsoluteFill style={{backgroundColor: COLORS.bgTop}} />;
  }

  const progress = beatProgress(beat, frame);
  const stage = STAGES[beat.stage];

  const characters: StageCharacter[] = [];
  for (const action of beat.actions) {
    const cfg = CAST[action.characterId];
    if (!cfg) continue;

    // No reveal a ameaça é só o olho brilhante no still 3D (sem boneco extra).
    if (action.characterId === 'sombra' && beat.id === 'reveal') continue;

    const isCat = action.characterId === 'sombra';
    const isBear = action.characterId === 'urso';
    const heightM = isCat ? 0.5 : cfg.heightM;

    characters.push({
      id: action.characterId,
      xWorld: characterX(action, progress),
      depth: action.depth ?? 0.5,
      heightM,
      widthFactor: isBear ? 300 / 430 : isCat ? 1.35 : 200 / 340,
      shadow: !isCat,
      node: isBear ? (
        <Bear
          frame={frame}
          heightPx={heightM * STAGE.ppm}
          pose={(action.bear?.pose as BearPose) ?? 'stand'}
          mood={(action.bear?.mood as BearMood) ?? 'stare'}
          facing={action.facing ?? 1}
        />
      ) : isCat ? (
        <Cat frame={frame} heightPx={heightM * STAGE.ppm} facing={action.facing ?? 1} />
      ) : (
        <Stickman
          config={cfg}
          pose={action.pose}
          expression={action.expression}
          frame={frame}
          poseT={progress}
          facing={action.facing ?? 1}
          heightPx={heightM * STAGE.ppm}
        />
      ),
    });
  }

  const wipeProgress =
    beat.wipeAt !== undefined && frame >= beat.wipeAt - 6 && frame <= beat.wipeAt + 6
      ? clamp01((frame - (beat.wipeAt - 6)) / 12)
      : null;

  return (
    <AbsoluteFill style={{width: WIDTH, backgroundColor: COLORS.bgTop}}>
      <TechBackground frame={frame} />
      <Scene3D
        calibration={CAL}
        stage={stage}
        frame={frame}
        beat={beat}
        characters={characters}
      />
      {particles ? <FlowParticles frame={frame} /> : null}
      <BeatTitle beat={beat} frame={frame} />
      <SafeCaption beat={beat} frame={frame} />
      {wipeProgress !== null ? <Wipe progress={wipeProgress} /> : null}
    </AbsoluteFill>
  );
};
