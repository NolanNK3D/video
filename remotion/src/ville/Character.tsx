import React, {useMemo} from 'react';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import type {Action, CastMember, Expr, Fx} from './types';

// Personnage "en blocs" (design original) : pieds à y = 0, hauteur ~5,6 unités à l'échelle 1.
const HEAD_Y = 4.85;
const BLACK = '#1b1b1f';

const geoCache: Record<string, RoundedBoxGeometry> = {};
const rounded = (w: number, h: number, d: number, r: number) => {
  const k = `${w}_${h}_${d}_${r}`;
  if (!geoCache[k]) geoCache[k] = new RoundedBoxGeometry(w, h, d, 3, r);
  return geoCache[k];
};

export const LookCtx = React.createContext<{opacity: number; metal: number; glow?: boolean}>({opacity: 1, metal: 0});

const Mat: React.FC<{color: string; emissive?: string}> = ({color, emissive}) => {
  const look = React.useContext(LookCtx);
  return (
    <meshStandardMaterial
      color={color}
      roughness={look.metal ? 0.3 : 0.75}
      metalness={look.metal}
      emissive={emissive ?? '#000000'}
      transparent={look.opacity < 1}
      opacity={look.opacity}
      depthWrite={look.opacity >= 1}
    />
  );
};

const Box: React.FC<{
  size: [number, number, number];
  pos?: [number, number, number];
  rot?: [number, number, number];
  color: string;
  round?: number;
  shadow?: boolean;
}> = ({size, pos, rot, color, round, shadow = true}) => (
  <mesh
    position={pos}
    rotation={rot}
    castShadow={shadow}
    receiveShadow={shadow}
    geometry={round ? rounded(size[0], size[1], size[2], round) : undefined}
  >
    {round ? null : <boxGeometry args={size} />}
    <Mat color={color} />
  </mesh>
);

export type Pose = {
  armL: [number, number, number];
  armR: [number, number, number];
  legL: number;
  legR: number;
  y: number; // saut / assis
  rotX: number; // basculement du corps (chute)
  rotY: number;
  rotZ: number;
  headX: number;
  headZ: number;
  dx: number;
  dz: number;
};

const P0: Pose = {armL: [0, 0, 0.08], armR: [0, 0, -0.08], legL: 0, legR: 0, y: 0, rotX: 0, rotY: 0, rotZ: 0, headX: 0, headZ: 0, dx: 0, dz: 0};

/** Pose du personnage pour une action, t = secondes depuis le début du plan. */
export const poseFor = (action: Action, t: number, dur: number, phase: number): Pose => {
  const p: Pose = {...P0, armL: [...P0.armL], armR: [...P0.armR]};
  const s = Math.sin;
  const breathe = s(t * 2.2 + phase) * 0.03;
  p.y = breathe;
  p.headZ = s(t * 1.3 + phase) * 0.04;
  switch (action) {
    case 'walk':
    case 'run': {
      const f = action === 'run' ? 11 : 7;
      const a = action === 'run' ? 0.95 : 0.6;
      p.legL = s(t * f + phase) * a;
      p.legR = -p.legL;
      p.armL = [-p.legL * 0.9, 0, 0.08];
      p.armR = [p.legL * 0.9, 0, -0.08];
      p.y = Math.abs(s(t * f + phase)) * (action === 'run' ? 0.35 : 0.15);
      // avance vers la caméra pendant le plan
      const span = action === 'run' ? 9 : 5;
      p.dz = -span / 2 + Math.min(1, t / Math.max(dur, 0.5)) * span;
      p.rotX = action === 'run' ? 0.15 : 0.04;
      break;
    }
    case 'jump': {
      const k = (t * 1.6 + phase) % 1;
      p.y = Math.max(0, s(k * Math.PI)) * 3.2;
      p.armL = [-2.8, 0, 0.3];
      p.armR = [-2.8, 0, -0.3];
      p.legL = p.y > 0.2 ? -0.5 : 0;
      p.legR = p.y > 0.2 ? 0.3 : 0;
      break;
    }
    case 'dance': {
      const b = t * 6 + phase;
      p.armL = [-2.6 + s(b) * 0.5, 0, 0.5 + s(b) * 0.3];
      p.armR = [-2.6 - s(b) * 0.5, 0, -0.5 + s(b) * 0.3];
      p.rotY = s(b * 0.5) * 0.5;
      p.rotZ = s(b) * 0.12;
      p.y = Math.abs(s(b)) * 0.4;
      p.legL = s(b) * 0.3;
      p.legR = -s(b) * 0.3;
      break;
    }
    case 'wave':
      p.armR = [-2.9, 0, -0.25 + s(t * 9 + phase) * 0.45];
      break;
    case 'point':
      p.armR = [-1.55, 0, 0];
      p.rotY = -0.15;
      break;
    case 'sit':
      p.legL = -1.57;
      p.legR = -1.57;
      p.y = -1.3;
      p.armL = [-0.5, 0, 0.1];
      p.armR = [-0.5, 0, -0.1];
      break;
    case 'fall': {
      const k = Math.min(1, t / 0.5);
      p.rotX = -k * 1.5;
      p.y = k * 0.5;
      p.armL = [-2.4 * k, 0, 0.6 * k];
      p.armR = [-2.4 * k, 0, -0.6 * k];
      break;
    }
    case 'cry':
      p.armL = [-2.2, 0, 0.6];
      p.armR = [-2.2, 0, -0.6];
      p.headX = 0.25;
      p.y += s(t * 12) * 0.05;
      break;
    case 'laugh':
      p.armL = [-0.4, 0, 0.5];
      p.armR = [-0.4, 0, -0.5];
      p.headX = -0.25 + s(t * 14) * 0.08;
      p.y = Math.abs(s(t * 14)) * 0.2;
      break;
    case 'shocked': {
      const k = Math.min(1, t / 0.25);
      p.armL = [-0.3, 0, 1.0 * k];
      p.armR = [-0.3, 0, -1.0 * k];
      p.y = s(Math.min(1, t / 0.35) * Math.PI) * 0.8;
      p.headX = -0.15;
      break;
    }
    case 'think':
      p.armR = [-2.2, 0, 0.9];
      p.headZ = 0.15;
      break;
    default:
      p.armL = [s(t * 2 + phase) * 0.05, 0, 0.08];
      p.armR = [-s(t * 2 + phase) * 0.05, 0, -0.08];
  }
  return p;
};

// Visage "jouet en blocs" : yeux ronds blancs cerclés, pupille, reflet, sourcils fins, bouche en arc.
const Disc: React.FC<{r: number; pos: [number, number, number]; color: string; sy?: number}> = ({r, pos, color, sy = 1}) => (
  <mesh position={pos} scale={[1, sy, 1]}>
    <circleGeometry args={[r, 28]} />
    <meshStandardMaterial color={color} roughness={0.6} metalness={0} />
  </mesh>
);
const Arc: React.FC<{r: number; pos: [number, number, number]; frown?: boolean; color?: string; w?: number}> = ({r, pos, frown, color = BLACK, w = 0.032}) => (
  <mesh position={pos} rotation={[0, 0, frown ? 0.35 : Math.PI + 0.35]}>
    <torusGeometry args={[r, w, 8, 24, Math.PI - 0.7]} />
    <meshStandardMaterial color={color} roughness={0.6} />
  </mesh>
);

const Face: React.FC<{expr: Expr; talk: number; blink: boolean; t: number}> = ({expr, talk, blink}) => {
  const z = 0.715;
  const big = expr === 'shocked' || expr === 'scared';
  const sy = blink ? 0.08 : big ? 1.25 : expr === 'happy' ? 0.92 : 1;
  const er = big ? 0.15 : 0.13; // rayon du blanc de l'oeil
  const pr = big ? 0.05 : 0.07; // pupille
  const browY = big ? 0.42 : 0.33;
  const browRot = expr === 'angry' ? 0.38 : expr === 'sad' || expr === 'scared' ? -0.3 : expr === 'smug' ? 0.15 : 0;
  const eyeColor = expr === 'love' ? '#ff3d7f' : BLACK;
  let mouth: React.ReactNode;
  if (talk > 0.05 || big) {
    const h = big ? 1.25 : 0.45 + talk * 0.9;
    mouth = (
      <>
        <Disc r={0.13} pos={[0, -0.3, z]} color="#4a1420" sy={h} />
        {h > 0.8 ? <Disc r={0.07} pos={[0, -0.3 - 0.06 * h, z + 0.002]} color="#ff7c8f" sy={0.6} /> : null}
      </>
    );
  } else if (expr === 'sad' || expr === 'angry') {
    mouth = <Arc r={0.15} pos={[0, -0.4, z]} frown />;
  } else if (expr === 'neutral') {
    mouth = <Box size={[0.22, 0.05, 0.02]} pos={[0, -0.3, z]} color={BLACK} shadow={false} />;
  } else {
    mouth = <Arc r={expr === 'smug' ? 0.13 : 0.19} pos={[expr === 'smug' ? 0.06 : 0, -0.2, z]} />;
  }
  const look = React.useContext(LookCtx);
  if (look.glow)
    // silhouette d'ombre : deux yeux rouges lumineux, pas de bouche
    return (
      <group>
        {[-1, 1].map((side) => (
          <mesh key={side} position={[side * 0.28, 0.08, z + 0.004]} scale={[1, blink ? 0.1 : 0.55, 1]}>
            <circleGeometry args={[0.12, 20]} />
            <meshBasicMaterial color="#ff1a1a" toneMapped={false} />
          </mesh>
        ))}
        <pointLight position={[0, 0.1, z + 0.5]} intensity={3} distance={4} color="#ff2020" />
      </group>
    );
  return (
    <group>
      {[-1, 1].map((side) => (
        <group key={side} position={[side * 0.28, 0.08, 0]}>
          <Disc r={er + 0.025} pos={[0, 0, z]} color={BLACK} sy={sy} />
          {blink ? null : (
            <>
              <Disc r={er} pos={[0, 0, z + 0.002]} color="#ffffff" sy={sy} />
              <Disc r={pr} pos={[side * -0.015, -0.01, z + 0.004]} color={eyeColor} sy={sy} />
              <Disc r={0.022} pos={[0.025, 0.03, z + 0.006]} color="#ffffff" />
            </>
          )}
          <Box size={[0.26, 0.045, 0.02]} pos={[0, browY - 0.08, z]} rot={[0, 0, side * browRot]} color={BLACK} shadow={false} />
        </group>
      ))}
      {mouth}
      {expr === 'love' || expr === 'happy' ? (
        <>
          <Disc r={0.09} pos={[-0.5, -0.17, z - 0.004]} color="#ff9aa8" sy={0.6} />
          <Disc r={0.09} pos={[0.5, -0.17, z - 0.004]} color="#ff9aa8" sy={0.6} />
        </>
      ) : null}
    </group>
  );
};

const Hair: React.FC<{c: CastMember}> = ({c}) => {
  const h = c.hair;
  switch (c.hairStyle) {
    case 'bald':
      return null;
    case 'long':
      return (
        <>
          <Box size={[1.62, 0.36, 1.5]} pos={[0, 0.66, -0.02]} color={h} round={0.12} />
          <Box size={[1.62, 1.6, 0.32]} pos={[0, -0.15, -0.66]} color={h} round={0.1} />
          <Box size={[0.22, 1.1, 1.2]} pos={[-0.8, 0.05, -0.1]} color={h} round={0.08} />
          <Box size={[0.22, 1.1, 1.2]} pos={[0.8, 0.05, -0.1]} color={h} round={0.08} />
        </>
      );
    case 'spiky':
      return (
        <>
          <Box size={[1.58, 0.3, 1.48]} pos={[0, 0.63, 0]} color={h} round={0.08} />
          {[-0.5, -0.17, 0.17, 0.5].map((x, i) => (
            <mesh key={i} position={[x, 1.0, (i % 2) * 0.2 - 0.1]} rotation={[0, Math.PI / 4, (x > 0 ? -1 : 1) * 0.2]} castShadow>
              <coneGeometry args={[0.32, 0.75, 4]} />
              <Mat color={h} />
            </mesh>
          ))}
        </>
      );
    case 'cap':
      return (
        <>
          <Box size={[1.62, 0.5, 1.52]} pos={[0, 0.7, 0]} color={c.shirt} round={0.15} />
          <Box size={[1.4, 0.1, 0.7]} pos={[0, 0.5, 0.95]} color={c.shirt} round={0.04} />
          <Box size={[1.62, 0.5, 0.3]} pos={[0, 0.2, -0.65]} color={h} round={0.08} />
        </>
      );
    case 'bun':
      return (
        <>
          <Box size={[1.6, 0.36, 1.5]} pos={[0, 0.66, -0.02]} color={h} round={0.12} />
          <mesh position={[0, 1.08, -0.2]} castShadow>
            <sphereGeometry args={[0.42, 16, 12]} />
            <Mat color={h} />
          </mesh>
        </>
      );
    default:
      return (
        <>
          <Box size={[1.6, 0.36, 1.5]} pos={[0, 0.66, -0.02]} color={h} round={0.12} />
          <Box size={[1.6, 0.9, 0.3]} pos={[0, 0.3, -0.64]} color={h} round={0.08} />
          <Box size={[1.62, 0.22, 0.4]} pos={[0, 0.5, 0.58]} color={h} round={0.06} />
        </>
      );
  }
};

const Accessory: React.FC<{c: CastMember}> = ({c}) => {
  switch (c.accessory) {
    case 'glasses':
      return (
        <>
          {[-1, 1].map((s) => (
            <group key={s}>
              <Box size={[0.46, 0.06, 0.05]} pos={[s * 0.3, 0.32, 0.76]} color={BLACK} shadow={false} />
              <Box size={[0.46, 0.06, 0.05]} pos={[s * 0.3, -0.08, 0.76]} color={BLACK} shadow={false} />
              <Box size={[0.06, 0.4, 0.05]} pos={[s * 0.3 - 0.2, 0.12, 0.76]} color={BLACK} shadow={false} />
              <Box size={[0.06, 0.4, 0.05]} pos={[s * 0.3 + 0.2, 0.12, 0.76]} color={BLACK} shadow={false} />
            </group>
          ))}
          <Box size={[0.14, 0.06, 0.05]} pos={[0, 0.2, 0.76]} color={BLACK} shadow={false} />
        </>
      );
    case 'crown':
      return (
        <group position={[0, 0.95, 0]}>
          <mesh castShadow>
            <cylinderGeometry args={[0.62, 0.62, 0.35, 8, 1, true]} />
            <meshStandardMaterial color="#ffcc1e" metalness={0.4} roughness={0.35} side={2} />
          </mesh>
          {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => (
            <mesh key={i} position={[Math.sin((i / 8) * Math.PI * 2) * 0.58, 0.32, Math.cos((i / 8) * Math.PI * 2) * 0.58]}>
              <coneGeometry args={[0.13, 0.32, 4]} />
              <meshStandardMaterial color="#ffcc1e" metalness={0.4} roughness={0.35} />
            </mesh>
          ))}
        </group>
      );
    case 'tophat': // le Maire
      return (
        <group position={[0, 0.84, 0]}>
          <mesh castShadow><cylinderGeometry args={[1.0, 1.0, 0.08, 24]} /><Mat color="#15151b" /></mesh>
          <mesh position={[0, 0.5, 0]} castShadow><cylinderGeometry args={[0.62, 0.66, 0.95, 24]} /><Mat color="#15151b" /></mesh>
          <mesh position={[0, 0.13, 0]}><cylinderGeometry args={[0.67, 0.67, 0.16, 24]} /><Mat color="#c8102e" /></mesh>
        </group>
      );
    case 'policecap':
      return (
        <group position={[0, 0.78, 0]}>
          <mesh castShadow><cylinderGeometry args={[0.86, 0.8, 0.42, 24]} /><Mat color="#1c2a5a" /></mesh>
          <mesh position={[0, 0.1, 0]}><cylinderGeometry args={[0.87, 0.87, 0.1, 24]} /><Mat color="#f2c94c" /></mesh>
          <Box size={[1.3, 0.08, 0.55]} pos={[0, -0.16, 0.72]} color="#10162e" shadow={false} />
          <Box size={[0.26, 0.26, 0.06]} pos={[0, 0.08, 0.86]} color="#f2c94c" shadow={false} />
        </group>
      );
    case 'headphones':
      return (
        <>
          <Box size={[1.85, 0.16, 0.25]} pos={[0, 0.78, 0]} color={BLACK} round={0.06} />
          <Box size={[0.25, 0.6, 0.6]} pos={[-0.86, 0.1, 0]} color="#ff4d6d" round={0.1} />
          <Box size={[0.25, 0.6, 0.6]} pos={[0.86, 0.1, 0]} color="#ff4d6d" round={0.1} />
        </>
      );
    case 'mustache':
      return <Box size={[0.5, 0.11, 0.06]} pos={[0, -0.16, 0.75]} color={c.hair} shadow={false} />;
    default:
      return null;
  }
};

export const Character: React.FC<{
  c: CastMember;
  pose: Pose;
  expr: Expr;
  talk: number;
  blink: boolean;
  t: number;
  cry: boolean;
}> = ({c, pose, expr, talk, blink, t, cry}) => {
  const limb = (pos: [number, number, number], rot: [number, number, number], color: string, w: number, top: string) => (
    <group position={pos} rotation={rot}>
      <Box size={[w, 2.0, 0.92]} pos={[0, -1.0, 0]} color={color} round={0.12} />
      <Box size={[w + 0.02, 0.7, 0.94]} pos={[0, -0.36, 0]} color={top} round={0.12} />
    </group>
  );
  return (
    <group position={[pose.dx, pose.y, pose.dz]} rotation={[pose.rotX, pose.rotY, pose.rotZ]}>
      {/* jambes */}
      {limb([-0.5, 2.0, 0], [pose.legL, 0, 0], c.pants, 0.95, c.pants)}
      {limb([0.5, 2.0, 0], [pose.legR, 0, 0], c.pants, 0.95, c.pants)}
      {/* chaussures */}
      <group position={[-0.5, 2.0, 0]} rotation={[pose.legL, 0, 0]}>
        <Box size={[1.0, 0.3, 1.15]} pos={[0, -1.88, 0.1]} color="#2b2b33" round={0.1} />
      </group>
      <group position={[0.5, 2.0, 0]} rotation={[pose.legR, 0, 0]}>
        <Box size={[1.0, 0.3, 1.15]} pos={[0, -1.88, 0.1]} color="#2b2b33" round={0.1} />
      </group>
      {/* torse */}
      <Box size={[2.1, 2.05, 1.05]} pos={[0, 3.0, 0]} color={c.shirt} round={0.18} />
      <Box size={[2.12, 0.28, 1.07]} pos={[0, 2.1, 0]} color={c.pants} round={0.1} />
      {/* bras */}
      {limb([-1.52, 3.85, 0], pose.armL, c.skin, 0.88, c.shirt)}
      {limb([1.52, 3.85, 0], pose.armR, c.skin, 0.88, c.shirt)}
      {/* tête */}
      <group position={[0, HEAD_Y - 0.6, 0]} rotation={[pose.headX, 0, pose.headZ]}>
        <group position={[0, 0.6, 0]}>
          <Box size={[1.5, 1.42, 1.42]} color={c.skin} round={0.3} />
          <Face expr={expr} talk={talk} blink={blink} t={t} />
          <Hair c={c} />
          <Accessory c={c} />
          {cry
            ? [-0.3, 0.3].map((x) => (
                <Box
                  key={x}
                  size={[0.12, 0.2, 0.06]}
                  pos={[x, -0.05 - ((t * 1.8 + (x > 0 ? 0.5 : 0)) % 1) * 1.1, 0.74]}
                  color="#5fc8ff"
                  shadow={false}
                />
              ))
            : null}
        </group>
      </group>
    </group>
  );
};

export const useCastMap = (cast: CastMember[]) => useMemo(() => new Map(cast.map((c) => [c.id, c])), [cast]);
export const CHAR_HEIGHT = 5.6;
export const HEAD_CENTER = HEAD_Y;

const FX_COLORS: Partial<Record<Fx, [string, string, string, string]>> = {
  gold: ['#ffcc33', '#e0a400', '#ffd75e', '#c98f00'],
  ice: ['#bfe9ff', '#8fd3ff', '#e2f6ff', '#6cc4ff'],
  slime: ['#6be36b', '#3fbf3f', '#8cf28c', '#2fa02f'],
  shadow: ['#060608', '#060608', '#0b0b0e', '#030304'], // silhouette noire : seuls les yeux restent visibles
};

/** Apparence modifiée par un effet (couleurs) ; le visage reste lisible. */
export const fxCast = (c: CastMember, fx?: Fx): CastMember => {
  const k = fx ? FX_COLORS[fx] : undefined;
  return k ? {...c, shirt: k[0], pants: k[1], skin: k[2], hair: k[3]} : c;
};

export const fxLook = (fx?: Fx) => ({opacity: fx === 'ghost' ? 0.28 : fx === 'slime' ? 0.85 : 1, metal: fx === 'gold' ? 0.6 : 0, glow: fx === 'shadow'});

/** Décalage de pose pour un effet (vol). */
export const fxPose = (pose: Pose, fx: Fx | undefined, t: number): Pose =>
  fx === 'fly' ? {...pose, y: pose.y + 2.6 + Math.sin(t * 2.4) * 0.35, rotX: pose.rotX + 0.12} : pose;
