import React, {useLayoutEffect, useMemo, useRef} from 'react';
import * as THREE from 'three';
import {PALETTE, pick, rng} from './rand';
import type {Place} from './types';

// Décors en blocs. Les acteurs sont autour de l'origine, la caméra regarde vers -z.

type V3 = [number, number, number];

const B: React.FC<{s: V3; p: V3; c: string; e?: string; r?: V3; shadow?: boolean}> = ({s, p, c, e, r, shadow = true}) => (
  <mesh position={p} rotation={r} castShadow={shadow} receiveShadow>
    <boxGeometry args={s} />
    <meshStandardMaterial color={c} roughness={0.85} emissive={e ?? '#000000'} emissiveIntensity={e ? 1 : 0} />
  </mesh>
);

/** Beaucoup de petits cubes en un seul appel de dessin. */
const Many: React.FC<{items: {p: V3; s: V3; c: string}[]; emissive?: boolean; shadow?: boolean}> = ({items, emissive, shadow}) => {
  const ref = useRef<THREE.InstancedMesh>(null);
  useLayoutEffect(() => {
    const m = ref.current;
    if (!m) return;
    const o = new THREE.Object3D();
    const col = new THREE.Color();
    items.forEach((it, i) => {
      o.position.set(...it.p);
      o.scale.set(...it.s);
      o.updateMatrix();
      m.setMatrixAt(i, o.matrix);
      m.setColorAt(i, col.set(it.c));
    });
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
  }, [items]);
  if (!items.length) return null;
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, items.length]} castShadow={shadow} receiveShadow>
      <boxGeometry args={[1, 1, 1]} />
      {emissive ? <meshBasicMaterial toneMapped={false} /> : <meshStandardMaterial roughness={0.85} />}
    </instancedMesh>
  );
};

const Tree: React.FC<{p: V3; s?: number; c?: string}> = ({p, s = 1, c = '#3fae4a'}) => (
  <group position={p} scale={s}>
    <B s={[0.9, 3.2, 0.9]} p={[0, 1.6, 0]} c="#7a4b2a" />
    <B s={[4, 3, 4]} p={[0, 4.4, 0]} c={c} />
    <B s={[2.8, 2, 2.8]} p={[0, 6.6, 0]} c={c} />
  </group>
);

const Lamp: React.FC<{p: V3; night: boolean}> = ({p, night}) => (
  <group position={p}>
    <B s={[0.3, 7, 0.3]} p={[0, 3.5, 0]} c="#3a3f4a" />
    <B s={[1.6, 0.25, 0.5]} p={[0.6, 7, 0]} c="#3a3f4a" />
    <B s={[0.7, 0.3, 0.6]} p={[1.2, 6.8, 0]} c="#fff3b0" e={night ? '#ffe37a' : undefined} shadow={false} />
    {night ? <pointLight position={[1.2, 6.2, 0]} intensity={60} distance={18} color="#ffd57a" /> : null}
  </group>
);

const Car: React.FC<{p: V3; c: string; ry?: number}> = ({p, c, ry = 0}) => (
  <group position={p} rotation={[0, ry, 0]}>
    <B s={[6, 1.5, 2.8]} p={[0, 1.2, 0]} c={c} />
    <B s={[3.4, 1.3, 2.6]} p={[-0.3, 2.55, 0]} c={c} />
    <B s={[3.2, 1.0, 2.65]} p={[-0.3, 2.55, 0]} c="#9fd8ff" />
    {[-2, 2].map((x) =>
      [-1.3, 1.3].map((z) => <B key={`${x}${z}`} s={[1.3, 1.3, 0.5]} p={[x, 0.65, z]} c="#222" />),
    )}
  </group>
);

const Clouds: React.FC<{seed: number}> = ({seed}) => {
  const r = rng(seed + 7);
  const items = Array.from({length: 7}, () => {
    const x = (r() - 0.5) * 120;
    const y = 34 + r() * 16;
    const z = -60 - r() * 30;
    const w = 8 + r() * 10;
    return [
      {p: [x, y, z] as V3, s: [w, 3, 4] as V3, c: '#ffffff'},
      {p: [x + w * 0.15, y + 2, z] as V3, s: [w * 0.55, 2.5, 4] as V3, c: '#ffffff'},
    ];
  }).flat();
  return <Many items={items} emissive />;
};

const Street: React.FC<{seed: number; night: boolean}> = ({seed, night}) => {
  const r = rng(seed);
  const {buildings, windows} = useMemo(() => {
    const bs: {p: V3; s: V3; c: string}[] = [];
    const ws: {p: V3; s: V3; c: string}[] = [];
    let x = -60;
    while (x < 60) {
      const w = 7 + r() * 5;
      const h = 9 + r() * 18;
      const c = pick(r, ['#ff8c8c', '#ffd27a', '#8fd3a8', '#86b7ff', '#c9a7ff', '#ffb38a', '#f5efe6', '#7fd6d0']);
      const z = -22 - r() * 3;
      bs.push({p: [x + w / 2, h / 2, z], s: [w, h, 8], c});
      for (let wy = 3; wy < h - 1.5; wy += 3.2)
        for (let wx = x + 1.5; wx < x + w - 1; wx += 2.4)
          ws.push({p: [wx + 0.6, wy, z + 4.05], s: [1.3, 1.7, 0.1], c: night ? (r() > 0.35 ? '#ffe08a' : '#2a3350') : '#bfe6ff'});
      x += w + 0.4;
    }
    return {buildings: bs, windows: ws};
  }, [seed, night]);
  const dashes = Array.from({length: 16}, (_, i) => ({p: [-60 + i * 8, 0.06, -7.5] as V3, s: [4, 0.05, 0.4] as V3, c: '#ffd84a'}));
  const cars = ['#e94b4b', '#3f7cff', '#ffcf3a', '#2fbf71', '#ffffff'];
  return (
    <group>
      <B s={[200, 0.2, 200]} p={[0, -0.1, -40]} c="#7ccf6a" />
      <B s={[200, 0.25, 8]} p={[0, 0, 0.5]} c="#d9d6cf" />
      <B s={[200, 0.2, 9]} p={[0, -0.02, -7.5]} c="#4a4d57" />
      <B s={[200, 0.25, 6]} p={[0, 0, -15]} c="#d9d6cf" />
      <Many items={dashes} />
      <Many items={buildings} shadow />
      <Many items={windows} emissive={night} />
      {[-18, -6, 6, 18].map((x, i) => (
        <Tree key={x} p={[x + (i % 2 ? 1 : -1), 0, -2.8]} s={0.9} />
      ))}
      {[-24, 0, 24].map((x) => (
        <Lamp key={x} p={[x, 0, -3]} night={night} />
      ))}
      <Car p={[-14, 0, -5.5]} c={cars[seed % 5]} />
      <Car p={[16, 0, -9.5]} c={cars[(seed + 2) % 5]} ry={Math.PI} />
      <Clouds seed={seed} />
    </group>
  );
};

const Park: React.FC<{seed: number; night: boolean}> = ({seed, night}) => {
  const r = rng(seed + 3);
  const flowers = useMemo(
    () =>
      Array.from({length: 90}, () => ({
        p: [(r() - 0.5) * 70, 0.35, -2 - r() * 30] as V3,
        s: [0.5, 0.5, 0.5] as V3,
        c: pick(r, ['#ff5c8a', '#ffd23f', '#ffffff', '#b36bff', '#ff8a3d']),
      })),
    [seed],
  );
  const trees = useMemo(() => Array.from({length: 12}, (_, i) => [(-1 + (i % 6) / 2.5) * 30 + r() * 4, 0, -12 - Math.floor(i / 6) * 12 - r() * 4] as V3), [seed]);
  return (
    <group>
      <B s={[220, 0.2, 220]} p={[0, -0.1, -40]} c="#6cc45a" />
      <B s={[7, 0.22, 120]} p={[0, 0, -40]} c="#e6cf96" />
      <B s={[120, 0.22, 6]} p={[0, 0, -2]} c="#e6cf96" />
      <Many items={flowers} />
      {trees.map((p, i) => (
        <Tree key={i} p={p} s={0.9 + (i % 3) * 0.2} c={i % 4 === 0 ? '#2f9e44' : i % 4 === 1 ? '#56c25c' : '#ff9ec7'} />
      ))}
      {/* fontaine */}
      <group position={[0, 0, -16]}>
        <mesh position={[0, 0.6, 0]} receiveShadow castShadow>
          <cylinderGeometry args={[5, 5.4, 1.2, 24]} />
          <meshStandardMaterial color="#cfd6e0" />
        </mesh>
        <mesh position={[0, 1.25, 0]}>
          <cylinderGeometry args={[4.4, 4.4, 0.1, 24]} />
          <meshStandardMaterial color="#59c6ff" />
        </mesh>
        <B s={[0.9, 4, 0.9]} p={[0, 2.5, 0]} c="#cfd6e0" />
        <B s={[2.4, 0.4, 2.4]} p={[0, 4.4, 0]} c="#cfd6e0" />
      </group>
      {/* bancs */}
      {[-12, 12].map((x) => (
        <group key={x} position={[x, 0, -5]}>
          <B s={[5, 0.4, 1.6]} p={[0, 1.4, 0]} c="#b5713c" />
          <B s={[5, 1.4, 0.3]} p={[0, 2.3, -0.7]} c="#b5713c" />
          <B s={[0.4, 1.4, 1.4]} p={[-2.2, 0.7, 0]} c="#3a3f4a" />
          <B s={[0.4, 1.4, 1.4]} p={[2.2, 0.7, 0]} c="#3a3f4a" />
        </group>
      ))}
      {/* collines */}
      <mesh position={[-40, -10, -110]}>
        <sphereGeometry args={[40, 24, 16]} />
        <meshStandardMaterial color="#58b85a" />
      </mesh>
      <mesh position={[45, -14, -120]}>
        <sphereGeometry args={[45, 24, 16]} />
        <meshStandardMaterial color="#4fa952" />
      </mesh>
      <Lamp p={[-7, 0, -4]} night={night} />
      <Clouds seed={seed} />
    </group>
  );
};

const Room: React.FC<{wall: string; floor: string; children?: React.ReactNode; seed: number}> = ({wall, floor, children, seed}) => {
  const r = rng(seed + 11);
  const planks = Array.from({length: 22}, (_, i) => ({
    p: [-40 + i * 3.8, 0.01, -10] as V3,
    s: [3.6, 0.05, 50] as V3,
    c: new THREE.Color(floor).offsetHSL(0, 0, (r() - 0.5) * 0.06).getStyle(),
  }));
  return (
    <group>
      <B s={[100, 0.2, 60]} p={[0, -0.1, -10]} c={floor} />
      <Many items={planks} />
      <B s={[100, 40, 1]} p={[0, 20, -10]} c={wall} />
      <B s={[100, 1.6, 1.2]} p={[0, 0.8, -9.5]} c="#ffffff" />
      <B s={[1, 40, 40]} p={[-24, 20, 5]} c={wall} />
      <B s={[1, 40, 40]} p={[24, 20, 5]} c={wall} />
      {children}
    </group>
  );
};

const Frame: React.FC<{p: V3; c: string; s?: [number, number]}> = ({p, c, s = [3, 3.6]}) => (
  <group position={p}>
    <B s={[s[0] + 0.5, s[1] + 0.5, 0.2]} p={[0, 0, 0]} c="#6b4a2f" />
    <B s={[s[0], s[1], 0.25]} p={[0, 0, 0.05]} c={c} />
  </group>
);

const Classroom: React.FC<{seed: number}> = ({seed}) => (
  <Room wall="#f3e7c9" floor="#c98f55" seed={seed}>
    <B s={[18, 7, 0.4]} p={[0, 9, -9.3]} c="#6b4a2f" />
    <B s={[17, 6, 0.5]} p={[0, 9, -9.2]} c="#2f6b4f" />
    <B s={[3, 0.1, 0.5]} p={[-3, 8, -8.9]} c="#ffffff" shadow={false} />
    <B s={[5, 0.1, 0.5]} p={[2, 10, -8.9]} c="#ffffff" shadow={false} />
    <B s={[4, 0.1, 0.5]} p={[-1, 11.2, -8.9]} c="#ffffff" shadow={false} />
    <mesh position={[15, 14, -9.3]} rotation={[Math.PI / 2, 0, 0]}>
      <cylinderGeometry args={[1.4, 1.4, 0.3, 24]} />
      <meshStandardMaterial color="#ffffff" />
    </mesh>
    {[-17, 17].map((x, i) => (
      <Frame key={x} p={[x, 10, -9.3]} c={PALETTE[(seed + i) % PALETTE.length]} s={[4, 5]} />
    ))}
    {[-13, -7, 7, 13].map((x) =>
      [-5, 1].map((z) => (
        <group key={`${x}${z}`} position={[x, 0, z]}>
          <B s={[4.2, 0.4, 2.8]} p={[0, 2.8, 0]} c="#e7c08a" />
          {[-1.8, 1.8].map((dx) =>
            [-1.1, 1.1].map((dz) => <B key={`${dx}${dz}`} s={[0.3, 2.8, 0.3]} p={[dx, 1.4, dz]} c="#555b66" />),
          )}
          <B s={[1.4, 0.3, 1.0]} p={[0.6, 3.15, 0]} c={PALETTE[(x * 7 + z + seed) % PALETTE.length]} />
        </group>
      )),
    )}
    {/* fenêtres */}
    {[-8, 4, 16].map((z) => (
      <B key={z} s={[0.3, 7, 6]} p={[-23.4, 10, z]} c="#bfe6ff" e="#7fbfff" shadow={false} />
    ))}
  </Room>
);

const House: React.FC<{seed: number; night: boolean}> = ({seed, night}) => {
  const wall = pick(rng(seed), ['#ffd8c2', '#d8ecff', '#e2f5d8', '#f6e3ff']);
  return (
    <Room wall={wall} floor="#b9875a" seed={seed}>
      <B s={[30, 0.15, 14]} p={[0, 0.08, -3]} c="#e05d5d" />
      {/* canapé */}
      <group position={[0, 0, -7]}>
        <B s={[12, 2, 3]} p={[0, 1.2, 0]} c="#4d7cff" />
        <B s={[12, 3, 1]} p={[0, 3, -1.2]} c="#4d7cff" />
        <B s={[1, 2.6, 3]} p={[-6, 1.6, 0]} c="#3d68e0" />
        <B s={[1, 2.6, 3]} p={[6, 1.6, 0]} c="#3d68e0" />
        <B s={[2.2, 1.8, 0.6]} p={[-3.5, 3, -0.4]} c="#ffd23f" />
        <B s={[2.2, 1.8, 0.6]} p={[3.5, 3, -0.4]} c="#ff8fd8" />
      </group>
      {/* télé */}
      <group position={[-16, 0, -6]}>
        <B s={[6, 2.4, 2.4]} p={[0, 1.2, 0]} c="#6b4a2f" />
        <B s={[7, 4, 0.4]} p={[0, 5, 0]} c="#1b1b1f" />
        <B s={[6.4, 3.4, 0.1]} p={[0, 5, 0.25]} c="#3fa7ff" e={night ? '#3fa7ff' : undefined} shadow={false} />
      </group>
      {/* plante, lampe, étagère */}
      <group position={[16, 0, -7]}>
        <B s={[2, 2, 2]} p={[0, 1, 0]} c="#c0603a" />
        <B s={[3, 3, 3]} p={[0, 3.5, 0]} c="#3fae4a" />
        <B s={[2, 2, 2]} p={[0.4, 5.6, 0.2]} c="#56c25c" />
      </group>
      <group position={[10, 0, -8.6]}>
        <B s={[5, 9, 1.4]} p={[0, 4.5, 0]} c="#8a5a35" />
        {[2, 4.5, 7].map((y, i) =>
          [-1.6, -0.6, 0.4, 1.4].map((x, j) => (
            <B key={`${y}${x}`} s={[0.8, 1.8, 1]} p={[x, y + 0.1, 0.3]} c={PALETTE[(i * 4 + j + seed) % PALETTE.length]} />
          )),
        )}
      </group>
      <Frame p={[-6, 10, -9.4]} c="#ffcf5a" />
      <Frame p={[0, 11, -9.4]} c="#7fd6d0" s={[4, 3]} />
      {/* fenêtre */}
      <group position={[-9, 0, -9.4]}>
        <B s={[5.5, 6.5, 0.3]} p={[0, 10, 0]} c="#ffffff" />
        <B s={[4.6, 5.6, 0.35]} p={[0, 10, 0.05]} c={night ? '#1e2a55' : '#8fd2ff'} e={night ? '#1e2a55' : '#8fd2ff'} shadow={false} />
      </group>
      {night ? <pointLight position={[0, 14, 2]} intensity={250} distance={45} color="#ffd9a0" /> : null}
    </Room>
  );
};

const Shop: React.FC<{seed: number}> = ({seed}) => {
  const r = rng(seed + 5);
  const products = useMemo(() => {
    const out: {p: V3; s: V3; c: string}[] = [];
    for (const sx of [-14, 0, 14])
      for (let y = 1.6; y < 10; y += 2.6)
        for (let x = -5; x < 5; x += 1.25) out.push({p: [sx + x + 0.6, y + 0.7, -8.4], s: [1, 1.4, 1], c: pick(r, PALETTE)});
    return out;
  }, [seed]);
  return (
    <Room wall="#eef4f7" floor="#dfe3e8" seed={seed}>
      {[-14, 0, 14].map((x) => (
        <group key={x} position={[x, 0, -8.6]}>
          <B s={[11, 10.5, 0.4]} p={[0, 5.25, -0.6]} c="#b0b8c4" />
          {[1.5, 4.1, 6.7, 9.3].map((y) => (
            <B key={y} s={[11, 0.25, 1.6]} p={[0, y, 0]} c="#8a94a3" />
          ))}
        </group>
      ))}
      <Many items={products} />
      <B s={[40, 2.2, 0.4]} p={[0, 13.5, -9.3]} c="#ff4d4d" />
      <group position={[15, 0, -1]}>
        <B s={[6, 3.4, 3]} p={[0, 1.7, 0]} c="#ff8a3d" />
        <B s={[1.8, 1.4, 1.4]} p={[1, 4.1, 0]} c="#3a3f4a" />
      </group>
    </Room>
  );
};

const Stadium: React.FC<{seed: number; night: boolean}> = ({seed, night}) => {
  const r = rng(seed + 9);
  const crowd = useMemo(() => {
    const out: {p: V3; s: V3; c: string}[] = [];
    for (let row = 0; row < 8; row++)
      for (let x = -70; x < 70; x += 1.6)
        if (r() > 0.12) out.push({p: [x + r() * 0.3, 3 + row * 2.2 + 1.1, -40 - row * 2.4], s: [1.1, 1.6 + r() * 0.4, 1], c: pick(r, PALETTE)});
    return out;
  }, [seed]);
  const stripes = Array.from({length: 12}, (_, i) => ({p: [0, 0.02, 10 - i * 4] as V3, s: [160, 0.04, 2] as V3, c: i % 2 ? '#4fb84a' : '#5cc756'}));
  return (
    <group>
      <B s={[200, 0.2, 200]} p={[0, -0.1, -30]} c="#4fb84a" />
      <Many items={stripes} />
      <B s={[160, 0.06, 0.4]} p={[0, 0.06, -12]} c="#ffffff" />
      <mesh position={[0, 0.06, -12]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[7.6, 8, 48]} />
        <meshBasicMaterial color="#ffffff" />
      </mesh>
      {Array.from({length: 8}, (_, row) => (
        <B key={row} s={[150, 2.2, 2.4]} p={[0, 1.1 + row * 2.2, -40 - row * 2.4]} c={row % 2 ? '#3d5a99' : '#4a6bb5'} />
      ))}
      <Many items={crowd} />
      {[-50, 50].map((x) => (
        <group key={x} position={[x, 0, -60]}>
          <B s={[1.2, 40, 1.2]} p={[0, 20, 0]} c="#9aa3b0" />
          <B s={[8, 4, 1]} p={[0, 41, 0]} c="#f4f4f4" e={night ? '#ffffff' : undefined} />
        </group>
      ))}
      <Clouds seed={seed} />
    </group>
  );
};


/** Forêt de nuit : troncs serrés, sapins en blocs, sol sombre (format Minuit 3D). */
const Forest: React.FC<{seed: number}> = ({seed}) => {
  const trees = useMemo(() => {
    const r = rng(seed + 11);
    const out: {p: V3; s: V3; c: string}[] = [];
    for (let i = 0; i < 70; i++) {
      const x = (r() - 0.5) * 120;
      const z = -6 - r() * 110;
      if (Math.abs(x) < 7 && z > -16) continue; // clairière autour des personnages
      const h = 9 + r() * 10;
      out.push({p: [x, h / 2, z], s: [1, h, 1], c: '#1d1712'});
      out.push({p: [x, h * 0.55, z], s: [5.5, 3, 5.5], c: '#0f1f17'});
      out.push({p: [x, h * 0.75, z], s: [4, 2.6, 4], c: '#112419'});
      out.push({p: [x, h * 0.93, z], s: [2.4, 2.2, 2.4], c: '#13291c'});
    }
    return out;
  }, [seed]);
  const ground = useMemo(() => {
    const r = rng(seed + 5);
    return Array.from({length: 40}, () => ({p: [(r() - 0.5) * 40, 0.05, -r() * 40 + 8] as V3, s: [0.6 + r(), 0.1, 0.6 + r()] as V3, c: r() > 0.5 ? '#2a2418' : '#1f2a1a'}));
  }, [seed]);
  return (
    <group>
      <B s={[260, 0.2, 260]} p={[0, -0.1, -40]} c="#16190f" />
      <Many items={ground} />
      <Many items={trees} />
      <B s={[0.5, 0.5, 0.5]} p={[-9, 1.4, -14]} c="#ff2020" e="#ff1010" shadow={false} />
      <B s={[0.5, 0.5, 0.5]} p={[-8.2, 1.4, -14]} c="#ff2020" e="#ff1010" shadow={false} />
    </group>
  );
};

/** Couloir sans fin : portes, néons au plafond (format Minuit 3D). */
const Corridor: React.FC<{seed: number}> = ({seed}) => {
  const r = rng(seed + 3);
  const doors = Array.from({length: 10}, (_, i) => i);
  return (
    <group>
      <B s={[14, 0.2, 140]} p={[0, -0.1, -50]} c="#3a3530" />
      <B s={[14, 0.3, 140]} p={[0, 10.2, -50]} c="#26231f" />
      <B s={[0.4, 10.4, 140]} p={[-7, 5, -50]} c="#5a5446" />
      <B s={[0.4, 10.4, 140]} p={[7, 5, -50]} c="#5a5446" />
      {doors.map((i) => (
        <group key={i}>
          <B s={[0.2, 6.5, 3]} p={[i % 2 ? 6.8 : -6.8, 3.25, -8 - i * 11]} c={r() > 0.85 ? '#5a1010' : '#2e2419'} />
          <B s={[0.3, 0.3, 0.3]} p={[i % 2 ? 6.6 : -6.6, 3.2, -7 - i * 11]} c="#b8a878" />
        </group>
      ))}
      {doors.map((i) => (
        <B key={`n${i}`} s={[3, 0.15, 0.6]} p={[0, 10, -4 - i * 12]} c="#dfe8d0" e={i % 3 === 1 ? undefined : '#cfe0c0'} shadow={false} />
      ))}
      <B s={[14, 10.4, 0.4]} p={[0, 5, -120]} c="#050505" />
    </group>
  );
};


/** Place de la mairie : bâtiment à colonnes, fronton, drapeaux tricolores, pavés, estrade (format « loi du Maire »). */
const Mairie: React.FC<{seed: number; night: boolean}> = ({seed, night}) => {
  const flag = (x: number, z: number, h = 9) => (
    <group position={[x, 0, z]}>
      <B s={[0.25, h, 0.25]} p={[0, h / 2, 0]} c="#d9d9d9" />
      <B s={[0.9, 1.6, 0.08]} p={[0.6, h - 1, 0]} c="#1f4fbf" shadow={false} />
      <B s={[0.9, 1.6, 0.08]} p={[1.5, h - 1, 0]} c="#f4f4f4" shadow={false} />
      <B s={[0.9, 1.6, 0.08]} p={[2.4, h - 1, 0]} c="#e0263a" shadow={false} />
    </group>
  );
  const paving = useMemo(() => {
    const r = rng(seed + 9);
    const out: {p: V3; s: V3; c: string}[] = [];
    for (let i = 0; i < 18; i++) for (let j = 0; j < 12; j++) out.push({p: [-27 + i * 3.2, 0.02, 10 - j * 3.2], s: [3, 0.06, 3], c: r() > 0.5 ? '#c9c2b4' : '#bdb5a6'});
    return out;
  }, [seed]);
  const cols = [-9, -5.4, -1.8, 1.8, 5.4, 9];
  return (
    <group>
      <B s={[220, 0.2, 220]} p={[0, -0.1, -40]} c="#7cc26a" />
      <Many items={paving} />
      {/* mairie */}
      <group position={[0, 0, -30]}>
        <B s={[26, 1.2, 8]} p={[0, 0.6, 4]} c="#e9e3d6" />
        <B s={[24, 13, 6]} p={[0, 7.2, 0]} c="#f1ece0" />
        {cols.map((x) => <B key={x} s={[1.1, 10.5, 1.1]} p={[x, 6.4, 3.6]} c="#fbf8f0" />)}
        <B s={[25, 1.2, 7.5]} p={[0, 12.2, 2.2]} c="#e6dfcf" />
        <mesh position={[0, 14.2, 2.2]} rotation={[0, 0, 0]} castShadow>
          <cylinderGeometry args={[0.01, 9, 3, 3, 1, false, Math.PI / 6]} />
          <meshStandardMaterial color="#e6dfcf" roughness={0.85} />
        </mesh>
        <B s={[3, 3, 0.4]} p={[0, 14.6, 3.6]} c="#ffffff" />
        <B s={[2.4, 2.4, 0.2]} p={[0, 14.6, 3.8]} c="#2b2b2b" />
        <B s={[9, 1.3, 0.3]} p={[0, 11.6, 6.1]} c="#1f2a44" e={night ? '#24335a' : undefined} />
        {[-6, 0, 6].map((x) => <B key={x} s={[2.4, 4, 0.3]} p={[x, 3.4, 3.2]} c="#5b3b24" />)}
        {[-10, -6, 6, 10].map((x) => <B key={x} s={[2, 2.6, 0.3]} p={[x, 9, 3.1]} c={night ? '#ffd57a' : '#8fc3e8'} e={night ? '#ffcf6a' : undefined} />)}
      </group>
      {flag(-15, -24)}
      {flag(12, -24)}
      {flag(-3, -21.5, 13)}
      {/* estrade */}
      <B s={[10, 1, 5]} p={[-14, 0.5, -10]} c="#8a5a3a" />
      <B s={[10, 0.6, 0.3]} p={[-14, 1.3, -7.6]} c="#e0263a" />
      <Tree p={[22, 0, -18]} />
      <Tree p={[-26, 0, -16]} s={1.2} />
      <Lamp p={[9, 0, -8]} night={night} />
      <Clouds seed={seed} />
    </group>
  );
};

export const SKY: Record<string, string> = {day: '#8fd3ff', sunset: '#ffb27a', night: '#14203f'};

export const PlaceView: React.FC<{place: Place; seed: number; night: boolean; dark?: boolean}> = ({place, seed, night: n, dark}) => {
  const night = n && !dark; // horreur : lampadaires et lampes éteints
  switch (place) {
    case 'park':
      return <Park seed={seed} night={night} />;
    case 'classroom':
      return <Classroom seed={seed} />;
    case 'house':
      return <House seed={seed} night={night} />;
    case 'shop':
      return <Shop seed={seed} />;
    case 'stadium':
      return <Stadium seed={seed} night={night} />;
    case 'mairie':
      return <Mairie seed={seed} night={night} />;
    case 'forest':
      return <Forest seed={seed} />;
    case 'corridor':
      return <Corridor seed={seed} />;
    default:
      return <Street seed={seed} night={night} />;
  }
};

export const isIndoor = (p: Place) => p === 'classroom' || p === 'house' || p === 'shop' || p === 'corridor';
