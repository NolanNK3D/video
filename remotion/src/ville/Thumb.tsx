import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Character, fxCast, fxLook, LookCtx, poseFor} from './Character';
import {isIndoor, PlaceView, SKY} from './Places';
import {useFonts} from '../common/Overlays';
import type {VideoProps} from '../types';
import type {VilleData} from './types';

// Miniature d'un Short Rico : Rico en gros plan, choqué, les autres personnages derrière, gros texte en haut.
const INK = '#141418';
const W = 1080;
const H = 1920;

const Cam: React.FC<{pos: [number, number, number]; look: [number, number, number]}> = ({pos, look}) => {
  const {camera} = useThree();
  camera.position.set(...pos);
  (camera as unknown as {fov: number}).fov = 50;
  camera.lookAt(...look);
  camera.updateProjectionMatrix();
  return null;
};

export const Thumb: React.FC<VideoProps> = (props) => {
  useFonts(['400 80px Anton']);
  const s = props.script as unknown as {ville?: VilleData; thumb_text?: string; title_emojis?: string; title: string};
  const v = s.ville;
  const stage = v?.hook_stage;
  const cast = useMemo(() => new Map((v?.cast ?? []).map((c) => [c.id, c])), [v]);
  const rico = v?.cast[0];
  const others = (stage?.actors ?? []).filter((a) => a.id !== rico?.id && cast.get(a.id)).slice(0, 3);
  const time = stage?.time ?? 'day';
  const night = time === 'night';
  const sky = SKY[time] ?? SKY.day;
  const text = (s.thumb_text || s.title.replace(/^dans cette ville,?\s*/i, '')).toUpperCase();
  const words = text.split(' ');
  // le dernier mot (la chute) en jaune
  const head = words.slice(0, -1).join(' ');
  const last = words[words.length - 1];
  const fs = text.length > 18 ? 150 : 185;
  const xs = [-3.6, 3.8, -1.5];
  const ricoFx = stage?.actors.find((a) => a.id === 'rico')?.fx;
  return (
    <AbsoluteFill style={{background: sky}}>
      {stage && rico ? (
        <ThreeCanvas width={W} height={H} shadows gl={{antialias: true}}>
          <color attach="background" args={[sky]} />
          {isIndoor(stage.place) ? null : <fog attach="fog" args={[sky, 60, 200]} />}
          <Cam pos={[0.9, 5.3, 7.6]} look={[0, 5.0, 0]} />
          <hemisphereLight args={[night ? '#7b8fd5' : '#ffffff', night ? '#1a1a2e' : '#7aa85a', night ? 1.2 : 1.7]} />
          <ambientLight intensity={night ? 0.5 : 0.6} />
          <directionalLight position={[10, 25, 18]} intensity={night ? 1.0 : 2.8} castShadow shadow-mapSize-width={2048}
            shadow-mapSize-height={2048} shadow-camera-left={-30} shadow-camera-right={30} shadow-camera-top={30}
            shadow-camera-bottom={-30} />
          <PlaceView place={stage.place} seed={7} night={night} />
          {others.map((a, i) => (
            <group key={a.id} position={[xs[i], 0, -4.5 - i * 3]} rotation={[0, xs[i] > 0 ? -0.35 : 0.35, 0]} scale={a.scale ?? 1}>
              <Character c={cast.get(a.id)!} pose={poseFor(a.action, 0.3, 1, i)} expr={a.expr} talk={0} blink={false} t={0} cry={a.action === 'cry'} />
            </group>
          ))}
          <group position={[0, 0, 0]} rotation={[0, 0.12, 0]}>
            <LookCtx.Provider value={fxLook(ricoFx === 'ghost' ? 'none' : ricoFx)}>
              <Character c={fxCast(rico, ricoFx)} pose={{...poseFor('shocked', 0.25, 1, 0), headZ: 0.08}} expr="shocked" talk={0} blink={false} t={0} cry={false} />
            </LookCtx.Provider>
          </group>
        </ThreeCanvas>
      ) : null}
      <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0) 38%)'}} />
      <div style={{position: 'absolute', top: 170, left: 50, right: 50, textAlign: 'center', fontFamily: 'Anton, Impact, sans-serif',
        fontSize: fs, lineHeight: 1.02, color: 'white', WebkitTextStroke: `18px ${INK}`, paintOrder: 'stroke fill',
        textShadow: `0 12px 0 ${INK}`, transform: 'rotate(-3deg)'}}>
        {head ? <span>{head} </span> : null}
        <span style={{color: '#ffd84a'}}>{last}</span>
      </div>
    </AbsoluteFill>
  );
};
