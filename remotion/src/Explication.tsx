import React from 'react';
import {AbsoluteFill, Audio, interpolate, random, spring, staticFile} from 'remotion';
import {Camera} from './common/Camera';
import {Captions} from './common/Captions';
import {CONTENT, CONTENT_W, H, W, fitSize, leadingEmoji} from './common/layout';
import {ProgressBar, SafeZones, SceneFlash, enterTransform, useFonts} from './common/Overlays';
import {useTimeline} from './common/timeline';
import type {VideoProps} from './types';

// Une palette par scène (le hook utilise la première).
const PALETTES = [
  {a: '#0a0f2c', b: '#1b2f7a', glow1: '#3a7bff', glow2: '#00e0ff', accent: '#FFE600'},
  {a: '#0b1a2c', b: '#0f5a6b', glow1: '#00d4a6', glow2: '#3a7bff', accent: '#FFE600'},
  {a: '#1a0b2e', b: '#4a1d7a', glow1: '#b84dff', glow2: '#ff4da6', accent: '#FFE600'},
  {a: '#0c1f1a', b: '#145c45', glow1: '#3dff9a', glow2: '#00c2ff', accent: '#FFE600'},
  {a: '#2a0f12', b: '#7a1d2f', glow1: '#ff5a4d', glow2: '#ffb84d', accent: '#FFE600'},
];

const FONT_HEAVY = 'Montserrat, sans-serif';
const FONT_HOOK = 'Anton, Impact, sans-serif';
const YELLOW = '#FFE600';

const TechBackground: React.FC<{frame: number; p: (typeof PALETTES)[number]}> = ({frame, p}) => {
  const blobs = [0, 1, 2].map((i) => ({
    x: W / 2 + Math.sin(frame / (45 + i * 13) + i * 2) * 380,
    y: H / 2 + Math.cos(frame / (55 + i * 9) + i) * 650,
    c: i === 1 ? p.glow2 : p.glow1,
  }));
  return (
    <AbsoluteFill style={{background: `linear-gradient(165deg, ${p.a} 0%, ${p.b} 100%)`}}>
      {blobs.map((b, i) => (
        <div
          key={i}
          style={{
            position: 'absolute',
            left: b.x - 360,
            top: b.y - 360,
            width: 720,
            height: 720,
            borderRadius: '50%',
            background: b.c,
            opacity: 0.32,
            filter: 'blur(140px)',
          }}
        />
      ))}
      <AbsoluteFill
        style={{
          backgroundImage:
            'linear-gradient(rgba(255,255,255,0.07) 2px, transparent 2px), linear-gradient(90deg, rgba(255,255,255,0.07) 2px, transparent 2px)',
          backgroundSize: '90px 90px',
          backgroundPosition: `0px ${frame * 1.6}px`,
          maskImage: 'radial-gradient(ellipse at 50% 45%, black 20%, transparent 75%)',
          WebkitMaskImage: 'radial-gradient(ellipse at 50% 45%, black 20%, transparent 75%)',
        }}
      />
      {new Array(28).fill(0).map((_, i) => {
        const speed = 1 + random(`s${i}`) * 3;
        const y = (((random(`y${i}`) * H - frame * speed) % H) + H) % H;
        const size = 4 + random(`z${i}`) * 8;
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: random(`x${i}`) * W,
              top: y,
              width: size,
              height: size,
              borderRadius: '50%',
              background: 'white',
              opacity: 0.15 + random(`o${i}`) * 0.35,
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};

const HookView: React.FC<{props: VideoProps; tl: ReturnType<typeof useTimeline>}> = ({props, tl}) => {
  const {segFrame, fps, t, segWords} = tl;
  const hook = props.script.hook;
  const size = fitSize(hook, 150, 96, 1.6);
  const punch = spring({frame: segFrame, fps, config: {damping: 9, mass: 0.6}});
  // Les mots du hook apparaissent très vite (1 mot / 2 images) : tout est lisible avant 1 s.
  const words = segWords.length ? segWords.map((w) => w.word) : hook.split(/\s+/);
  let active = -1;
  segWords.forEach((w, i) => {
    if (w.start <= t) active = i;
  });
  const bar = interpolate(segFrame, [4, 16], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill
      style={{
        left: CONTENT.left,
        width: CONTENT_W,
        top: CONTENT.top,
        height: CONTENT.bottom - CONTENT.top,
        justifyContent: 'center',
        alignItems: 'center',
      }}
    >
      <div
        style={{
          transform: `scale(${interpolate(punch, [0, 1], [1.35, 1])}) rotate(-2deg)`,
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'center',
          columnGap: size * 0.22,
        }}
      >
        {words.map((w, i) => {
          const f = segFrame - i * 2;
          const s = f >= 0 ? spring({frame: f, fps, config: {damping: 10, mass: 0.4, stiffness: 200}}) : 0;
          const isActive = i === active;
          return (
            <span
              key={i}
              style={{
                fontFamily: FONT_HOOK,
                fontSize: size,
                lineHeight: 1.05,
                textTransform: 'uppercase',
                color: isActive ? YELLOW : 'white',
                opacity: s > 0 ? 1 : 0,
                transform: `translateY(${(1 - s) * 60}px) scale(${0.6 + 0.4 * s})`,
                display: 'inline-block',
                WebkitTextStroke: `${Math.round(size / 14)}px #000`,
                paintOrder: 'stroke fill',
                textShadow: '0 10px 30px rgba(0,0,0,0.6)',
              }}
            >
              {w}
            </span>
          );
        })}
      </div>
      <div
        style={{
          marginTop: 40,
          height: 14,
          width: CONTENT_W * 0.6 * bar,
          background: YELLOW,
          borderRadius: 7,
          boxShadow: `0 0 30px ${YELLOW}`,
        }}
      />
    </AbsoluteFill>
  );
};

const SceneView: React.FC<{props: VideoProps; tl: ReturnType<typeof useTimeline>}> = ({props, tl}) => {
  const {seg, segFrame, fps, t, segWords} = tl;
  const idx = seg.scene ?? 0;
  const scene = props.script.scenes[idx];
  const n = props.script.scenes.length;
  const p = PALETTES[(idx + 1) % PALETTES.length];
  const headline = scene?.on_screen_text ?? '';
  const hSize = fitSize(headline, 84, 54, 1.1);
  const emoji = leadingEmoji(scene?.visual_hint, '💡');
  const emojiIn = spring({frame: segFrame - 4, fps, config: {damping: 8, mass: 0.6}});
  const float = Math.sin(segFrame / 12) * 18;
  const ring = (segFrame % 45) / 45;

  return (
    <AbsoluteFill style={enterTransform(segFrame, idx % 2 ? -1 : 1)}>
      {/* compteur de scène */}
      <div
        style={{
          position: 'absolute',
          top: CONTENT.top + 14,
          left: CONTENT.left,
          fontFamily: FONT_HEAVY,
          fontWeight: 900,
          fontSize: 34,
          color: '#0a0f2c',
          background: p.accent,
          padding: '6px 20px',
          borderRadius: 40,
        }}
      >
        {idx + 1}/{n}
      </div>
      {/* titre de la scène */}
      <div
        style={{
          position: 'absolute',
          top: CONTENT.top + 90,
          left: CONTENT.left,
          width: CONTENT_W,
          display: 'flex',
          flexWrap: 'wrap',
          columnGap: hSize * 0.25,
        }}
      >
        {headline.split(/\s+/).map((w, i) => {
          const s = spring({frame: segFrame - 3 - i * 1.5, fps, config: {damping: 12, mass: 0.4}});
          return (
            <span
              key={i}
              style={{
                fontFamily: FONT_HEAVY,
                fontWeight: 900,
                fontSize: hSize,
                lineHeight: 1.12,
                textTransform: 'uppercase',
                color: 'white',
                opacity: s,
                transform: `translateY(${(1 - s) * 40}px)`,
                display: 'inline-block',
                textShadow: '0 6px 24px rgba(0,0,0,0.5)',
              }}
            >
              {w}
            </span>
          );
        })}
      </div>
      {/* visuel : emoji animé */}
      <div
        style={{
          position: 'absolute',
          left: CONTENT.left,
          width: CONTENT_W,
          top: 760,
          height: 380,
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
        }}
      >
        <div
          style={{
            position: 'absolute',
            width: 300 + ring * 200,
            height: 300 + ring * 200,
            borderRadius: '50%',
            border: `6px solid ${p.glow2}`,
            opacity: 0.6 * (1 - ring),
          }}
        />
        <div
          style={{
            position: 'absolute',
            width: 320,
            height: 320,
            borderRadius: '50%',
            background: `radial-gradient(circle, ${p.glow1}88 0%, transparent 70%)`,
          }}
        />
        <div
          style={{
            fontSize: 250,
            lineHeight: 1,
            transform: `translateY(${float}px) scale(${emojiIn}) rotate(${Math.sin(segFrame / 20) * 6}deg)`,
            filter: 'drop-shadow(0 20px 40px rgba(0,0,0,0.45))',
          }}
        >
          {emoji}
        </div>
      </div>
      {/* sous-titres mot par mot */}
      <div
        style={{
          position: 'absolute',
          left: CONTENT.left,
          width: CONTENT_W,
          top: 1180,
          height: CONTENT.bottom - 1180,
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
        }}
      >
        <Captions
          words={segWords}
          t={t}
          fps={fps}
          style={{
            fontFamily: FONT_HEAVY,
            fontWeight: 900,
            fontSize: 96,
            color: 'white',
            highlight: YELLOW,
            stroke: '#000',
            uppercase: true,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};

export const Explication: React.FC<VideoProps> = (props) => {
  useFonts(['900 80px Montserrat', '400 80px Anton']);
  const tl = useTimeline(props);
  const idx = tl.seg.kind === 'scene' ? (tl.seg.scene ?? 0) + 1 : 0;
  const p = PALETTES[idx % PALETTES.length];
  return (
    <AbsoluteFill style={{background: '#070b1c', overflow: 'hidden'}}>
      <Camera tl={tl} words={tl.segWords}>
        <TechBackground frame={tl.frame} p={p} />
        {tl.seg.kind === 'hook' ? <HookView props={props} tl={tl} /> : <SceneView props={props} tl={tl} />}
      </Camera>
      <ProgressBar
        frame={tl.frame}
        total={tl.total}
        fps={tl.fps}
        segments={props.segments}
        fill={`linear-gradient(90deg, ${YELLOW}, #ffb000)`}
        track="rgba(255,255,255,0.18)"
      />
      <SceneFlash segFrame={tl.segFrame} color="#ffffff" isFirst={tl.seg.index === 0} />
      {props.audio ? <Audio src={staticFile(props.audio)} /> : null}
      {props.showSafeZones ? <SafeZones /> : null}
    </AbsoluteFill>
  );
};
