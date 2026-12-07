import React from 'react';
import {AbsoluteFill, Audio, Img, interpolate, spring, staticFile} from 'remotion';
import {Camera} from './common/Camera';
import {Captions} from './common/Captions';
import {SafeZones, SceneFlash, useFonts} from './common/Overlays';
import {useTimeline} from './common/timeline';
import type {Timeline} from './common/timeline';
import type {VideoProps} from './types';

const FONT = 'Anton, Impact, sans-serif';
const INK = '#1d1714';

// Plans virtuels dans une même illustration : on "coupe" toutes les ~2,4 s (plan large, gros plan, plans moyens).
const SHOTS = [
  {s: 1.08, x: 0.5, y: 0.5},
  {s: 1.5, x: 0.5, y: 0.36},
  {s: 1.28, x: 0.36, y: 0.46},
  {s: 1.28, x: 0.64, y: 0.42},
  {s: 1.7, x: 0.5, y: 0.3},
];
const SHOT_S = 2.4;

const Background: React.FC<{tl: Timeline; src: string}> = ({tl, src}) => {
  const segT = Math.max(0, tl.t - tl.seg.scene_start);
  const k = Math.floor(segT / SHOT_S);
  const shot = SHOTS[(k + (tl.seg.index % 2)) % SHOTS.length];
  const inShot = (segT - k * SHOT_S) / SHOT_S; // 0 → 1 dans le plan
  const drift = 1 + inShot * 0.06; // zoom lent continu
  const pan = (inShot - 0.5) * 30 * (k % 2 ? 1 : -1);
  const s = shot.s * drift;
  // borné pour que l'image couvre toujours tout le cadre (jamais de bord vide)
  const mx = ((s - 1) / 2) * 1080;
  const my = ((s - 1) / 2) * 1920;
  const tx = Math.max(-mx, Math.min(mx, (0.5 - shot.x) * 1080 * s + pan));
  const ty = Math.max(-my, Math.min(my, (0.5 - shot.y) * 1920 * s));
  return (
    <AbsoluteFill style={{background: '#f4e6c8'}}>
      <Img
        src={staticFile(src)}
        style={{
          width: 1080,
          height: 1920,
          transform: `translate(${tx}px, ${ty}px) scale(${s})`,
          transformOrigin: '50% 50%',
        }}
      />
      {/* léger vignettage pour la lisibilité des sous-titres */}
      <AbsoluteFill
        style={{background: 'linear-gradient(180deg, rgba(0,0,0,0) 55%, rgba(0,0,0,0.28) 100%)'}}
      />
    </AbsoluteFill>
  );
};

const countUp = (value: string, p: number) => {
  const m = value.match(/^(\d+)(.*)$/);
  if (!m || (m[1].length === 4 && !m[2].trim())) return value; // une année ne "compte" pas
  return `${Math.round(Number(m[1]) * p)}${m[2]}`;
};

const StatCard: React.FC<{tl: Timeline; icon: string; value: string; label: string}> = ({tl, icon, value, label}) => {
  const f = tl.segFrame - 10;
  if (f < 0) return null;
  const pop = spring({frame: f, fps: tl.fps, config: {damping: 9, mass: 0.6, stiffness: 160}});
  const count = interpolate(f, [0, 22], [0, 1], {extrapolateRight: 'clamp'});
  return (
    <div
      style={{
        position: 'absolute',
        top: 320,
        left: 60,
        display: 'flex',
        alignItems: 'center',
        gap: 22,
        padding: '22px 40px 22px 22px',
        background: '#fffdf7',
        border: `9px solid ${INK}`,
        borderRadius: 40,
        boxShadow: `0 12px 0 ${INK}`,
        transform: `scale(${pop}) rotate(${(1 - pop) * -8 - 2}deg)`,
        transformOrigin: '0% 50%',
      }}
    >
      <div
        style={{
          width: 165,
          height: 165,
          borderRadius: '50%',
          background: '#ff7a3d',
          border: `6px solid ${INK}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: 96,
        }}
      >
        {icon}
      </div>
      <div style={{display: 'flex', flexDirection: 'column'}}>
        <div style={{fontFamily: FONT, fontSize: 158, lineHeight: 1, color: INK}}>{countUp(value, count)}</div>
        <div style={{fontFamily: FONT, fontSize: 58, lineHeight: 1.05, color: '#5a4f48', maxWidth: 560, textTransform: 'uppercase'}}>
          {label}
        </div>
      </div>
    </div>
  );
};

const HookText: React.FC<{tl: Timeline; text: string}> = ({tl, text}) => {
  const words = tl.segWords.length ? tl.segWords.map((w) => w.word) : text.split(/\s+/);
  return (
    <div
      style={{
        position: 'absolute',
        left: 70,
        right: 150,
        top: 1020,
        display: 'flex',
        flexWrap: 'wrap',
        justifyContent: 'center',
        columnGap: 26,
      }}
    >
      {words.map((w, i) => {
        const f = tl.segFrame - i * 2;
        const s = f >= 0 ? spring({frame: f, fps: tl.fps, config: {damping: 10, mass: 0.4, stiffness: 220}}) : 0;
        return (
          <span
            key={i}
            style={{
              fontFamily: FONT,
              fontSize: 112,
              lineHeight: 1.05,
              textTransform: 'uppercase',
              color: 'white',
              opacity: s > 0 ? 1 : 0,
              transform: `scale(${0.5 + 0.5 * s})`,
              display: 'inline-block',
              WebkitTextStroke: `16px ${INK}`,
              paintOrder: 'stroke fill',
              textShadow: `0 10px 0 ${INK}`,
            }}
          >
            {w}
          </span>
        );
      })}
    </div>
  );
};

export const Cartoon: React.FC<VideoProps> = (props) => {
  useFonts(['400 80px Anton']);
  const tl = useTimeline(props);
  const isHook = tl.seg.kind === 'hook';
  const idx = tl.seg.scene ?? 0;
  const images = props.images;
  const src = isHook ? images?.hook ?? images?.scenes[0] : images?.scenes[idx] ?? images?.scenes[0];
  const stat = !isHook ? props.script.scenes[idx]?.stat : undefined;
  return (
    <AbsoluteFill style={{background: '#000', overflow: 'hidden'}}>
      <Camera tl={tl} words={tl.segWords}>
        {src ? <Background tl={tl} src={src} /> : null}
      </Camera>
      {stat && stat.value ? <StatCard tl={tl} icon={stat.icon} value={stat.value} label={stat.label} /> : null}
      {isHook ? (
        <HookText tl={tl} text={props.script.hook} />
      ) : (
        <div
          style={{
            position: 'absolute',
            left: 60,
            right: 140,
            top: 1150,
            height: 260,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
          }}
        >
          <Captions
            words={tl.segWords}
            t={tl.t}
            fps={tl.fps}
            style={{
              fontFamily: FONT,
              fontWeight: 400,
              fontSize: 158,
              color: 'white',
              highlight: 'white',
              stroke: INK,
              uppercase: true,
              maxWords: 2,
              maxChars: 11,
            }}
          />
        </div>
      )}
      <SceneFlash segFrame={tl.segFrame} color="#ffffff" isFirst={tl.seg.index === 0} />
      {props.audio ? <Audio src={staticFile(props.audio)} /> : null}
      {props.showSafeZones ? <SafeZones /> : null}
    </AbsoluteFill>
  );
};
