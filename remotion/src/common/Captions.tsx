import React from 'react';
import {interpolate, spring} from 'remotion';
import type {Word} from '../types';
import {activeWordIndex, paginate} from './timeline';

export type CaptionStyle = {
  fontFamily: string;
  fontWeight: number;
  fontSize: number;
  color: string;
  highlight: string; // couleur du mot en cours
  highlightBg?: string; // pastille derrière le mot en cours (optionnel)
  stroke: string;
  uppercase?: boolean;
  maxWords?: number;
  maxChars?: number;
};

/**
 * Sous-titres karaoké : une "page" de 1 à 3 mots, chaque mot apparaît quand il est prononcé,
 * le mot en cours est mis en valeur. Le placement est géré par le parent.
 */
export const Captions: React.FC<{words: Word[]; t: number; fps: number; style: CaptionStyle}> = ({
  words,
  t,
  fps,
  style,
}) => {
  const pages = paginate(words, style.maxWords ?? 3, style.maxChars ?? 16);
  const ai = activeWordIndex(words, t);
  if (ai < 0 || !pages.length) return null;
  const active = words[ai];
  const page = pages.find((p) => p.includes(active)) ?? pages[0];
  const pageStart = page[0].start;
  const pageIn = spring({frame: Math.round((t - pageStart) * fps), fps, config: {damping: 14, mass: 0.5}});

  return (
    <div
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        justifyContent: 'center',
        alignItems: 'center',
        columnGap: style.fontSize * 0.28,
        rowGap: style.fontSize * 0.05,
        transform: `scale(${interpolate(pageIn, [0, 1], [0.85, 1])})`,
        textAlign: 'center',
      }}
    >
      {page.map((w, i) => {
        const started = t >= w.start;
        const isActive = w === active && t <= w.end + 0.25;
        const f = Math.max(0, Math.round((t - w.start) * fps));
        const pop = started ? spring({frame: f, fps, config: {damping: 11, mass: 0.45, stiffness: 180}}) : 0;
        const raw = w.word.replace(/[,.;:…»«"]+$/u, '').replace(/^[«"]+/u, '');
        const text = style.uppercase ? raw.toUpperCase() : raw;
        return (
          <span
            key={`${w.start}-${i}`}
            style={{
              fontFamily: style.fontFamily,
              fontWeight: style.fontWeight,
              fontSize: style.fontSize,
              lineHeight: 1.12,
              color: isActive ? style.highlight : style.color,
              opacity: started ? 1 : 0,
              transform: `scale(${interpolate(pop, [0, 1], [0.55, isActive ? 1.1 : 1])}) rotate(${isActive ? -2 : 0}deg)`,
              display: 'inline-block',
              padding: '0 0.12em',
              borderRadius: 18,
              background: isActive && style.highlightBg ? style.highlightBg : 'transparent',
              WebkitTextStroke: `${Math.round(style.fontSize / 11)}px ${style.stroke}`,
              paintOrder: 'stroke fill',
              textShadow: `0 ${style.fontSize / 14}px ${style.fontSize / 5}px rgba(0,0,0,0.55)`,
            }}
          >
            {text}
          </span>
        );
      })}
    </div>
  );
};
