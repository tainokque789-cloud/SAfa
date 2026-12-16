/**
 * Scene3D.tsx — Compositor 2D-em-3D: still do Sculta + stickmen + oclusão.
 *
 * ORDEM DE CAMADAS (de trás para frente):
 *   1. still do cenário (PNG com alfa, medido por calibrate.mjs)
 *   2. stickmen com depth < occluder.depth
 *   3. PATCHES de oclusão: o mesmo retângulo do still é repintado por cima,
 *      recortando exatamente os pixels do prop 3D (poste, coluna, caixa...)
 *   4. stickmen na frente
 *
 * Por que patch e não z-index manual: o pixel vem literalmente do render 3D,
 * então borda, sombreamento e anti-aliasing do prop são os reais. Se o
 * stickman estiver atrás, ele desaparece atrás da coluna — como no mundo.
 *
 * Canal de "chão": cada stickman carrega a própria elipse de contato no pé
 * (dentro do SVG) e o palco aplica um halo de piso na linha z=0 para amarrar
 * o 2D ao 3D.
 */

import React from 'react';
import {staticFile} from 'remotion';
import type {Beat} from '../timing';
import {cameraFor} from './CameraRig';
import {STAGE, WIDTH, worldToFrame, stageImageRect, type SceneCalibration} from '../styles/tokens';
import type {Occluder, StageDef} from '../scenes/stage';

export interface StageCharacter {
  id: string;
  /** Posição no mundo (metros). */
  xWorld: number;
  /** 0 = fundo, 1 = colado na câmera. Define oclusão, não escala. */
  depth: number;
  heightM: number;
  /** Largura / altura do desenho (default: aspect do Stickman). */
  widthFactor?: number;
  node: React.ReactNode;
  /** Sombra de contato desenhada no palco (default: true). */
  shadow?: boolean;
}

export interface Scene3DProps {
  calibration: SceneCalibration;
  stage: StageDef;
  frame: number;
  beat: Beat;
  characters: StageCharacter[];
  /** px por metro (a câmera multiplica). Default: STAGE.ppm. */
  ppm?: number;
}

/** Crop exato de um retângulo de mundo dentro do still. */
const OccluderPatch: React.FC<{
  cal: SceneCalibration;
  still: string;
  occluder: Occluder;
  ppm: number;
}> = ({cal, still, occluder, ppm}) => {
  const topLeft = worldToFrame(occluder.x0, occluder.z1, ppm);
  const bottomRight = worldToFrame(occluder.x1, occluder.z0, ppm);
  const img = stageImageRect(cal, ppm);
  return (
    <div
      style={{
        position: 'absolute',
        left: topLeft.x,
        top: topLeft.y,
        width: bottomRight.x - topLeft.x,
        height: bottomRight.y - topLeft.y,
        overflow: 'hidden',
        pointerEvents: 'none',
      }}
    >
      <img
        src={staticFile(still)}
        alt=""
        style={{
          position: 'absolute',
          left: img.left - topLeft.x,
          top: img.top - topLeft.y,
          width: img.width,
          height: img.height,
        }}
      />
    </div>
  );
};

export const Scene3D: React.FC<Scene3DProps> = ({
  calibration,
  stage,
  frame,
  beat,
  characters,
  ppm = STAGE.ppm,
}) => {
  const cam = cameraFor(beat.camera, frame, beat.start, beat.end, calibration, ppm);
  const img = stageImageRect(calibration, ppm);
  const floor = worldToFrame(0, 0, ppm).y;

  const sorted = [...characters].sort((a, b) => a.depth - b.depth);

  const renderCharacter = (c: StageCharacter): React.ReactNode => {
    const h = c.heightM * ppm;
    const w = h * (c.widthFactor ?? 200 / 340);
    const p = worldToFrame(c.xWorld, 0, ppm);
    return (
      <div key={`char-${c.id}-${c.depth}`} style={{position: 'absolute', left: p.x - w / 2, top: p.y - h, width: w, height: h}}>
        {c.shadow === false ? null : (
          <div
            style={{
              position: 'absolute',
              left: -w * 0.35,
              top: h - h * 0.02,
              width: w * 1.7,
              height: h * 0.1,
              borderRadius: '50%',
              background:
                'radial-gradient(ellipse at center, rgba(0,0,0,0.62) 0%, rgba(0,0,0,0.28) 45%, rgba(0,0,0,0) 72%)',
              filter: 'blur(2px)',
              transform: 'translateY(-2px)',
            }}
          />
        )}
        {c.node}
      </div>
    );
  };

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        transform: `translate(${cam.tx}px, ${cam.ty}px) scale(${cam.scale})`,
        transformOrigin: `${cam.originX}px ${cam.originY}px`,
      }}
    >
      {/* 0) halo de piso na linha z=0 (amarra o 2D ao chão do 3D) */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          top: floor - ppm * 0.22,
          width: WIDTH,
          height: ppm * 0.9,
          background:
            'linear-gradient(to bottom, rgba(46,230,168,0) 0%, rgba(46,230,168,0.10) 42%, rgba(46,230,168,0.02) 78%, rgba(46,230,168,0) 100%)',
          pointerEvents: 'none',
        }}
      />

      {/* 1) ainda do cenário */}
      <img
        src={staticFile(stage.still)}
        alt=""
        style={{position: 'absolute', left: img.left, top: img.top, width: img.width, height: img.height}}
      />

      {/* 2) personagens atrás dos oclusores */}
      {sorted.filter((c) => stage.occluders.every((o) => c.depth < o.depth)).map(renderCharacter)}

      {/* 3) patches de oclusão (pixels reais do 3D por cima do 2D) */}
      {stage.occluders.map((o) => (
        <OccluderPatch key={o.id} cal={calibration} still={stage.still} occluder={o} ppm={ppm} />
      ))}

      {/* 4) personagens na frente */}
      {sorted.filter((c) => stage.occluders.some((o) => c.depth >= o.depth)).map(renderCharacter)}
    </div>
  );
};
