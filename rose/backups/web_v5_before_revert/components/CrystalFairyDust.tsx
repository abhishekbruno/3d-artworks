import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';

// v5 Master Spec: Scaled to real-world 250 mm sculpture metrics (0.1 - 2.0 mm particles)

interface CrystalFairyDustProps {
  intensity: number;
  paused: boolean;
  countScale: number;
}

const STAR_VERT = /* glsl */ `
  attribute float aSize;
  attribute float aPhase;
  attribute vec3 aColor;
  uniform float uTime;
  uniform float uPixelRatio;
  uniform float uIntensity;
  varying float vTwinkle;
  varying vec3 vColor;

  void main() {
    vec3 p = position;
    p.y += sin(uTime * 0.44 + aPhase) * 0.010;
    p.x += cos(uTime * 0.31 + aPhase * 1.3) * 0.006;
    p.z += sin(uTime * 0.28 + aPhase * 0.9) * 0.006;

    float tw = 0.22 + 0.78 * pow(max(0.0, 0.5 + 0.5 * sin(uTime * 2.8 + aPhase * 5.0)), 4.0);
    vTwinkle = tw * uIntensity;
    vColor = aColor;

    vec4 mvPos = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mvPos;
    gl_PointSize = aSize * uPixelRatio * (1.0 / max(0.18, -mvPos.z)) * (0.65 + 0.75 * tw);
  }
`;

const STAR_FRAG = /* glsl */ `
  varying float vTwinkle;
  varying vec3 vColor;

  void main() {
    vec2 uv = gl_PointCoord - 0.5;
    float ax = abs(uv.x), ay = abs(uv.y), d = length(uv);
    float core = exp(-d * d * 58.0);
    float spike = exp(-ay * 52.0) * exp(-ax * 8.5) + exp(-ax * 52.0) * exp(-ay * 8.5);
    float star = clamp(core * 1.2 + spike * 0.95, 0.0, 1.6);
    float alpha = star * vTwinkle;
    if (alpha < 0.015) discard;
    gl_FragColor = vec4(vColor * (1.35 + star * 1.15), min(1.0, alpha));
  }
`;

const MOTE_VERT = /* glsl */ `
  attribute float aSize;
  attribute float aPhase;
  attribute vec3 aColor;
  uniform float uTime;
  uniform float uPixelRatio;
  uniform float uIntensity;
  varying float vAlpha;
  varying vec3 vColor;

  void main() {
    vec3 p = position;
    float speed = 0.008 + fract(aPhase * 3.17) * 0.012;
    p.y = mod(p.y + uTime * speed, 0.42) + 0.012;
    p.x += sin(uTime * 0.29 + aPhase) * 0.012;
    p.z += cos(uTime * 0.24 + aPhase * 1.2) * 0.012;
    vAlpha = (0.32 + 0.68 * sin(uTime * 1.4 + aPhase * 3.7)) * uIntensity;
    vColor = aColor;
    vec4 mvPos = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mvPos;
    gl_PointSize = aSize * uPixelRatio * (1.0 / max(0.18, -mvPos.z));
  }
`;

const MOTE_FRAG = /* glsl */ `
  varying float vAlpha;
  varying vec3 vColor;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float alpha = exp(-d * d * 28.0) * vAlpha;
    if (alpha < 0.01) discard;
    gl_FragColor = vec4(vColor * 1.35, min(1.0, alpha));
  }
`;

function seeded(i: number, salt: number) {
  const x = Math.sin(i * 12.9898 + salt * 78.233) * 43758.5453;
  return x - Math.floor(x);
}

export default function CrystalFairyDust({ intensity, paused, countScale }: CrystalFairyDustProps) {
  const flakeRef = useRef<THREE.InstancedMesh>(null);
  const diamondRef = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tRef = useRef(0);

  const palette = useMemo(
    () => [new THREE.Color('#FFF9FF'), new THREE.Color('#FFD8EA'), new THREE.Color('#F5A9C5'), new THREE.Color('#C51D46')],
    [],
  );

  const flakeCount = Math.max(10, Math.round(44 * countScale));
  const diamondCount = Math.max(8, Math.round(34 * countScale));
  const starCount = Math.max(10, Math.round(30 * countScale));
  const moteCount = Math.max(24, Math.round(105 * countScale));

  const flakes = useMemo(
    () =>
      Array.from({ length: flakeCount }, (_, i) => {
        const a = seeded(i, 1) * Math.PI * 2;
        const r = 0.04 + seeded(i, 2) * 0.19;
        return {
          x: Math.cos(a) * r + 0.025,
          z: Math.sin(a) * r,
          y0: 0.04 + seeded(i, 3) * 0.30,
          speed: (seeded(i, 4) - 0.55) * 0.014,
          phase: seeded(i, 5) * Math.PI * 2,
          size: 0.0004 + seeded(i, 6) * 0.0006, // 0.4 - 1.0 mm
          color: palette[i % 3],
        };
      }),
    [flakeCount, palette],
  );

  const diamonds = useMemo(
    () =>
      Array.from({ length: diamondCount }, (_, i) => {
        const a = seeded(i, 11) * Math.PI * 2;
        const r = 0.045 + seeded(i, 12) * 0.21;
        return {
          x: Math.cos(a) * r + 0.025,
          z: Math.sin(a) * r,
          y0: 0.03 + seeded(i, 13) * 0.32,
          speed: -0.006 - seeded(i, 14) * 0.009,
          phase: seeded(i, 15) * Math.PI * 2,
          size: 0.00035 + seeded(i, 16) * 0.00055,
          color: palette[i % 4],
        };
      }),
    [diamondCount, palette],
  );

  const starGeo = useMemo(() => {
    const pos = new Float32Array(starCount * 3);
    const sz = new Float32Array(starCount);
    const ph = new Float32Array(starCount);
    const col = new Float32Array(starCount * 3);
    for (let i = 0; i < starCount; i++) {
      const near = i < Math.floor(starCount * 0.65);
      const a = seeded(i, 21) * Math.PI * 2;
      const r = near ? 0.035 + seeded(i, 22) * 0.11 : 0.11 + seeded(i, 22) * 0.22;
      pos[i * 3] = Math.cos(a) * r + 0.03;
      pos[i * 3 + 1] = near ? 0.18 + seeded(i, 23) * 0.12 : 0.04 + seeded(i, 23) * 0.30;
      pos[i * 3 + 2] = Math.sin(a) * r;
      sz[i] = near ? 7 + seeded(i, 24) * 9 : 5 + seeded(i, 24) * 6;
      ph[i] = seeded(i, 25) * Math.PI * 2;
      const c = palette[i % 4 === 3 ? 3 : i % 2];
      col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aSize', new THREE.BufferAttribute(sz, 1));
    g.setAttribute('aPhase', new THREE.BufferAttribute(ph, 1));
    g.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
    return g;
  }, [starCount, palette]);

  const moteGeo = useMemo(() => {
    const pos = new Float32Array(moteCount * 3);
    const sz = new Float32Array(moteCount);
    const ph = new Float32Array(moteCount);
    const col = new Float32Array(moteCount * 3);
    for (let i = 0; i < moteCount; i++) {
      const dist = i > Math.floor(moteCount * 0.65);
      const a = seeded(i, 31) * Math.PI * 2;
      const r = dist ? 0.22 + seeded(i, 32) * 0.45 : 0.03 + seeded(i, 32) * 0.19;
      pos[i * 3] = Math.cos(a) * r + 0.025;
      pos[i * 3 + 1] = seeded(i, 33) * 0.42;
      pos[i * 3 + 2] = Math.sin(a) * r;
      sz[i] = dist ? 1.8 + seeded(i, 34) * 2.4 : 1.2 + seeded(i, 34) * 2.1;
      ph[i] = seeded(i, 35) * Math.PI * 2;
      const c = palette[i % 4];
      col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aSize', new THREE.BufferAttribute(sz, 1));
    g.setAttribute('aPhase', new THREE.BufferAttribute(ph, 1));
    g.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
    return g;
  }, [moteCount, palette]);

  const starMat = useMemo(
    () => new THREE.ShaderMaterial({ vertexShader: STAR_VERT, fragmentShader: STAR_FRAG, uniforms: { uTime: { value: 0 }, uPixelRatio: { value: Math.min(2, window.devicePixelRatio || 1) }, uIntensity: { value: 1 } }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }),
    [],
  );
  const moteMat = useMemo(
    () => new THREE.ShaderMaterial({ vertexShader: MOTE_VERT, fragmentShader: MOTE_FRAG, uniforms: { uTime: { value: 0 }, uPixelRatio: { value: Math.min(2, window.devicePixelRatio || 1) }, uIntensity: { value: 1 } }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }),
    [],
  );

  useEffect(() => {
    flakes.forEach((f, i) => flakeRef.current?.setColorAt(i, f.color));
    if (flakeRef.current?.instanceColor) flakeRef.current.instanceColor.needsUpdate = true;
    diamonds.forEach((d, i) => diamondRef.current?.setColorAt(i, d.color));
    if (diamondRef.current?.instanceColor) diamondRef.current.instanceColor.needsUpdate = true;
  }, [flakes, diamonds]);

  useEffect(() => () => { starGeo.dispose(); moteGeo.dispose(); starMat.dispose(); moteMat.dispose(); }, [starGeo, moteGeo, starMat, moteMat]);

  useFrame((_, rawDelta) => {
    if (!paused) tRef.current += Math.min(0.05, rawDelta);
    const t = tRef.current;
    const k = Math.max(0, intensity);
    starMat.uniforms.uTime.value = t;
    starMat.uniforms.uIntensity.value = k * 0.9;
    moteMat.uniforms.uTime.value = t;
    moteMat.uniforms.uIntensity.value = k * 0.65;

    if (flakeRef.current) {
      for (let i = 0; i < flakeCount; i++) {
        const f = flakes[i];
        const y = (((f.y0 + t * f.speed) % 0.34) + 0.34) % 0.34 + 0.025;
        const s = f.size * (0.45 + 0.55 * Math.sin(t * 2.3 + f.phase)) * Math.min(1.4, k);
        dummy.position.set(f.x + Math.sin(t * 0.36 + f.phase) * 0.012, y, f.z + Math.cos(t * 0.31 + f.phase) * 0.012);
        dummy.rotation.set(t * 0.7 + f.phase, t * 0.9 + f.phase, t * 0.5);
        dummy.scale.set(s, s * 0.16, s);
        dummy.updateMatrix();
        flakeRef.current.setMatrixAt(i, dummy.matrix);
      }
      flakeRef.current.instanceMatrix.needsUpdate = true;
    }

    if (diamondRef.current) {
      for (let i = 0; i < diamondCount; i++) {
        const d = diamonds[i];
        const y = (((d.y0 + t * d.speed) % 0.34) + 0.34) % 0.34 + 0.02;
        const s = d.size * (0.4 + 0.6 * Math.sin(t * 3.1 + d.phase)) * Math.min(1.4, k);
        dummy.position.set(d.x + Math.cos(t * 0.33 + d.phase) * 0.010, y, d.z + Math.sin(t * 0.28 + d.phase) * 0.010);
        dummy.rotation.set(t * 1.1 + d.phase, t * 1.4, d.phase);
        dummy.scale.set(s, s * 1.55, s);
        dummy.updateMatrix();
        diamondRef.current.setMatrixAt(i, dummy.matrix);
      }
      diamondRef.current.instanceMatrix.needsUpdate = true;
    }
  });

  return (
    <group name="NS_Ruby_Fairy_Dust">
      <instancedMesh ref={flakeRef} args={[undefined, undefined, flakeCount]} frustumCulled={false}>
        <cylinderGeometry args={[1, 1, 1, 6]} />
        <meshBasicMaterial transparent opacity={0.82} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
      </instancedMesh>
      <instancedMesh ref={diamondRef} args={[undefined, undefined, diamondCount]} frustumCulled={false}>
        <octahedronGeometry args={[1, 0]} />
        <meshBasicMaterial transparent opacity={0.88} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
      </instancedMesh>
      <points name="NS_Petal_Glint" geometry={starGeo} material={starMat} frustumCulled={false} />
      <points name="NS_Floating_Motes" geometry={moteGeo} material={moteMat} frustumCulled={false} />
    </group>
  );
}
