import React, {useMemo} from 'react';
import {AbsoluteFill, Audio, interpolate, spring, staticFile} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';
import {Captions} from '../common/Captions';
import {SafeZones, SceneFlash, useFonts} from '../common/Overlays';
import {useTimeline} from '../common/timeline';
import {H, W} from '../common/layout';
import type {VideoProps} from '../types';
import {Character, CHAR_HEIGHT, fxCast, fxLook, fxPose, LookCtx, poseFor} from './Character';
import {isIndoor, PlaceView, SKY} from './Places';
import {PropOverlay, Rain} from './Props';
import type {Actor, CastMember, Shot, Stage, VilleData} from './types';

const FONT = 'Anton, Impact, sans-serif';
const INK = '#141418';
const SHOT_S = 2.6; // durée d'un sous-plan avant la "coupe" suivante
const FOV = 50;

type Placed = {actor: Actor; c: CastMember; x: number; scale: number};

/** Place les acteurs côte à côte, centrés, en tenant compte de leur taille. */
const layout = (stage: Stage, cast: Map<string, CastMember>): Placed[] => {
  const list = stage.actors
    .map((a) => ({actor: a, c: cast.get(a.id)!, scale: Math.max(0.25, Math.min(4, a.scale ?? 1))}))
    .filter((p) => p.c)
    .slice(0, 4);
  const widths = list.map((p) => 3.4 * p.scale + 1.6);
  const total = widths.reduce((a, b) => a + b, 0);
  let x = -total / 2;
  return list.map((p, i) => {
    const cx = x + widths[i] / 2;
    x += widths[i];
    return {...p, x: cx};
  });
};

type Cam = {pos: THREE.Vector3; target: THREE.Vector3};

/** Position de caméra pour un type de plan, autour du personnage visé. */
const cameraFor = (shot: Shot, placed: Placed[], focus: Placed | undefined, k: number, u: number, seed: number, yOff = 0): Cam => {
  const f = focus ?? placed[0];
  const s = f ? f.scale : 1;
  const headY = (f ? CHAR_HEIGHT * 0.87 * s : 5) + 0.2 + yOff * s;
  const fx = f ? f.x : 0;
  const side = (k + seed) % 2 ? 1 : -1;
  const orbit = (u - 0.5) * 0.18 * side; // léger travelling pendant le plan
  const push = 1 - u * 0.08; // zoom lent
  const groupW = placed.length ? Math.abs(placed[placed.length - 1].x - placed[0].x) + 5 : 6;
  const maxH = Math.max(...placed.map((p) => p.scale * CHAR_HEIGHT), CHAR_HEIGHT);
  let dist: number;
  let camY: number;
  let tgt: THREE.Vector3;
  switch (shot) {
    case 'close':
      dist = 8 * s * push;
      camY = headY + 0.3 * s;
      tgt = new THREE.Vector3(fx, headY - 0.5 * s, 0);
      break;
    case 'medium':
      dist = 15 * s * push;
      camY = headY * 0.85;
      tgt = new THREE.Vector3(fx, headY * 0.62, 0);
      break;
    case 'low':
      dist = 13 * s * push;
      camY = 0.9;
      tgt = new THREE.Vector3(fx, headY * 0.85, 0);
      break;
    case 'top':
      dist = 16 * s * push;
      camY = headY + 12 * s;
      tgt = new THREE.Vector3(fx, 0.5, 0);
      break;
    default: {
      // plan large : tout le groupe dans le cadre (le cadre vertical est étroit)
      const needW = (groupW / 2 + 2) / Math.tan(((FOV / 2) * Math.PI) / 180) / (W / H);
      const needH = (maxH * 1.25) / Math.tan(((FOV / 2) * Math.PI) / 180);
      dist = Math.max(20, needW, needH) * push;
      camY = Math.max(5, maxH * 0.55);
      const cx = placed.length ? (placed[0].x + placed[placed.length - 1].x) / 2 : 0;
      tgt = new THREE.Vector3(cx, maxH * 0.55, 0);
    }
  }
  const ang = orbit + (shot === 'wide' ? 0 : side * 0.22);
  // plan large : décale le cadre vers le haut (personnages sous le titre du hook) ;
  // plans serrés : visage au centre, sous-titre sur le torse (comme les chaînes qui marchent)
  const lift = dist * (shot === 'close' ? -0.02 : shot === 'medium' ? 0.08 : 0.17);
  tgt.y += lift;
  const pos = new THREE.Vector3(tgt.x + Math.sin(ang) * dist, camY + lift, Math.cos(ang) * dist);
  return {pos, target: tgt};
};

/** Suite des plans d'une scène : on alterne le plan demandé et des variantes, toutes les ~2,6 s. */
const shotSequence = (stage: Stage, k: number): {shot: Shot; focusIdx: number} => {
  const base = stage.shot;
  const variants: Shot[] =
    base === 'wide' ? ['wide', 'medium', 'close'] : base === 'close' ? ['close', 'medium', 'close'] : [base, 'close', 'wide'];
  return {shot: variants[k % variants.length], focusIdx: k};
};

const CameraRig: React.FC<{cam: Cam; shake: number}> = ({cam, shake}) => {
  const {camera} = useThree();
  camera.position.copy(cam.pos);
  camera.position.x += shake * Math.sin(cam.pos.z * 37);
  camera.position.y += shake * Math.cos(cam.pos.x * 23);
  (camera as THREE.PerspectiveCamera).fov = FOV;
  (camera as THREE.PerspectiveCamera).near = 0.1;
  (camera as THREE.PerspectiveCamera).far = 600;
  camera.lookAt(cam.target);
  (camera as THREE.PerspectiveCamera).updateProjectionMatrix();
  return null;
};

/** Projection d'un point 3D vers l'écran (pour les étiquettes en HTML). */
const project = (cam: Cam, p: THREE.Vector3) => {
  const c = new THREE.PerspectiveCamera(FOV, W / H, 0.1, 600);
  c.position.copy(cam.pos);
  c.lookAt(cam.target);
  c.updateMatrixWorld();
  c.updateProjectionMatrix();
  const v = p.clone().project(c);
  return {x: ((v.x + 1) / 2) * W, y: ((1 - v.y) / 2) * H, visible: v.z < 1};
};

const Label: React.FC<{text: string; color?: string; x: number; y: number; pop: number}> = ({text, color, x, y, pop}) => (
  <div
    style={{
      position: 'absolute',
      left: x,
      top: y,
      transform: `translate(-50%, -100%) scale(${pop})`,
      transformOrigin: '50% 100%',
      fontFamily: FONT,
      fontSize: 92,
      lineHeight: 1,
      color: 'white',
      background: color ?? '#ff3b5c',
      padding: '14px 32px 18px',
      borderRadius: 28,
      border: `7px solid ${INK}`,
      boxShadow: `0 10px 0 ${INK}`,
      whiteSpace: 'nowrap',
      WebkitTextStroke: `10px ${INK}`,
      paintOrder: 'stroke fill',
    }}
  >
    {text}
  </div>
);

const TitleBanner: React.FC<{text: string; horror?: boolean}> = ({text, horror}) => (
  <div style={{position: 'absolute', top: 270, left: 60, right: 150, textAlign: 'center'}}>
    <span
      style={{
        fontFamily: FONT,
        fontSize: text.length > 40 ? 74 : 86,
        lineHeight: 1.1,
        color: horror ? '#f2eee6' : 'white',
        textTransform: 'uppercase',
        WebkitTextStroke: `14px ${horror ? '#000' : INK}`,
        paintOrder: 'stroke fill',
        textShadow: horror ? '0 0 26px rgba(255,20,20,0.75), 0 8px 0 #000' : `0 8px 0 ${INK}`,
      }}
    >
      {text}
    </span>
  </div>
);

/** Grain + lignes VHS + horodatage (format Minuit 3D). */
const Vhs: React.FC<{frame: number}> = ({frame}) => {
  const seed = frame % 7;
  const glitch = frame % 97 < 3;
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <svg width={W} height={H} style={{position: 'absolute', opacity: 0.16, mixBlendMode: 'screen'}}>
        <filter id={`g${seed}`}>
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={seed} />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width={W} height={H} filter={`url(#g${seed})`} />
      </svg>
      <AbsoluteFill style={{background: 'repeating-linear-gradient(0deg, rgba(0,0,0,0.22) 0px, rgba(0,0,0,0.22) 2px, rgba(0,0,0,0) 3px, rgba(0,0,0,0) 6px)'}} />
      {glitch ? <div style={{position: 'absolute', left: 0, right: 0, top: (frame * 53) % H, height: 60, background: 'rgba(255,255,255,0.08)', transform: 'translateX(14px)'}} /> : null}
      <div style={{position: 'absolute', left: 70, bottom: 330, fontFamily: 'monospace', fontSize: 40, color: 'rgba(255,255,255,0.7)', letterSpacing: 2}}>
        {frame % 60 < 30 ? '● REC' : '  REC'}  03:{String(13 + Math.floor(frame / 1800)).padStart(2, '0')}:{String(Math.floor(frame / 30) % 60).padStart(2, '0')}
      </div>
    </AbsoluteFill>
  );
};

/** Carte de vote à la fin d'un épisode : « A ou B ? Réponds en commentaire ». */
const ChoiceCard: React.FC<{choices?: string[]; pop: number}> = ({choices, pop}) => {
  if (!choices || choices.length < 2) return null;
  return (
    <div style={{position: 'absolute', top: 330, left: 70, right: 150, transform: `scale(${pop})`, transformOrigin: '50% 0%', display: 'flex', flexDirection: 'column', gap: 26, alignItems: 'center'}}>
      <div style={{fontFamily: FONT, fontSize: 72, color: '#ff2b2b', textShadow: '0 0 20px rgba(255,0,0,0.7), 0 6px 0 #000', WebkitTextStroke: '10px #000', paintOrder: 'stroke fill'}}>TU CHOISIS 👇</div>
      {choices.slice(0, 2).map((c, i) => (
        <div key={i} style={{fontFamily: 'Montserrat, sans-serif', fontWeight: 900, fontSize: 50, color: 'white', background: 'rgba(10,10,14,0.88)', border: `5px solid ${i ? '#3b8bff' : '#ff2b2b'}`, borderRadius: 26, padding: '18px 30px', width: '100%', textAlign: 'center', lineHeight: 1.15}}>
          <span style={{color: i ? '#3b8bff' : '#ff2b2b'}}>{i ? 'B' : 'A'}</span> · {c}
        </div>
      ))}
      <div style={{fontFamily: 'Montserrat, sans-serif', fontWeight: 900, fontSize: 44, color: '#f4f1ea', textShadow: '0 4px 0 #000'}}>Écris A ou B en commentaire</div>
    </div>
  );
};

export const Ville: React.FC<VideoProps> = (props) => {
  useFonts(['400 80px Anton', '900 80px Montserrat']);
  const tl = useTimeline(props);
  const data = (props.script as unknown as {ville?: VilleData}).ville;
  const castMap = useMemo(() => new Map((data?.cast ?? []).map((c) => [c.id, c])), [data]);
  const isHook = tl.seg.kind === 'hook';
  const idx = tl.seg.scene ?? 0;
  const stage: Stage | undefined = isHook
    ? data?.hook_stage
    : ((props.script.scenes[idx] as unknown as {stage?: Stage})?.stage ?? data?.hook_stage);
  const segT = Math.max(0, tl.t - tl.seg.scene_start);
  const segDur = Math.max(0.5, tl.seg.scene_end - tl.seg.scene_start);
  const k = Math.floor(segT / SHOT_S);
  const u = (segT - k * SHOT_S) / SHOT_S;
  const seed = (tl.seg.index * 7 + 3) % 97;

  const placed = stage ? layout(stage, castMap) : [];
  const focusDefault = placed.findIndex((p) => p.actor.id === stage?.focus);
  const seq = stage ? shotSequence(stage, k) : {shot: 'wide' as Shot, focusIdx: 0};
  // le plan rapproché alterne entre les personnages, en commençant par celui visé
  const fIdx = placed.length ? ((focusDefault >= 0 ? focusDefault : 0) + (seq.shot === 'wide' ? 0 : Math.floor(k / 2))) % placed.length : 0;
  const fp = placed[fIdx];
  const fy = fp ? Math.min(0, poseFor(fp.actor.action, segT, segDur, fIdx * 1.7).y) : 0;
  const cam = cameraFor(seq.shot, placed, fp, k, u, seed, fy);
  const shake = isHook && segT < 0.6 ? (0.6 - segT) * 0.5 : 0;

  // le narrateur est le premier personnage du casting : il "parle" quand un mot est prononcé
  const speaking = props.words.some((w) => tl.t >= w.start && tl.t <= w.end);
  const talk = speaking ? 0.4 + 0.6 * Math.abs(Math.sin(tl.t * 22)) : 0;
  const narrator = data?.cast[0]?.id;
  const horror = !!(props.script as unknown as {horreur?: boolean}).horreur;
  const night = horror || stage?.time === 'night';
  const sky = horror ? '#04050a' : SKY[stage?.time ?? 'day'] ?? SKY.day;
  const indoor = stage ? isIndoor(stage.place) : false;
  // lampe torche qui vacille (bruit pseudo-aléatoire par image, coupures brèves)
  const fl = Math.sin(tl.frame * 0.9) * Math.sin(tl.frame * 2.3 + 1) * Math.sin(tl.frame * 0.37);
  const torch = (tl.frame % 173 < 4 || tl.frame % 311 < 2 ? 0.15 : 1) * (0.85 + 0.15 * fl);
  const hand = horror ? 0.06 : 0; // caméra portée

  return (
    <AbsoluteFill style={{background: sky, overflow: 'hidden'}}>
      {stage ? (
        <ThreeCanvas width={W} height={H} shadows gl={{antialias: true}} camera={{fov: FOV, position: [0, 6, 20]}}>
          <color attach="background" args={[sky]} />
          {horror ? <fog attach="fog" args={[sky, 16, 95]} /> : indoor ? null : <fog attach="fog" args={[sky, 90, 260]} />}
          <CameraRig cam={cam} shake={shake + hand * Math.sin(tl.t * 1.7)} />
          <hemisphereLight args={[horror ? '#2a3550' : night ? '#5b6fb5' : '#ffffff', horror ? '#000000' : night ? '#1a1a2e' : '#7aa85a', horror ? 0.55 : night ? 0.9 : 1.6]} />
          <ambientLight intensity={horror ? 0.06 : night ? 0.35 : 0.55} />
          {horror ? (
            <spotLight
              position={[cam.pos.x + 1.2, cam.pos.y - 0.6, cam.pos.z]}
              target-position={[cam.target.x, cam.target.y, cam.target.z]}
              angle={0.42}
              penumbra={0.55}
              decay={0.7}
              distance={70}
              intensity={14 * torch}
              color="#fff1cf"
            />
          ) : null}
          <directionalLight
            position={[18, 36, 22]}
            intensity={horror ? 0.45 : night ? 0.6 : stage.time === 'sunset' ? 2.2 : 2.8}
            color={horror ? '#7f95c8' : stage.time === 'sunset' ? '#ffc48a' : '#ffffff'}
            castShadow
            shadow-mapSize-width={1024}
            shadow-mapSize-height={1024}
            shadow-camera-left={-30}
            shadow-camera-right={30}
            shadow-camera-top={30}
            shadow-camera-bottom={-30}
            shadow-camera-far={120}
            shadow-bias={-0.0005}
          />
          <PlaceView place={stage.place} seed={seed} night={night} dark={horror} />
          {placed.map((p, i) => {
            const pose = fxPose(poseFor(p.actor.action, segT, segDur, i * 1.7), p.actor.fx, segT);
            const blink = (tl.frame + i * 23) % 97 < 3;
            return (
              <group key={`${p.actor.id}-${i}`} position={[p.x, 0, 0]} scale={p.scale}>
                <LookCtx.Provider value={fxLook(p.actor.fx)}>
                <Character
                  c={fxCast(p.c, p.actor.fx)}
                  pose={pose}
                  expr={p.actor.expr}
                  talk={p.actor.id === narrator ? talk : 0}
                  blink={blink}
                  t={segT}
                  cry={p.actor.action === 'cry'}
                />
                </LookCtx.Provider>
              </group>
            );
          })}
        </ThreeCanvas>
      ) : null}

      {/* étiquettes au-dessus des têtes (décalées en hauteur si elles se chevauchent) */}
      {(() => {
        const labs = placed
          .map((p, i) => {
            if (!p.actor.label || (horror && tl.seg.index === props.segments.length - 1) || (stage?.prop && stage.prop.kind !== 'none' && !!(stage.prop.title || stage.prop.text))) return null; // pas d'étiquette sous un objet-texte // pas d'étiquette sous la carte de vote
            const pose = fxPose(poseFor(p.actor.action, segT, segDur, i * 1.7), p.actor.fx, segT);
            const pt = project(cam, new THREE.Vector3(p.x + pose.dx * p.scale, (CHAR_HEIGHT + 0.5 + pose.y) * p.scale, pose.dz * p.scale));
            if (!pt.visible || pt.y < 380 || pt.x < 60 || pt.x > W - 60) return null;
            const w = p.actor.label.length * 48 + 90; // largeur approximative (Anton 92 px)
            return {i, text: p.actor.label, color: p.actor.labelColor, x: pt.x, y: Math.min(pt.y, 1080), w};
          })
          .filter((l): l is NonNullable<typeof l> => l !== null)
          .sort((a, b) => a.x - b.x);
        const placedL: {x: number; y: number; w: number}[] = [];
        for (const l of labs) {
          // remonte l'étiquette tant qu'elle touche une étiquette déjà posée
          for (let k = 0; k < 4 && placedL.some((o) => Math.abs(o.x - l.x) < (o.w + l.w) / 2 && Math.abs(o.y - l.y) < 120); k++) l.y -= 125;
          l.x = Math.max(l.w / 2 + 20, Math.min(W - l.w / 2 - 20, l.x));
          placedL.push(l);
        }
        return labs.map((l) => {
          const pop = spring({frame: tl.segFrame - 6 - l.i * 4, fps: tl.fps, config: {damping: 9, mass: 0.5, stiffness: 170}});
          return <Label key={l.i} text={l.text} color={l.color} x={l.x} y={l.y} pop={pop} />;
        });
      })()}

      <AbsoluteFill style={{background: horror
        ? 'radial-gradient(ellipse 75% 60% at 50% 45%, rgba(0,0,0,0) 35%, rgba(0,0,0,0.85) 100%)'
        : 'radial-gradient(ellipse 85% 70% at 50% 48%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.38) 100%)'}} />
      {horror ? <Vhs frame={tl.frame} /> : null}
      {!horror && stage?.weather === 'rain' ? <Rain frame={tl.frame} /> : null}
      <PropOverlay p={stage?.prop} f={tl.segFrame - 3} fps={tl.fps} />
      {isHook ? <TitleBanner text={props.script.title} horror={horror} /> : null}
      {horror && !isHook && tl.seg.index === props.segments.length - 1 ? <ChoiceCard choices={(props.script as unknown as {choix?: string[]}).choix} pop={spring({frame: tl.segFrame - 4, fps: tl.fps, config: {damping: 12}})} /> : null}
      <div
        style={{
          position: 'absolute',
          left: 60,
          right: 140,
          top: horror ? 1300 : stage?.prop?.kind === 'loi' ? 1420 : 900,
          height: 180,
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          transform: `translateY(${interpolate(spring({frame: tl.segFrame, fps: tl.fps}), [0, 1], [20, 0])}px)`,
        }}
      >
        <Captions
          words={tl.segWords}
          t={tl.t}
          fps={tl.fps}
          style={{
            // style des chaînes « Dans cette ville » qui marchent : un mot à la fois, jaune, minuscules
            fontFamily: 'Montserrat, sans-serif',
            fontWeight: 900,
            fontSize: horror ? 88 : 100,
            color: horror ? '#f4f1ea' : '#ffffff',
            highlight: horror ? '#ff2b2b' : '#ffffff',
            stroke: INK,
            uppercase: false,
            maxWords: 1,
            maxChars: 30,
          }}
        />
      </div>
      <SceneFlash segFrame={tl.segFrame} color={horror ? '#000000' : '#ffffff'} isFirst={tl.seg.index === 0} />
      {props.audio ? <Audio src={staticFile(props.audio)} /> : null}
      {props.showSafeZones ? <SafeZones /> : null}
    </AbsoluteFill>
  );
};
