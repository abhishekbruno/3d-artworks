import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import type { PetalMeta } from '../controllers/RoseAnimationController';

// v5 Master Spec: Real-world 250 mm scale, g = 9.81 m/s^2 air-damped crystal fragments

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
  kind: 0 | 1 | 2;
}

export interface CrystalPetalSparklesProps {
  petalRefs: React.MutableRefObject<Map<string, THREE.Object3D>>;
  petalMeta: PetalMeta[];
  emissionScale: number;
  particleIntensity: number;
  paused: boolean;
  countScale: number;
}

const GRAVITY = 9.81;

export default function CrystalPetalSparkles({
  petalRefs, petalMeta, emissionScale, particleIntensity, paused, countScale,
}: CrystalPetalSparklesProps) {
  const maxCount = Math.max(24, Math.round(96 * countScale));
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
      if ((p.ring === 'Middle' || p.ring === 'OuterGuard' || p.ring === 'Outer') && p.edge_emitters_local_m.length > 0) {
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
        active: false, pos: new THREE.Vector3(0, -10, 0), vel: new THREE.Vector3(),
        rot: new THREE.Euler(), spin: new THREE.Vector3(), age: 0, life: 2.0,
        size: 0.0007, phase: (i * 0.97) % (Math.PI * 2), kind: (i % 3) as 0 | 1 | 2,
      })),
    [maxCount],
  );

  useEffect(() => { prevEmitterWorld.current.clear(); }, [emitters]);

  useFrame(({ clock }, rawDelta) => {
    const dt = Math.min(0.05, rawDelta);
    const t = clock.getElapsedTime();

    if (!paused) {
      const rate = 20 * countScale * Math.max(0, emissionScale) * Math.max(0, particleIntensity);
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
        const prev = prevEmitterWorld.current.get(emIdx);
        if (prev && dt > 0.001) {
          tmpVel.subVectors(tmpWorld, prev).divideScalar(dt).clampLength(0, 0.14).multiplyScalar(0.5);
          prev.copy(tmpWorld);
        } else {
          tmpVel.set(0, 0.01, 0);
          prevEmitterWorld.current.set(emIdx, tmpWorld.clone());
        }

        const rx = tmpWorld.x - 0.04;
        const rz = tmpWorld.z;
        const rLen = Math.max(0.015, Math.hypot(rx, rz));
        st.active = true;
        st.pos.copy(tmpWorld);
        st.vel.set(
          tmpVel.x + (rx / rLen) * (0.010 + Math.random() * 0.015) + (Math.random() - 0.5) * 0.01,
          tmpVel.y + 0.008 + Math.random() * 0.022,
          tmpVel.z + (rz / rLen) * (0.010 + Math.random() * 0.015) + (Math.random() - 0.5) * 0.01,
        );
        st.rot.set(Math.random() * 6.28, Math.random() * 6.28, Math.random() * 6.28);
        st.spin.set((Math.random() - 0.5) * 6.0, (Math.random() - 0.5) * 6.0, (Math.random() - 0.5) * 6.0);
        st.age = 0;
        st.life = 1.6 + Math.random() * 1.4;
        st.size = 0.00038 + Math.random() * 0.00072; // 0.38 - 1.1 mm metric crystals
      }

      const drag = 3.6;
      for (let i = 0; i < maxCount; i++) {
        const st = pool[i];
        if (!st.active) continue;
        st.age += dt;
        if (st.age >= st.life) { st.active = false; continue; }
        st.vel.x += (Math.sin(st.pos.y * 28 + st.phase + t * 1.2) * 0.055 - st.vel.x * drag) * dt;
        st.vel.y += (-GRAVITY * 0.065 - st.vel.y * drag) * dt;
        st.vel.z += (Math.cos(st.pos.x * 28 + st.phase + t * 1.1) * 0.055 - st.vel.z * drag) * dt;
        st.pos.addScaledVector(st.vel, dt);
        if (st.pos.y < 0.002) { st.pos.y = 0.002; st.vel.y = Math.abs(st.vel.y) * 0.22; st.vel.x *= 0.65; st.vel.z *= 0.65; }
        st.rot.x += st.spin.x * dt; st.rot.y += st.spin.y * dt; st.rot.z += st.spin.z * dt;
      }
    }

    let wi = 0, ri = 0, fi = 0;
    for (let i = 0; i < maxCount; i++) {
      const st = pool[i];
      const u = st.active ? st.age / st.life : 1;
      const s = st.active ? st.size * Math.min(1, st.age / 0.12) * Math.pow(Math.max(0, 1 - Math.max(0, (u - 0.42) / 0.58)), 1.7) * (0.58 + 0.42 * Math.sin(t * 8.4 + st.phase)) : 0;
      dummy.position.copy(st.active ? st.pos : dummy.position.set(0, -10, 0));
      dummy.rotation.copy(st.rot);
      if (st.kind === 2) {
        dummy.scale.set(s * 1.25, s * 0.18, s * 1.25); dummy.updateMatrix();
        flakeRef.current?.setMatrixAt(fi++, dummy.matrix);
      } else {
        dummy.scale.set(s, s * 1.65, s); dummy.updateMatrix();
        if (st.kind === 0) whiteDiamondRef.current?.setMatrixAt(wi++, dummy.matrix);
        else rubyDiamondRef.current?.setMatrixAt(ri++, dummy.matrix);
      }
    }
    if (whiteDiamondRef.current) { whiteDiamondRef.current.count = wi; whiteDiamondRef.current.instanceMatrix.needsUpdate = true; }
    if (rubyDiamondRef.current) { rubyDiamondRef.current.count = ri; rubyDiamondRef.current.instanceMatrix.needsUpdate = true; }
    if (flakeRef.current) { flakeRef.current.count = fi; flakeRef.current.instanceMatrix.needsUpdate = true; }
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
