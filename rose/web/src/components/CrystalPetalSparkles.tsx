import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import type { PetalMeta } from '../controllers/RoseAnimationController';

// ==============================================================================
// CrystalPetalSparkles — World-space petal-emitted crystal fragments & flakes
// Tracks per-emitter previous world position to inherit real petal velocity!
// ==============================================================================

interface ParticleState {
  active: boolean;
  pos: THREE.Vector3;
  vel: THREE.Vector3;
  rot: THREE.Euler;
  spin: THREE.Vector3;
  age: number;
  life: number;
  size: number;
  phase: number;
  kind: 0 | 1 | 2; // 0: white diamond, 1: ruby diamond, 2: pale-pink flake
}

export interface CrystalPetalSparklesProps {
  petalRefs: React.MutableRefObject<Map<string, THREE.Object3D>>;
  petalMeta: PetalMeta[];
  emissionScale: number;
  particleIntensity: number;
  paused: boolean;
  isMobile: boolean;
}

const GRAVITY = 9.81;

export default function CrystalPetalSparkles({
  petalRefs,
  petalMeta,
  emissionScale,
  particleIntensity,
  paused,
  isMobile,
}: CrystalPetalSparklesProps) {
  const maxCount = isMobile ? 54 : 114;
  const whiteDiamondRef = useRef<THREE.InstancedMesh>(null);
  const rubyDiamondRef = useRef<THREE.InstancedMesh>(null);
  const flakeRef = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tmpWorld = useMemo(() => new THREE.Vector3(), []);
  const tmpVel = useMemo(() => new THREE.Vector3(), []);
  const prevEmitterWorld = useRef<Map<number, THREE.Vector3>>(new Map());
  const spawnAccum = useRef(0);
  const cursor = useRef(0);

  const emitters = useMemo(() => {
    const list: { name: string; local: THREE.Vector3 }[] = [];
    for (const p of petalMeta) {
      if ((p.ring === 'Middle' || p.ring === 'Outer') && p.edge_emitters_local_m.length > 0) {
        for (const [bx, by, bz] of p.edge_emitters_local_m) {
          list.push({ name: p.name, local: new THREE.Vector3(bx, bz, -by) });
        }
      }
    }
    return list;
  }, [petalMeta]);

  const pool = useMemo<ParticleState[]>(
    () =>
      Array.from({ length: maxCount }, (_, i) => ({
        active: false,
        pos: new THREE.Vector3(0, -10, 0),
        vel: new THREE.Vector3(),
        rot: new THREE.Euler(),
        spin: new THREE.Vector3(),
        age: 0,
        life: 2.0,
        size: 0.0016,
        phase: (i * 0.97) % (Math.PI * 2),
        kind: (i % 3) as 0 | 1 | 2,
      })),
    [maxCount],
  );

  useEffect(() => {
    prevEmitterWorld.current.clear();
  }, [emitters]);

  useFrame(({ clock }, rawDelta) => {
    const dt = Math.min(0.05, rawDelta);
    const t = clock.getElapsedTime();

    if (!paused) {
      // Sample current emission rate (gentle idle trickle, lush cascade during bloom)
      const rate = (isMobile ? 12 : 24) * Math.max(0, emissionScale) * Math.max(0, particleIntensity);
      spawnAccum.current += rate * dt;

      while (spawnAccum.current >= 1 && emitters.length > 0) {
        spawnAccum.current -= 1;
        const idx = cursor.current % maxCount;
        cursor.current = (cursor.current + 1) % maxCount;
        const st = pool[idx];
        const emIdx = Math.floor(Math.random() * emitters.length);
        const em = emitters[emIdx];
        const mesh = petalRefs.current.get(em.name);
        if (!mesh) continue;

        tmpWorld.copy(em.local);
        mesh.localToWorld(tmpWorld);

        // Estimate true petal edge velocity from previous frame
        const prev = prevEmitterWorld.current.get(emIdx);
        if (prev && dt > 0.001) {
          tmpVel.subVectors(tmpWorld, prev).divideScalar(dt).clampLength(0, 0.25).multiplyScalar(0.55);
          prev.copy(tmpWorld);
        } else {
          tmpVel.set(0, 0.02, 0);
          prevEmitterWorld.current.set(emIdx, tmpWorld.clone());
        }

        const rx = tmpWorld.x - 0.06;
        const rz = tmpWorld.z;
        const rLen = Math.max(0.025, Math.hypot(rx, rz));
        st.active = true;
        st.pos.copy(tmpWorld);
        st.vel.set(
          tmpVel.x + (rx / rLen) * (0.018 + Math.random() * 0.028) + (Math.random() - 0.5) * 0.02,
          tmpVel.y + 0.015 + Math.random() * 0.04,
          tmpVel.z + (rz / rLen) * (0.018 + Math.random() * 0.028) + (Math.random() - 0.5) * 0.02,
        );
        st.rot.set(Math.random() * 6.28, Math.random() * 6.28, Math.random() * 6.28);
        st.spin.set((Math.random() - 0.5) * 6.5, (Math.random() - 0.5) * 6.5, (Math.random() - 0.5) * 6.5);
        st.age = 0;
        st.life = 1.6 + Math.random() * 1.45;
        st.size = 0.0008 + Math.random() * 0.0014; // delicate 0.8 - 2.2 mm crystal shards
      }

      const drag = 3.5;
      for (let i = 0; i < maxCount; i++) {
        const st = pool[i];
        if (!st.active) continue;
        st.age += dt;
        if (st.age >= st.life) {
          st.active = false;
          continue;
        }
        const turbX = Math.sin(st.pos.y * 14 + st.phase + t * 1.2) * 0.12;
        const turbZ = Math.cos(st.pos.x * 14 + st.phase + t * 1.1) * 0.12;
        st.vel.x += (turbX - st.vel.x * drag) * dt;
        st.vel.y += (-GRAVITY * 0.14 - st.vel.y * drag) * dt;
        st.vel.z += (turbZ - st.vel.z * drag) * dt;
        st.pos.addScaledVector(st.vel, dt);

        if (st.pos.y < 0.004) {
          st.pos.y = 0.004;
          st.vel.y = Math.abs(st.vel.y) * 0.22;
          st.vel.x *= 0.65;
          st.vel.z *= 0.65;
        }

        st.rot.x += st.spin.x * dt;
        st.rot.y += st.spin.y * dt;
        st.rot.z += st.spin.z * dt;
      }
    }

    let wi = 0;
    let ri = 0;
    let fi = 0;
    for (let i = 0; i < maxCount; i++) {
      const st = pool[i];
      const u = st.active ? st.age / st.life : 1;
      const fadeIn = Math.min(1, st.age / 0.12);
      const fadeOut = Math.pow(Math.max(0, 1 - Math.max(0, (u - 0.42) / 0.58)), 1.75);
      const twinkle = 0.58 + 0.42 * Math.sin(t * 8.4 + st.phase);
      const s = st.active ? st.size * fadeIn * fadeOut * twinkle : 0;

      dummy.position.copy(st.active ? st.pos : dummy.position.set(0, -10, 0));
      dummy.rotation.copy(st.rot);
      if (st.kind === 2) {
        dummy.scale.set(s * 1.25, s * 0.18, s * 1.25);
        dummy.updateMatrix();
        flakeRef.current?.setMatrixAt(fi++, dummy.matrix);
      } else {
        dummy.scale.set(s, s * 1.65, s);
        dummy.updateMatrix();
        if (st.kind === 0) whiteDiamondRef.current?.setMatrixAt(wi++, dummy.matrix);
        else rubyDiamondRef.current?.setMatrixAt(ri++, dummy.matrix);
      }
    }

    if (whiteDiamondRef.current) {
      whiteDiamondRef.current.count = wi;
      whiteDiamondRef.current.instanceMatrix.needsUpdate = true;
    }
    if (rubyDiamondRef.current) {
      rubyDiamondRef.current.count = ri;
      rubyDiamondRef.current.instanceMatrix.needsUpdate = true;
    }
    if (flakeRef.current) {
      flakeRef.current.count = fi;
      flakeRef.current.instanceMatrix.needsUpdate = true;
    }
  });

  const third = Math.ceil(maxCount / 3);

  return (
    <group name="NS_Crystal_Sparkles">
      <instancedMesh ref={whiteDiamondRef} args={[undefined, undefined, third]} frustumCulled={false}>
        <octahedronGeometry args={[1, 0]} />
        <meshStandardMaterial color="#FFF9FF" emissive="#FFF9FF" emissiveIntensity={4.8} roughness={0.02} transparent opacity={0.96} toneMapped={false} />
      </instancedMesh>
      <instancedMesh ref={rubyDiamondRef} args={[undefined, undefined, third]} frustumCulled={false}>
        <octahedronGeometry args={[1, 0]} />
        <meshStandardMaterial color="#C51D46" emissive="#C51D46" emissiveIntensity={3.6} roughness={0.04} transparent opacity={0.94} toneMapped={false} />
      </instancedMesh>
      <instancedMesh ref={flakeRef} args={[undefined, undefined, third]} frustumCulled={false}>
        <cylinderGeometry args={[1, 1, 1, 6]} />
        <meshBasicMaterial color="#FFD8EA" transparent opacity={0.85} blending={THREE.AdditiveBlending} depthWrite={false} toneMapped={false} />
      </instancedMesh>
    </group>
  );
}
