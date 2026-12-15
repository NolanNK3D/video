import React from 'react';
import {AbsoluteFill} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {Character, poseFor} from './Character';
import {PlaceView} from './Places';
import type {CastMember} from './types';

// Visuels de chaîne : photo de profil (800x800) et bannière (2560x1440).
export const RICO: CastMember = {
  id: 'rico', name: 'Rico', shirt: '#2fbf71', pants: '#2d3a8c', skin: '#ffd9b3', hair: '#ff8a1e',
  hairStyle: 'spiky', accessory: 'headphones',
};
const FRIENDS: CastMember[] = [
  {id: 'a', name: 'Mina', shirt: '#ffd23f', pants: '#4a4a4a', skin: '#c98b5a', hair: '#1b1b1f', hairStyle: 'long', accessory: 'glasses'},
  {id: 'b', name: 'Max', shirt: '#ff4d4d', pants: '#1f1f2e', skin: '#8d5a3b', hair: '#1b1b1f', hairStyle: 'cap', accessory: 'none'},
  {id: 'c', name: 'Zoé', shirt: '#9d6bff', pants: '#2d3a8c', skin: '#f2c8a0', hair: '#e8b04a', hairStyle: 'bun', accessory: 'none'},
];
const FONT = 'Anton, Impact, sans-serif';
const INK = '#141418';

const Cam: React.FC<{pos: [number, number, number]; look: [number, number, number]; fov: number}> = ({pos, look, fov}) => {
  const {camera} = useThree();
  camera.position.set(...pos);
  (camera as unknown as {fov: number}).fov = fov;
  camera.lookAt(...look);
  camera.updateProjectionMatrix();
  return null;
};

const Lights = () => (
  <>
    <hemisphereLight args={['#ffffff', '#7aa85a', 1.6]} />
    <ambientLight intensity={0.55} />
    <directionalLight position={[18, 36, 22]} intensity={2.8} castShadow shadow-mapSize-width={2048} shadow-mapSize-height={2048}
      shadow-camera-left={-30} shadow-camera-right={30} shadow-camera-top={30} shadow-camera-bottom={-30} />
  </>
);

export const Avatar: React.FC = () => (
  <AbsoluteFill style={{background: 'radial-gradient(circle at 50% 45%, #ffe27a 0%, #ffb02e 70%)'}}>
    <ThreeCanvas width={800} height={800} shadows gl={{antialias: true, alpha: true}}>
      <Cam pos={[1.2, 4.9, 5.6]} look={[0, 4.35, 0]} fov={40} />
      <Lights />
      <group rotation={[0, 0.18, 0]}>
        <Character c={RICO} pose={{...poseFor('wave', 0.18, 1, 0), headZ: -0.08}} expr="happy" talk={0.75} blink={false} t={0} cry={false} />
      </group>
    </ThreeCanvas>
  </AbsoluteFill>
);

export const Banner: React.FC<{tagline?: string}> = ({tagline}) => (
  <AbsoluteFill style={{background: '#8fd3ff'}}>
    <ThreeCanvas width={2560} height={1440} shadows gl={{antialias: true}}>
      <color attach="background" args={['#8fd3ff']} />
      <Cam pos={[0, 7.5, 30]} look={[0, 5.5, 0]} fov={34} />
      <Lights />
      <PlaceView place="street" seed={12} night={false} />
      <group position={[-17, 0, 0]} rotation={[0, 0.35, 0]}>
        <Character c={FRIENDS[0]} pose={poseFor('jump', 0.3, 1, 0)} expr="happy" talk={0} blink={false} t={0} cry={false} />
      </group>
      <group position={[-24, 0, 2]} rotation={[0, 0.4, 0]} scale={0.6}>
        <Character c={FRIENDS[2]} pose={poseFor('shocked', 0.3, 1, 0)} expr="shocked" talk={0} blink={false} t={0} cry={false} />
      </group>
      <group position={[-10, 0, 3]} rotation={[0, 0.25, 0]} scale={1.25}>
        <Character c={RICO} pose={poseFor('wave', 0.15, 1, 0)} expr="happy" talk={0.8} blink={false} t={0} cry={false} />
      </group>
      <group position={[16, 0, 0]} rotation={[0, -0.35, 0]} scale={1.9}>
        <Character c={FRIENDS[1]} pose={poseFor('laugh', 0.2, 1, 0)} expr="happy" talk={0} blink={false} t={0} cry={false} />
      </group>
    </ThreeCanvas>
    {/* zone sûre YouTube (visible sur tous les écrans) : 1546x423 au centre */}
    <div style={{position: 'absolute', left: 507, top: 520, width: 1546, textAlign: 'center'}}>
      <div style={{fontFamily: FONT, fontSize: 190, lineHeight: 1, color: 'white', WebkitTextStroke: `22px ${INK}`, paintOrder: 'stroke fill', textShadow: `0 12px 0 ${INK}`}}>
        RICO CUBIK
      </div>
    </div>
    <div style={{position: 'absolute', left: 507, top: 745, width: 1546, display: 'flex', justifyContent: 'center'}}>
      <div style={{fontFamily: FONT, fontSize: 64, color: INK, background: '#ffd23f', border: `8px solid ${INK}`, borderRadius: 28, padding: '10px 40px', boxShadow: `0 10px 0 ${INK}`}}>
        {tagline ?? "HISTOIRES · DÉFIS · VILLES ABSURDES"}
      </div>
    </div>
  </AbsoluteFill>
);
