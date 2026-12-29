import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';

// ==============================================================================
// CrystalFairyDust — Multi-type magical fairy dust system (NO plain pink circles!)
// Palette: #FFF9FF (crystal white), #FFD8EA (pale pink), #F5A9C5 (soft rose),
//          #C51D46 (ruby sparkle)
// Types:
//   1. Faceted flat hexagonal crystal flakes (tumbling gently)
//   2. Tiny diamond octahedron fragments (0.4 - 1.6 mm)
//   3. Razor-sharp GLSL billboard 4-point optical star glints
//   4. Fine 0.1 - 1 mm luminous points + sparse distant depth motes
// ==============================================================================

interface CrystalFairyDustProps {
  intensity: number;
  paused: boolean;
  isMobile: boolean;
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
    p.y += sin(uTime * 0.42 + aPhase) * 0.025;
    p.x += cos(uTime * 0.31 + aPhase * 1.3) * 0.014;
    p.z += sin(uTime * 0.27 + aPhase * 0.9) * 0.014;

    float tw = 0.22 + 0.78 * pow(max(0.0, 0.5 + 0.5 * sin(uTime * 2.6 + aPhase * 5.0)), 4.0);
    vTwinkle = tw * uIntensity;
    vColor = aColor;

    vec4 mvPos = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mvPos;
    gl_PointSize = aSize * uPixelRatio * (1.0 / max(0.35, -mvPos.z)) * (0.65 + 0.75 * tw);
  }
`;

const STAR_FRAG = /* glsl */ `
  varying float vTwinkle;
  varying vec3 vColor;

  void main() {
    vec2 uv = gl_PointCoord - 0.5;
    float ax = abs(uv.x);
    float ay = abs(uv.y);
    float d = length(uv);

    // Razor-sharp 4-point optical star cross + delicate glowing core (NOT a flat circle!)
    float core = exp(-d * d * 58.0);
    float spikeH = exp(-ay * 52.0) * exp(-ax * 8.5);
    float spikeV = exp(-ax * 52.0) * exp(-ay * 8.5);
    float star = clamp(core * 1.2 + (spikeH + spikeV) * 0.95, 0.0, 1.6);
    float alpha = star * vTwinkle;
    if (alpha < 0.015) discard;

    gl_FragColor = vec4(vColor * (1.4 + star * 1.2), min(1.0, alpha));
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
    float speed = 0.016 + fract(aPhase * 3.17) * 0.022;
    p.y = mod(p.y + uTime * speed, 1.15) + 0.03;
    p.x += sin(uTime * 0.29 + aPhase) * 0.032;
    p.z += cos(uTime * 0.24 + aPhase * 1.2) * 0.032;

    float pulse = 0.35 + 0.65 * sin(uTime * 1.3 + aPhase * 3.7);
    vAlpha = pulse * uIntensity;
    vColor = aColor;

    vec4 mvPos = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mvPos;
    gl_PointSize = aSize * uPixelRatio * (1.0 / max(0.35, -mvPos.z));
  }
`;

const MOTE_FRAG = /* glsl */ `
  varying float vAlpha;
  varying vec3 vColor;

  void main() {
    vec2 uv = gl_PointCoord - 0.5;
    float d = length(uv);
    float glow = exp(-d * d * 28.0);
    float alpha = glow * vAlpha;
    if (alpha < 0.01) discard;
    gl_FragColor = vec4(vColor * 1.35, min(1.0, alpha));
  }
`;

function seeded(i: number, salt: number) {
  const x = Math.sin(i * 12.9898 + salt * 78.233) * 43758.5453;
  return x - Math.floor(x);
}

export default function CrystalFairyDust({ intensity, paused, isMobile }: CrystalFairyDustProps) {
  const flakeRef = useRef<THREE.InstancedMesh>(null);
  const diamondRef = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tRef = useRef(0);

  const palette = useMemo(
    () => [
      new THREE.Color('#FFF9FF'), // crystal white
      new THREE.Color('#FFD8EA'), // pale pink
      new THREE.Color('#F5A9C5'), // soft rose
      new THREE.Color('#C51D46'), // ruby sparkle
    ],
    [],
  );

  // 1. Flat faceted hexagonal crystal flakes
  const flakeCount = isMobile ? 28 : 54;
  const flakes = useMemo(
    () =>
      Array.from({ length: flakeCount }, (_, i) => {
        const a = seeded(i, 1) * Math.PI * 2;
        const r = 0.09 + seeded(i, 2) * 0.44;
        return {
          x: Math.cos(a) * r + 0.04,
          z: Math.sin(a) * r,
          y0: 0.14 + seeded(i, 3) * 0.72,
          speed: (seeded(i, 4) - 0.55) * 0.032,
          phase: seeded(i, 5) * Math.PI * 2,
          size: 0.0009 + seeded(i, 6) * 0.0014,
          color: palette[i % 3], // mostly white/pale pink/soft rose
        };
      }),
    [flakeCount, palette],
  );

  // 2. Tiny diamond crystal fragments
  const diamondCount = isMobile ? 22 : 42;
  const diamonds = useMemo(
    () =>
      Array.from({ length: diamondCount }, (_, i) => {
        const a = seeded(i, 11) * Math.PI * 2;
        const r = 0.10 + seeded(i, 12) * 0.52;
        return {
          x: Math.cos(a) * r + 0.04,
          z: Math.sin(a) * r,
          y0: 0.10 + seeded(i, 13) * 0.78,
          speed: -0.012 - seeded(i, 14) * 0.02,
          phase: seeded(i, 15) * Math.PI * 2,
          size: 0.0007 + seeded(i, 16) * 0.0011,
          color: palette[i % 4],
        };
      }),
    [diamondCount, palette],
  );

  // 3. 4-point optical star glints (near outer petal edges + subtle surround)
  const starGeo = useMemo(() => {
    const n = isMobile ? 20 : 38;
    const pos = new Float32Array(n * 3);
    const sz = new Float32Array(n);
    const ph = new Float32Array(n);
    const col = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const nearBloom = i < Math.floor(n * 0.65);
      const a = seeded(i, 21) * Math.PI * 2;
      const r = nearBloom ? 0.06 + seeded(i, 22) * 0.22 : 0.22 + seeded(i, 22) * 0.55;
      const y = nearBloom ? 0.52 + seeded(i, 23) * 0.24 : 0.14 + seeded(i, 23) * 0.72;
      pos[i * 3] = Math.cos(a) * r + 0.05;
      pos[i * 3 + 1] = y;
      pos[i * 3 + 2] = Math.sin(a) * r;
      sz[i] = nearBloom ? 14 + seeded(i, 24) * 18 : 10 + seeded(i, 24) * 13;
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
  }, [isMobile, palette]);

  // 4. Fine luminous fairy dust motes + sparse distant depth motes
  const moteGeo = useMemo(() => {
    const n = isMobile ? 65 : 135;
    const pos = new Float32Array(n * 3);
    const sz = new Float32Array(n);
    const ph = new Float32Array(n);
    const col = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const distant = i > Math.floor(n * 0.68);
      const a = seeded(i, 31) * Math.PI * 2;
      const r = distant ? 0.55 + seeded(i, 32) * 1.45 : 0.07 + seeded(i, 32) * 0.45;
      pos[i * 3] = Math.cos(a) * r + 0.04;
      pos[i * 3 + 1] = seeded(i, 33) * 1.05;
      pos[i * 3 + 2] = Math.sin(a) * r;
      sz[i] = distant ? 3.5 + seeded(i, 34) * 5.0 : 2.5 + seeded(i, 34) * 4.2;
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
  }, [isMobile, palette]);

  const starMat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: STAR_VERT,
        fragmentShader: STAR_FRAG,
        uniforms: {
          uTime: { value: 0 },
          uPixelRatio: { value: Math.min(2, window.devicePixelRatio || 1) },
          uIntensity: { value: 1 },
        },
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        toneMapped: false,
      }),
    [],
  );

  const moteMat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: MOTE_VERT,
        fragmentShader: MOTE_FRAG,
        uniforms: {
          uTime: { value: 0 },
          uPixelRatio: { value: Math.min(2, window.devicePixelRatio || 1) },
          uIntensity: { value: 1 },
        },
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        toneMapped: false,
      }),
    [],
  );

  useEffect(() => {
    flakes.forEach((f, i) => flakeRef.current?.setColorAt(i, f.color));
    if (flakeRef.current?.instanceColor) flakeRef.current.instanceColor.needsUpdate = true;
    diamonds.forEach((d, i) => diamondRef.current?.setColorAt(i, d.color));
    if (diamondRef.current?.instanceColor) diamondRef.current.instanceColor.needsUpdate = true;
  }, [flakes, diamonds]);

  useEffect(() => () => {
    starGeo.dispose();
    moteGeo.dispose();
    starMat.dispose();
    moteMat.dispose();
  }, [starGeo, moteGeo, starMat, moteMat]);

  useFrame((_, rawDelta) => {
    const dt = Math.min(0.05, rawDelta);
    if (!paused) tRef.current += dt;
    const t = tRef.current;
    const k = Math.max(0, intensity);

    starMat.uniforms.uTime.value = t;
    starMat.uniforms.uIntensity.value = k * 0.92;
    moteMat.uniforms.uTime.value = t;
    moteMat.uniforms.uIntensity.value = k * 0.65;

    if (flakeRef.current) {
      for (let i = 0; i < flakeCount; i++) {
        const f = flakes[i];
        const y = (((f.y0 + t * f.speed) % 0.88) + 0.88) % 0.88 + 0.08;
        const tw = 0.45 + 0.55 * Math.sin(t * 2.2 + f.phase);
        const s = f.size * tw * Math.min(1.4, k);
        dummy.position.set(
          f.x + Math.sin(t * 0.36 + f.phase) * 0.028,
          y,
          f.z + Math.cos(t * 0.31 + f.phase) * 0.028,
        );
        dummy.rotation.set(t * 0.7 + f.phase, t * 0.95 + f.phase, t * 0.5);
        dummy.scale.set(s, s * 0.16, s);
        dummy.updateMatrix();
        flakeRef.current.setMatrixAt(i, dummy.matrix);
      }
      flakeRef.current.instanceMatrix.needsUpdate = true;
    }

    if (diamondRef.current) {
      for (let i = 0; i < diamondCount; i++) {
        const d = diamonds[i];
        const y = (((d.y0 + t * d.speed) % 0.86) + 0.86) % 0.86 + 0.06;
        const tw = 0.4 + 0.6 * Math.sin(t * 3.1 + d.phase);
        const s = d.size * tw * Math.min(1.4, k);
        dummy.position.set(
          d.x + Math.cos(t * 0.33 + d.phase) * 0.022,
          y,
          d.z + Math.sin(t * 0.28 + d.phase) * 0.022,
        );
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
