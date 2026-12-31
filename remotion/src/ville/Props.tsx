import React from 'react';
import {AbsoluteFill, interpolate, spring} from 'remotion';
import {H, W} from '../common/layout';
import type {Prop} from './types';

// Objets-textes plein écran (format des chaînes « Dans ma ville » qui marchent) : la loi signée du Maire avec son
// tampon, un mot géant qui claque, une toise graduée. Dessinés en HTML par-dessus la 3D.
const INK = '#141418';

const Loi: React.FC<{p: Prop; f: number; fps: number}> = ({p, f, fps}) => {
  const enter = spring({frame: f, fps, config: {damping: 14, mass: 0.7}});
  const stamp = spring({frame: f - 14, fps, config: {damping: 8, mass: 0.5, stiffness: 200}});
  return (
    <AbsoluteFill style={{background: `rgba(20,16,10,${0.45 * enter})`, justifyContent: 'center', alignItems: 'center'}}>
      <div style={{width: 820, padding: '70px 64px 60px', background: '#f6f1e4', borderRadius: 10, boxShadow: '0 30px 60px rgba(0,0,0,0.55)',
        transform: `translateY(${interpolate(enter, [0, 1], [900, 0])}px) rotate(-6deg)`, position: 'relative', marginTop: -160}}>
        <div style={{fontFamily: 'Montserrat, sans-serif', fontWeight: 900, fontSize: 64, color: INK, letterSpacing: 2, textAlign: 'center'}}>{(p.title || 'NOUVELLE LOI').toUpperCase()}</div>
        <div style={{height: 6, background: INK, margin: '26px 40px 34px'}} />
        <div style={{fontFamily: 'Montserrat, sans-serif', fontWeight: 800, fontSize: 50, lineHeight: 1.3, color: '#2a2620', textAlign: 'center'}}>{p.text}</div>
        <div style={{fontFamily: 'cursive', fontSize: 54, color: '#1d2a6b', textAlign: 'right', marginTop: 46}}>Le Maire</div>
        {p.stamp ? (
          <div style={{position: 'absolute', left: 60, top: 300, fontFamily: 'Anton, Impact, sans-serif', fontSize: 130, color: 'rgba(222,30,40,0.88)',
            border: '12px solid rgba(222,30,40,0.88)', borderRadius: 16, padding: '0 34px', transform: `rotate(-14deg) scale(${interpolate(stamp, [0, 1], [2.6, 1])})`,
            opacity: stamp > 0.02 ? 1 : 0, mixBlendMode: 'multiply'}}>{p.stamp.toUpperCase()}</div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

const Texte: React.FC<{p: Prop; f: number; fps: number}> = ({p, f, fps}) => {
  const pop = spring({frame: f, fps, config: {damping: 9, mass: 0.5, stiffness: 190}});
  const t = (p.title || '').toUpperCase();
  return (
    <div style={{position: 'absolute', top: 420, left: 0, right: 0, textAlign: 'center', transform: `scale(${pop}) rotate(-5deg)`}}>
      <span style={{fontFamily: 'Anton, Impact, sans-serif', fontSize: t.length > 8 ? 150 : 210, color: '#ffd84a', WebkitTextStroke: `20px ${INK}`,
        paintOrder: 'stroke fill', textShadow: `0 14px 0 ${INK}`}}>{t}</span>
    </div>
  );
};

const Jauge: React.FC<{p: Prop; f: number; fps: number}> = ({p, f, fps}) => {
  const enter = spring({frame: f, fps, config: {damping: 14}});
  const cursor = interpolate(spring({frame: f - 8, fps, config: {damping: 18, mass: 1}}), [0, 1], [0, 0.62]);
  const top = 300, h = 1000;
  return (
    <div style={{position: 'absolute', right: 150, top, height: h, width: 170, transform: `translateX(${interpolate(enter, [0, 1], [400, 0])}px)`}}>
      <div style={{position: 'absolute', inset: 0, background: '#ffe27a', border: `8px solid ${INK}`, borderRadius: 14}} />
      {Array.from({length: 21}, (_, i) => (
        <div key={i} style={{position: 'absolute', left: 0, top: (i / 20) * h, width: i % 5 ? 50 : 95, height: i % 5 ? 5 : 9, background: INK}} />
      ))}
      <div style={{position: 'absolute', right: 190, top: h * (1 - cursor) - 60, whiteSpace: 'nowrap', textAlign: 'right'}}>
        <div style={{fontFamily: 'Anton, Impact, sans-serif', fontSize: 120, color: '#ff3b5c', WebkitTextStroke: `14px white`, paintOrder: 'stroke fill'}}>{p.title}</div>
        {p.text ? <div style={{fontFamily: 'Montserrat, sans-serif', fontWeight: 900, fontSize: 40, color: 'white', WebkitTextStroke: `8px ${INK}`, paintOrder: 'stroke fill'}}>{p.text.toUpperCase()}</div> : null}
      </div>
      <div style={{position: 'absolute', left: -30, right: -30, top: h * (1 - cursor), height: 12, background: '#ff3b5c', border: `4px solid ${INK}`}} />
    </div>
  );
};

export const PropOverlay: React.FC<{p?: Prop; f: number; fps: number}> = ({p, f, fps}) => {
  if (!p || p.kind === 'none' || (!p.title && !p.text)) return null;
  if (p.kind === 'loi') return <Loi p={p} f={f} fps={fps} />;
  if (p.kind === 'texte') return <Texte p={p} f={f} fps={fps} />;
  if (p.kind === 'jauge') return <Jauge p={p} f={f} fps={fps} />;
  return null;
};

/** Pluie (traits obliques qui tombent). */
export const Rain: React.FC<{frame: number}> = ({frame}) => (
  <AbsoluteFill style={{pointerEvents: 'none', background: 'rgba(40,55,80,0.18)'}}>
    <svg width={W} height={H} style={{position: 'absolute'}}>
      {Array.from({length: 140}, (_, i) => {
        const x = (i * 97.3) % W;
        const speed = 38 + (i % 7) * 6;
        const y = ((i * 211 + frame * speed) % (H + 200)) - 100;
        return <line key={i} x1={x} y1={y} x2={x - 14} y2={y + 60} stroke="rgba(210,225,255,0.55)" strokeWidth={3} />;
      })}
    </svg>
  </AbsoluteFill>
);
