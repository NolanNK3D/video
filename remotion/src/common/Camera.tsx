import React from 'react';
import {AbsoluteFill, interpolate, spring} from 'remotion';
import type {Word} from '../types';
import {paginate} from './timeline';
import type {Timeline} from './timeline';

/**
 * "Caméra" dynamique : un petit coup de zoom à chaque nouvelle ligne de sous-titres
 * (≈ toutes les secondes, comme un montage coupé), une légère inclinaison alternée,
 * un zoom lent continu dans chaque scène et une secousse au tout début (hook).
 */
export const Camera: React.FC<{tl: Timeline; words: Word[]; children: React.ReactNode}> = ({tl, words, children}) => {
  const {t, fps, segFrame, seg} = tl;
  const pages = paginate(words, 3, 16);
  let k = -1;
  pages.forEach((p, i) => {
    if (p[0].start <= t) k = i;
  });
  const since = k >= 0 ? Math.round((t - pages[k][0].start) * fps) : 999;
  const punch = spring({frame: since, fps, config: {damping: 13, mass: 0.5, stiffness: 220}});
  const kick = k >= 0 ? (1 - punch) * (k % 3 === 0 ? 0.075 : 0.045) : 0;
  const drift = interpolate(segFrame, [0, 300], [0, 0.05], {extrapolateRight: 'clamp'});
  const tilt = k >= 0 ? (k % 2 ? 0.7 : -0.7) * (1 - punch) : 0;
  const shake = seg.index === 0 && segFrame < 18 ? Math.sin(segFrame * 2.1) * (18 - segFrame) * 0.9 : 0;
  return (
    <AbsoluteFill
      style={{
        transform: `translate(${shake}px, ${shake * 0.6}px) scale(${1 + drift + kick}) rotate(${tilt}deg)`,
        transformOrigin: '50% 45%',
      }}
    >
      {children}
    </AbsoluteFill>
  );
};
