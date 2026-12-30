import { useCallback, useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { getCrystalMaterial, windUniforms } from '../materials/crystalMaterials';
import { DetachedFlowersPool, type DetachCandidateRecord } from './DetachedFlowersPool';

interface InstanceRecord {
  proto: string;
  family: 'ruby' | 'rose' | 'iris';
  layer: string;
  sizeClass?: string;
  position: [number, number, number];
  euler: [number, number, number];
  scale: number;
  phase: number;
  gust: number;
}

interface InstanceManifest {
  totalInstances: number;
  instances: InstanceRecord[];
}

const CORE_NAMES = new Set([
  'CORE_Sclera_IvoryBed',
  'CORE_Upper_EyelidCushion',
  'CORE_Lower_EyelidCushion',
  'CORE_Rear_BotanicalGlobe',
  'CORE_Pupil_RecessedBowl',
  'CORE_Limbal_OrganicRoots',
  'CORE_Eyelid_MarginRim',
  'CORE_Cornea_OpticalDome',
  'CORE_Lower_TearMeniscus',
  'CORE_Rear_BotanicalCalyx',
  'MESH_Eyelashes_Obsidian',
]);

function attachMotionAttribute(sourceGeo: THREE.BufferGeometry, isStatic: boolean): THREE.BufferGeometry {
  const geo = sourceGeo.clone();
  const pos = geo.getAttribute('position');
  const count = pos ? pos.count : 0;
  const col = geo.getAttribute('color');
  const arr = new Float32Array(count * 4);

  if (col && !isStatic) {
    for (let i = 0; i < count; i++) {
      arr[i * 4] = col.getX(i);
      arr[i * 4 + 1] = col.getY(i);
      arr[i * 4 + 2] = col.getZ(i);
      arr[i * 4 + 3] = col.itemSize >= 4 ? col.getW(i) : 0.30;
    }
  } else {
    for (let i = 0; i < count; i++) {
      arr[i * 4] = 0.0;
      arr[i * 4 + 1] = 0.0;
      arr[i * 4 + 2] = 1.0;
      arr[i * 4 + 3] = 0.0;
    }
  }
  geo.setAttribute('aMotion', new THREE.BufferAttribute(arr, 4));
  if (col) geo.deleteAttribute('color');
  if (!geo.getAttribute('normal')) geo.computeVertexNormals();
  return geo;
}

function resolveOwnerName(obj: THREE.Object3D, knownNames: Set<string>): string | null {
  let cur: THREE.Object3D | null = obj;
  while (cur) {
    const stripped = cur.name.replace(/_Mesh\d*(_\d+)?$/i, '').replace(/\.?\d+$/, '');
    if (knownNames.has(cur.name)) return cur.name;
    if (knownNames.has(stripped)) return stripped;
    for (const kn of knownNames) {
      if (
        cur.name === kn ||
        cur.name.startsWith(kn + '_') ||
        cur.name.startsWith(kn + '.') ||
        stripped === kn ||
        (cur.name.startsWith(kn) && /^\.?\d+$/.test(cur.name.slice(kn.length)))
      ) {
        return kn;
      }
    }
    cur = cur.parent;
  }
  return null;
}

interface FloralEyeSculptureProps {
  manifest: InstanceManifest;
  windStrength: number;
  detachApiRef?: React.MutableRefObject<{
    trigger: (includePetal?: boolean, styleHint?: number) => boolean;
    reset: () => void;
    getStats: () => { active: number; totalEvents: number; aliveMotes: number; stateSummary: string[] };
  } | null>;
  onReady?: (stats: {
    instanceCount: number;
    drawCalls: number;
    triangles: number;
    instancedMeshCount: number;
    coreMeshCount: number;
  }) => void;
}

export function FloralEyeSculpture({ manifest, windStrength, detachApiRef, onReady }: FloralEyeSculptureProps) {
  const gltf = useGLTF('/models/infinity_floral_eye_assets.glb');
  const groupRef = useRef<THREE.Group>(null);
  const pupilRef = useRef<THREE.Mesh>(null);
  const gustRef = useRef({ cur: 0, vel: 0, strCur: windStrength, strVel: 0 });
  const localDetachApiRef = useRef<{
    trigger: (includePetal?: boolean, styleHint?: number) => boolean;
    reset: () => void;
    getStats: () => { active: number; totalEvents: number; aliveMotes: number; stateSummary: string[] };
  } | null>(null);
  const effectiveDetachApiRef = detachApiRef ?? localDetachApiRef;

  const built = useMemo(() => {
    const protoNames = new Set(manifest.instances.map((r) => r.proto));
    protoNames.add('SM_Ruby_DetachedPetal');
    const allKnown = new Set<string>([...CORE_NAMES, ...protoNames]);

    const coreMeshes: { key: string; owner: string; geometry: THREE.BufferGeometry; material: THREE.MeshPhysicalMaterial; renderOrder: number }[] = [];
    const protoPrims = new Map<string, { geometry: THREE.BufferGeometry; material: THREE.MeshPhysicalMaterial; matName: string; key: string }[]>();

    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((obj) => {
      if (!(obj as THREE.Mesh).isMesh) return;
      const mesh = obj as THREE.Mesh;
      const owner = resolveOwnerName(mesh, allKnown);
      if (!owner) return;

      const srcMat = Array.isArray(mesh.material) ? mesh.material[0] : mesh.material;
      const matName = srcMat?.name || 'MAT_Ruby_Deep';

      if (CORE_NAMES.has(owner)) {
        const isTransparent = owner === 'CORE_Cornea_OpticalDome' || owner === 'CORE_Lower_TearMeniscus';
        const geo = attachMotionAttribute(mesh.geometry, true);
        const mat = getCrystalMaterial(matName, false);
        coreMeshes.push({
          key: `${owner}_${mesh.uuid}`,
          owner,
          geometry: geo,
          material: mat,
          renderOrder: isTransparent ? 20 : 1,
        });
      } else if (protoNames.has(owner)) {
        const geo = attachMotionAttribute(mesh.geometry, false);
        const mat = getCrystalMaterial(matName, true);
        const list = protoPrims.get(owner) ?? [];
        list.push({ key: `${owner}_${mesh.uuid}`, geometry: geo, material: mat, matName });
        protoPrims.set(owner, list);
      }
    });

    const grouped = new Map<string, InstanceRecord[]>();
    for (const rec of manifest.instances) {
      const list = grouped.get(rec.proto) ?? [];
      list.push(rec);
      grouped.set(rec.proto, list);
    }

    const instancedObjects: THREE.InstancedMesh[] = [];
    const instMap = new Map<string, { meshes: THREE.InstancedMesh[]; records: InstanceRecord[] }>();
    const detachCandidates: DetachCandidateRecord[] = [];
    const dummy = new THREE.Object3D();
    const euler = new THREE.Euler();
    let totalTriangles = 0;

    for (const [protoName, records] of grouped.entries()) {
      const prims = protoPrims.get(protoName);
      if (!prims || records.length === 0) continue;

      const phaseArr = new Float32Array(records.length * 4);
      for (let i = 0; i < records.length; i++) {
        const r = records[i];
        phaseArr[i * 4] = r.phase;
        phaseArr[i * 4 + 1] = r.position[0];
        phaseArr[i * 4 + 2] = r.position[1];
        phaseArr[i * 4 + 3] = r.gust;

        // Strict zone filter: outer EYELIDS_* only (NEVER roses, iris, pupil, cornea!)
        if (r.layer === 'EYELIDS_SupportClusters' || r.layer === 'EYELIDS_MediumLilies' || r.layer === 'EYELIDS_HeroLilies') {
          const nx = (r.position[0] + 0.02) / 0.36;
          const ny = r.position[1] / 0.165;
          if (nx * nx + ny * ny >= 1.05) {
            detachCandidates.push({ proto: protoName, localIdx: i, family: r.family, layer: r.layer, sizeClass: r.sizeClass, position: r.position, euler: r.euler, scale: r.scale });
          }
        }
      }

      const protoMeshes: THREE.InstancedMesh[] = [];
      for (const prim of prims) {
        const geo = prim.geometry.clone();
        geo.setAttribute('aInstancePhase', new THREE.InstancedBufferAttribute(phaseArr, 4));
        const im = new THREE.InstancedMesh(geo, prim.material, records.length);
        im.name = `INST_${prim.key}`;
        im.frustumCulled = false;

        for (let i = 0; i < records.length; i++) {
          const r = records[i];
          dummy.position.set(r.position[0], r.position[1], r.position[2]);
          euler.set(r.euler[0], r.euler[1], r.euler[2], 'XYZ');
          dummy.quaternion.setFromEuler(euler);
          dummy.scale.setScalar(r.scale);
          dummy.updateMatrix();
          im.setMatrixAt(i, dummy.matrix);
        }
        im.instanceMatrix.needsUpdate = true;

        const idx = geo.getIndex();
        const trisPerInst = idx ? idx.count / 3 : geo.getAttribute('position').count / 3;
        totalTriangles += trisPerInst * records.length;
        instancedObjects.push(im);
        protoMeshes.push(im);
      }
      instMap.set(protoName, { meshes: protoMeshes, records });
    }

    for (const cm of coreMeshes) {
      const idx = cm.geometry.getIndex();
      totalTriangles += idx ? idx.count / 3 : cm.geometry.getAttribute('position').count / 3;
    }

    return {
      coreMeshes,
      instancedObjects,
      instMap,
      protoPrims,
      detachCandidates,
      totalTriangles: Math.round(totalTriangles),
      totalInstances: manifest.instances.length,
    };
  }, [gltf.scene, manifest]);

  const handleSetHidden = useCallback(
    (proto: string, localIdx: number, hidden: boolean) => {
      const entry = built.instMap.get(proto);
      if (!entry) return;
      const r = entry.records[localIdx];
      if (!r) return;
      const d = new THREE.Object3D();
      d.position.set(r.position[0], r.position[1], r.position[2]);
      d.quaternion.setFromEuler(new THREE.Euler(r.euler[0], r.euler[1], r.euler[2], 'XYZ'));
      d.scale.setScalar(hidden ? 0 : r.scale);
      d.updateMatrix();
      for (const im of entry.meshes) {
        im.setMatrixAt(localIdx, d.matrix);
        im.instanceMatrix.needsUpdate = true;
      }
    },
    [built.instMap]
  );

  useEffect(() => {
    onReady?.({
      instanceCount: built.totalInstances,
      drawCalls: built.instancedObjects.length + built.coreMeshes.length,
      triangles: built.totalTriangles,
      instancedMeshCount: built.instancedObjects.length,
      coreMeshCount: built.coreMeshes.length,
    });
    return () => {
      for (const im of built.instancedObjects) im.geometry.dispose();
      for (const cm of built.coreMeshes) cm.geometry.dispose();
    };
  }, [built, onReady]);

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.05);
    windUniforms.uTime.value += dt;
    const t = windUniforms.uTime.value;

    // Restrained critically-damped spatial breeze
    const g = gustRef.current;
    const swell = Math.pow(0.5 + 0.5 * Math.sin(t * 0.36) * 0.65 + (0.5 + 0.5 * Math.sin(t * 0.22 + 1.9)) * 0.35, 2.0);
    const omega = 1.65;
    const zeta = 1.18;
    g.strVel += ((windStrength - g.strCur) * omega * omega - g.strVel * 2 * zeta * omega) * dt;
    g.strCur += g.strVel * dt;
    g.vel += ((swell - g.cur) * 1.25 * 1.25 - g.vel * 2 * zeta * 1.25) * dt;
    g.cur += g.vel * dt;
    windUniforms.uWindStrength.value = Math.max(0, g.strCur);
    windUniforms.uGustEnvelope.value = Math.max(0, g.cur);

    // Subtle whole-eye living micro-drift (±0.30° max, preserves silhouette!)
    if (groupRef.current) {
      groupRef.current.position.y = Math.sin(t * 0.30) * 0.003;
      groupRef.current.rotation.y = Math.sin(t * 0.20 + 0.6) * 0.005;
      groupRef.current.rotation.x = Math.sin(t * 0.14 + 1.8) * 0.003;
    }

    // Smooth irregular 2-3.5% pupil micro-dilation
    if (pupilRef.current) {
      const dil = 1.0 + 0.022 * (0.5 * Math.sin(t * 0.37) + 0.32 * Math.sin(t * 0.19 + 2.1) + 0.18 * Math.sin(t * 0.071 + 4.4));
      pupilRef.current.scale.set(dil, dil, 1.0);
    }
  });

  return (
    <group ref={groupRef} name="LIVING_INFINITY_FLORAL_EYE_V7_1">
      {built.coreMeshes.map((cm) => (
        <mesh
          key={cm.key}
          ref={cm.owner === 'CORE_Pupil_RecessedBowl' ? pupilRef : undefined}
          geometry={cm.geometry}
          material={cm.material}
          renderOrder={cm.renderOrder}
          frustumCulled={false}
        />
      ))}
      {built.instancedObjects.map((im) => (
        <primitive key={im.name} object={im} />
      ))}
      <DetachedFlowersPool
        candidates={built.detachCandidates}
        protoMap={built.protoPrims}
        onSetHidden={handleSetHidden}
        apiRef={effectiveDetachApiRef}
      />
    </group>
  );
}

useGLTF.preload('/models/infinity_floral_eye_assets.glb');
