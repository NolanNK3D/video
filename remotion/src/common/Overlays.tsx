import React, {useEffect, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, interpolate} from 'remotion';
import type {Segment} from '../types';
import {CONTENT, CONTENT_W, H, SAFE, W} from './layout';

/** Barre de progression + repères de scènes, juste sous la zone haute de l'interface. */
export const ProgressBar: React.FC<{
  frame: number;
  total: number;
  fps: number;
  segments: Segment[];
  fill: string;
  track: string;
}> = ({frame, total, fps, segments, fill, track}) => {
  const p = Math.min(1, frame / Math.max(1, total - 1));
  const totalS = total / fps;
  return (
    <div
      style={{
        position: 'absolute',
        top: SAFE.top + 4,
        left: CONTENT.left,
        width: CONTENT_W,
        height: 12,
        borderRadius: 6,
        background: track,
        overflow: 'hidden',
      }}
    >
      <div style={{width: `${p * 100}%`, height: '100%', background: fill, borderRadius: 6}} />
      {segments.slice(1).map((s) => (
        <div
          key={s.index}
          style={{
            position: 'absolute',
            top: 0,
            left: `${(s.scene_start / totalS) * 100}%`,
            width: 4,
            height: '100%',
            background: 'rgba(0,0,0,0.45)',
          }}
        />
      ))}
    </div>
  );
};

/** Flash bref à chaque changement de scène (transition rapide). */
export const SceneFlash: React.FC<{segFrame: number; color: string; isFirst: boolean}> = ({
  segFrame,
  color,
  isFirst,
}) => {
  if (isFirst) return null;
  const o = interpolate(segFrame, [0, 2, 7], [0.55, 0.35, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  if (o <= 0) return null;
  return <AbsoluteFill style={{background: color, opacity: o, mixBlendMode: 'screen'}} />;
};

/** Entrée de scène : glissement + zoom rapides (6-8 images). */
export const enterTransform = (segFrame: number, dir: 1 | -1 = 1) => {
  const k = interpolate(segFrame, [0, 7], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const e = 1 - Math.pow(1 - k, 3);
  return {
    transform: `translateX(${(1 - e) * 140 * dir}px) scale(${1.08 - 0.08 * e})`,
    opacity: Math.min(1, k * 2),
  };
};

/** Affichage des zones couvertes par l'interface (debug, prop showSafeZones). */
export const SafeZones: React.FC = () => (
  <AbsoluteFill style={{pointerEvents: 'none'}}>
    <div style={{position: 'absolute', top: 0, left: 0, width: W, height: SAFE.top, background: 'rgba(255,0,0,0.35)'}} />
    <div
      style={{position: 'absolute', bottom: 0, left: 0, width: W, height: SAFE.bottom, background: 'rgba(255,0,0,0.35)'}}
    />
    <div
      style={{
        position: 'absolute',
        top: SAFE.top,
        right: 0,
        width: SAFE.right,
        height: H - SAFE.top - SAFE.bottom,
        background: 'rgba(255,0,0,0.35)',
      }}
    />
    <div
      style={{
        position: 'absolute',
        top: CONTENT.top,
        left: CONTENT.left,
        width: CONTENT.right - CONTENT.left,
        height: CONTENT.bottom - CONTENT.top,
        border: '3px dashed rgba(0,255,0,0.8)',
      }}
    />
  </AbsoluteFill>
);

/** Bloque le rendu tant que les polices ne sont pas chargées (évite un 1er frame en police système). */
export const useFonts = (specs: string[]) => {
  const [handle] = useState(() => delayRender('chargement des polices'));
  useEffect(() => {
    Promise.all(specs.map((s) => document.fonts.load(s, 'AÉéàç')))
      .catch((e) => console.warn('police non chargée', e))
      .finally(() => continueRender(handle));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
};
