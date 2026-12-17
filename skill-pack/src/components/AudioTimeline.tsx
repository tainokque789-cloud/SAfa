/**
 * AudioTimeline.tsx — a MIXAGEM do vídeo: trilha + SFX do beat map + locução.
 *
 * Regra dura desta skill: **vídeo entregue não pode sair mudo**. Um TikTok sem
 * voz e sem trilha não retém ninguém. Por isso o áudio não é opcional nem
 * "depois": ele entra na timeline pelo mesmo beat map que desenha o vídeo, e
 * `scripts/check-audio.mjs` (gate G9) reprova o render se faltar qualquer
 * arquivo declarado.
 *
 * Convenções de caminho (todas em public/):
 *   audio/bed.mp3                  trilha (60 s, gerada por make-audio.mjs)
 *   audio/sfx/<nome>.mp3           cues do campo `sfx` de cada beat
 *   audio/vo/<historia>/<beat>.mp3 locução daquele beat (TTS, uma por beat)
 *
 * Tudo é função de frame: nada de estado, nada de timer. O mesmo frame sempre
 * mixa igual (render determinístico).
 */

import React from 'react';
import {Audio, Sequence, staticFile, useVideoConfig} from 'remotion';
import type {Beat} from '../timing';

export interface AudioTimelineProps {
  /** Beat map já montado da história (mesmo array que o desenho usa). */
  beats: Beat[];
  /** Pasta da locução em public/audio/vo/<story>/ (ex.: "cidade"). */
  story: string;
  /** Arquivo da trilha em public/ (default: audio/bed.mp3). */
  bed?: string;
  /** Volume da trilha parada (0..1). */
  bedVolume?: number;
  /** Volume do SFX (0..1). */
  sfxVolume?: number;
  /** Volume da voz (0..1). */
  voVolume?: number;
}

/** Quanto a trilha abaixa enquanto a voz está falando (ducking). */
const DUCK = 0.42;

/**
 * Cues que preferem nascer um pouco DEPOIS do corte do beat, para não brigar
 * com a primeira sílaba da locução (em frames, 30fps).
 */
const SFX_OFFSET: Record<string, number> = {
  'creak.mp3': 4,
  'sting.mp3': 26,
  'meow.mp3': 40,
  'pop.mp3': 8,
  'heartbeat.mp3': 0,
  'knock-1.mp3': 10,
  'knock-2.mp3': 22,
};

export const AudioTimeline: React.FC<AudioTimelineProps> = ({
  beats,
  story,
  bed = 'audio/bed.mp3',
  bedVolume = 0.3,
  sfxVolume = 0.55,
  voVolume = 1,
}) => {
  const {durationInFrames} = useVideoConfig();

  return (
    <>
      {/* Trilha: entra em 1 s, sai em 1,5 s e abaixa quando a voz fala. */}
      <Audio
        src={staticFile(bed)}
        volume={(frame) => {
          const fadeIn = Math.min(1, frame / 30);
          const fadeOut = Math.min(1, (durationInFrames - frame) / 45);
          const speaking = beats.some((b) => frame >= b.start && frame < b.end);
          return bedVolume * fadeIn * fadeOut * (speaking ? DUCK : 1);
        }}
      />

      {/* Cues de SFX declarados no beat map — mesma ordem, mesmo frame. */}
      {beats.flatMap((beat) =>
        beat.sfx.map((sfx, i) => (
          <Sequence
            key={`sfx-${beat.id}-${sfx}-${i}`}
            from={beat.start + (SFX_OFFSET[sfx] ?? i * 6)}
            durationInFrames={60}
            layout="none"
          >
            <Audio src={staticFile(`audio/sfx/${sfx}`)} volume={sfxVolume} />
          </Sequence>
        )),
      )}

      {/* Locução: um clipe por beat, cortado na duração do beat. */}
      {beats.map((beat) => (
        <Sequence
          key={`vo-${beat.id}`}
          from={beat.start}
          durationInFrames={beat.end - beat.start}
          layout="none"
        >
          <Audio src={staticFile(`audio/vo/${story}/${beat.id}.mp3`)} volume={voVolume} />
        </Sequence>
      ))}
    </>
  );
};
