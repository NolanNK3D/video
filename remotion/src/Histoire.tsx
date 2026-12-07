import React from 'react';
import {AbsoluteFill, Audio, interpolate, random, spring, staticFile} from 'remotion';
import {Camera} from './common/Camera';
import {Captions} from './common/Captions';
import {CONTENT, CONTENT_W, H, W, fitSize, leadingEmoji} from './common/layout';
import {ProgressBar, SafeZones, SceneFlash, enterTransform, useFonts} from './common/Overlays';
import {useTimeline} from './common/timeline';
import type {VideoProps} from './types';

const SERIF = '"Playfair Display", Georgia, serif';
const SANS = 'Montserrat, sans-serif';
const CREAM = '#F7E9CF';
const AMBER = '#FFB000';

// Teinte de fond par scène : sépia, rouge sombre, bleu nuit, vert bouteille…
const TONES = [
  ['#140b06', '#3d1f10'],
  ['#120806', '#4a160f'],
  ['#060a14', '#1c2a44'],
  ['#0a120a', '#24391f'],
  ['#140d04', '#4a3110'],
];

const CinemaBackground: React.FC<{frame: number; tone: string[]; chapter: number | null}> = ({
  frame,
  tone,
  chapter,
}) => {
  const lightX = 50 + Math.sin(frame / 70) * 18;
  const lightY = 38 + Math.cos(frame / 90) * 8;
  const flicker = 0.94 + random(`f${Math.floor(frame / 2)}`) * 0.08;
  return (
    <AbsoluteFill style={{background: tone[0]}}>
      <AbsoluteFill
        style={{
          background: `radial-gradient(ellipse 75% 55% at ${lightX}% ${lightY}%, ${tone[1]} 0%, ${tone[0]} 75%)`,
          opacity: flicker,
        }}
      />
      {chapter !== null ? (
        <div
          style={{
            position: 'absolute',
            right: 140,
            top: 560,
            fontFamily: SERIF,
            fontStyle: 'italic',
            fontWeight: 900,
            fontSize: 620,
            lineHeight: 1,
            color: 'transparent',
            WebkitTextStroke: `3px ${CREAM}`,
            opacity: 0.08,
            transform: `translateY(${-frame * 0.4}px)`,
          }}
        >
          {String(chapter).padStart(2, '0')}
        </div>
      ) : null}
      {/* poussières en suspension */}
      {new Array(40).fill(0).map((_, i) => {
        const x = (random(`x${i}`) * W + Math.sin(frame / 40 + i) * 30 + frame * (random(`v${i}`) - 0.5)) % W;
        const y = (((random(`y${i}`) * H - frame * (0.3 + random(`s${i}`))) % H) + H) % H;
        const s = 2 + random(`z${i}`) * 5;
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: x,
              top: y,
              width: s,
              height: s,
              borderRadius: '50%',
              background: CREAM,
              opacity: 0.1 + 0.4 * random(`o${i}-${Math.floor(frame / 6)}`),
            }}
          />
        );
      })}
      {/* rayures de pellicule */}
      {random(`r${Math.floor(frame / 3)}`) > 0.6 ? (
        <div
          style={{
            position: 'absolute',
            left: random(`rx${Math.floor(frame / 3)}`) * W,
            top: 0,
            width: 2,
            height: H,
            background: CREAM,
            opacity: 0.12,
          }}
        />
      ) : null}
      {/* grain */}
      <svg width={W} height={H} style={{position: 'absolute', opacity: 0.13, mixBlendMode: 'overlay'}}>
        <filter id="grain">
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={frame % 12} />
        </filter>
        <rect width="100%" height="100%" filter="url(#grain)" />
      </svg>
      {/* vignette */}
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 45%, transparent 45%, rgba(0,0,0,0.75) 100%)'}} />
    </AbsoluteFill>
  );
};

const HookView: React.FC<{props: VideoProps; tl: ReturnType<typeof useTimeline>}> = ({props, tl}) => {
  const {segFrame, fps, t, segWords} = tl;
  const hook = props.script.hook;
  const size = fitSize(hook, 116, 78, 1.3);
  const words = segWords.length ? segWords.map((w) => w.word) : hook.split(/\s+/);
  let active = -1;
  segWords.forEach((w, i) => {
    if (w.start <= t) active = i;
  });
  const rule = interpolate(segFrame, [0, 14], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const zoom = interpolate(segFrame, [0, 90], [1.06, 1], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill
      style={{
        left: CONTENT.left,
        width: CONTENT_W,
        top: CONTENT.top,
        height: CONTENT.bottom - CONTENT.top,
        justifyContent: 'center',
        alignItems: 'center',
        transform: `scale(${zoom})`,
      }}
    >
      <div style={{width: CONTENT_W * 0.7 * rule, height: 4, background: AMBER, marginBottom: 50}} />
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'center',
          columnGap: size * 0.24,
          maxWidth: CONTENT_W / 1.08, // reste dans la zone même au zoom maximal
        }}
      >
        {words.map((w, i) => {
          const f = segFrame - i * 2;
          const k = interpolate(f, [0, 6], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          return (
            <span
              key={i}
              style={{
                fontFamily: SERIF,
                fontStyle: 'italic',
                fontWeight: 900,
                fontSize: size,
                lineHeight: 1.12,
                color: i === active ? AMBER : CREAM,
                opacity: k,
                filter: `blur(${(1 - k) * 12}px)`,
                transform: `translateY(${(1 - k) * 30}px)`,
                display: 'inline-block',
                textShadow: '0 8px 30px rgba(0,0,0,0.8)',
              }}
            >
              {w}
            </span>
          );
        })}
      </div>
      <div style={{width: CONTENT_W * 0.7 * rule, height: 4, background: AMBER, marginTop: 50}} />
    </AbsoluteFill>
  );
};

const SceneView: React.FC<{props: VideoProps; tl: ReturnType<typeof useTimeline>}> = ({props, tl}) => {
  const {seg, segFrame, fps, t, segWords} = tl;
  const idx = seg.scene ?? 0;
  const scene = props.script.scenes[idx];
  const headline = scene?.on_screen_text ?? '';
  const hSize = fitSize(headline, 88, 56, 1.1);
  const emoji = leadingEmoji(scene?.visual_hint, '📜');
  const medal = spring({frame: segFrame - 5, fps, config: {damping: 14, mass: 0.7}});
  const kenBurns = 1 + (segFrame / fps) * 0.008;
  const labelIn = interpolate(segFrame, [0, 8], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

  return (
    <AbsoluteFill style={enterTransform(segFrame, -1)}>
      <AbsoluteFill style={{transform: `scale(${kenBurns})`}}>
        <div
          style={{
            position: 'absolute',
            top: CONTENT.top + 20,
            left: CONTENT.left,
            fontFamily: SANS,
            fontWeight: 700,
            fontSize: 34,
            letterSpacing: 10 * labelIn,
            color: AMBER,
            opacity: labelIn,
          }}
        >
          CHAPITRE {idx + 1}
        </div>
        <div
          style={{
            position: 'absolute',
            top: CONTENT.top + 80,
            left: CONTENT.left,
            width: CONTENT_W,
            display: 'flex',
            flexWrap: 'wrap',
            columnGap: hSize * 0.24,
          }}
        >
          {headline.split(/\s+/).map((w, i) => {
            const k = interpolate(segFrame - 4 - i * 2, [0, 7], [0, 1], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
            });
            return (
              <span
                key={i}
                style={{
                  fontFamily: SERIF,
                  fontWeight: 900,
                  fontSize: hSize,
                  lineHeight: 1.12,
                  color: CREAM,
                  opacity: k,
                  filter: `blur(${(1 - k) * 10}px)`,
                  display: 'inline-block',
                  textShadow: '0 6px 24px rgba(0,0,0,0.7)',
                }}
              >
                {w}
              </span>
            );
          })}
        </div>
        {/* médaillon + emoji */}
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
              width: 360,
              height: 360,
              borderRadius: '50%',
              border: `4px dashed ${AMBER}`,
              opacity: 0.55 * medal,
              transform: `rotate(${segFrame * 0.6}deg) scale(${medal})`,
            }}
          />
          <div
            style={{
              position: 'absolute',
              width: 300,
              height: 300,
              borderRadius: '50%',
              background: 'radial-gradient(circle, rgba(255,176,0,0.25) 0%, rgba(0,0,0,0.4) 70%)',
              border: `3px solid ${CREAM}55`,
              transform: `scale(${medal})`,
            }}
          />
          <div
            style={{
              fontSize: 200,
              lineHeight: 1,
              transform: `scale(${medal}) translateY(${Math.sin(segFrame / 15) * 10}px)`,
              filter: 'sepia(0.35) drop-shadow(0 16px 30px rgba(0,0,0,0.6))',
            }}
          >
            {emoji}
          </div>
        </div>
      </AbsoluteFill>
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
            fontFamily: SANS,
            fontWeight: 900,
            fontSize: 90,
            color: '#FFF6E6',
            highlight: '#1a0d05',
            highlightBg: AMBER,
            stroke: '#1a0d05',
          }}
        />
      </div>
    </AbsoluteFill>
  );
};

export const Histoire: React.FC<VideoProps> = (props) => {
  useFonts(['900 80px Montserrat', '700 80px Montserrat', '900 80px "Playfair Display"', 'italic 900 80px "Playfair Display"']);
  const tl = useTimeline(props);
  const sceneIdx = tl.seg.kind === 'scene' ? (tl.seg.scene ?? 0) : null;
  const tone = TONES[(sceneIdx === null ? 0 : sceneIdx + 1) % TONES.length];
  return (
    <AbsoluteFill style={{background: '#0d0704', overflow: 'hidden'}}>
      <Camera tl={tl} words={tl.segWords}>
        <CinemaBackground frame={tl.frame} tone={tone} chapter={sceneIdx === null ? null : sceneIdx + 1} />
        {tl.seg.kind === 'hook' ? <HookView props={props} tl={tl} /> : <SceneView props={props} tl={tl} />}
      </Camera>
      <ProgressBar
        frame={tl.frame}
        total={tl.total}
        fps={tl.fps}
        segments={props.segments}
        fill={AMBER}
        track="rgba(247,233,207,0.18)"
      />
      <SceneFlash segFrame={tl.segFrame} color="#ffcf8a" isFirst={tl.seg.index === 0} />
      {props.audio ? <Audio src={staticFile(props.audio)} /> : null}
      {props.showSafeZones ? <SafeZones /> : null}
    </AbsoluteFill>
  );
};
