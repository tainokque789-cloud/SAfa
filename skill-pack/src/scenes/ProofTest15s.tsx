/**
 * ProofTest15s.tsx — composição de exemplo: "A Porta que Não Devia Abrir".
 *
 * 450 frames @30fps (15 s). É o "golden path" da skill:
 *   roteiro -> timing.ts -> cenários Sculta (.sculta -> .glb + still) ->
 *   Scene3D (stickmen + oclusão) -> legenda segura -> prova de vídeo.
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
import {FlowParticles} from '../components/FlowParticles';
import {SafeCaption} from '../components/SafeCaption';
import {Scene3D, type StageCharacter} from '../components/Scene3D';
import {TechBackground} from '../components/TechBackground';
import {Wipe} from '../components/Wipe';
import {STAGES} from './stage';
import {beatAt, beatProgress, characterX, type Beat} from '../timing';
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

export const ProofTest15s: React.FC = () => {
  const frame = useCurrentFrame();
  const beat = beatAt(frame);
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
    const heightM = isCat ? 0.5 : cfg.heightM;

    characters.push({
      id: action.characterId,
      xWorld: characterX(action, progress),
      depth: action.depth ?? 0.5,
      heightM,
      widthFactor: isCat ? 1.35 : 200 / 340,
      shadow: !isCat,
      node: isCat ? (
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
      <FlowParticles frame={frame} />
      <BeatTitle beat={beat} frame={frame} />
      <SafeCaption beat={beat} frame={frame} />
      {wipeProgress !== null ? <Wipe progress={wipeProgress} /> : null}
    </AbsoluteFill>
  );
};
