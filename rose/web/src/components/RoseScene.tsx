import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { useFrame, useThree, ThreeEvent } from '@react-three/fiber';
import { Environment, Lightformer, OrbitControls, useGLTF } from '@react-three/drei';
import { EffectComposer, Bloom, Vignette, ToneMapping } from '@react-three/postprocessing';
import { ToneMappingMode } from 'postprocessing';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import ObsidianMirrorFloor from './ObsidianMirrorFloor';
import CrystalFairyDust from './CrystalFairyDust';
import CrystalPetalSparkles from './CrystalPetalSparkles';
import {
  PresentationMode,
  RoseBloomMetadata,
  BloomTimelineState,
  evaluatePetalOpen,
  getPetalWindow,
  getStandardBloomState,
  getVideoModeState,
} from '../controllers/RoseAnimationController';

export type CameraPreset = 'landscape' | 'portrait' | 'closeup';

export interface RoseSceneProps {
  mode: PresentationMode;
  cameraPreset: CameraPreset;
  hologramMode: boolean;
  autoRotate: boolean;
  paused: boolean;
  lightingIntensity: number;
  particleIntensity: number;
  selectedPetal: string | null;
  onSelectPetal: (name: string | null) => void;
  resetSignal: number;
  bloomTriggerSignal: number;
  budResetSignal: number;
  initialBloomTimeS: number | null;
  onTimelineUpdate: (state: BloomTimelineState) => void;
  onSceneReady: () => void;
  isMobile: boolean;
}

// Complete rose fills ~58-62% of viewport height with seamless #020204 floor reflection beneath!
const CAMERA_PRESETS: Record<CameraPreset, { pos: THREE.Vector3; target: THREE.Vector3; fov: number }> = {
  landscape: { pos: new THREE.Vector3(-0.42, 0.64, 1.72), target: new THREE.Vector3(0.05, 0.28, 0.0), fov: 38 },
  portrait:  { pos: new THREE.Vector3(-0.38, 0.66, 2.22), target: new THREE.Vector3(0.05, 0.26, 0.0), fov: 42 },
  closeup:   { pos: new THREE.Vector3(-0.14, 0.80, 0.36), target: new THREE.Vector3(0.075, 0.68, -0.01), fov: 36 },
};

function seededPetal(i: number, salt: number) {
  const x = Math.sin(i * 19.13 + salt * 73.91) * 43758.5453;
  return x - Math.floor(x);
}

export default function RoseScene(props: RoseSceneProps) {
  const {
    mode,
    cameraPreset,
    hologramMode,
    autoRotate,
    paused,
    lightingIntensity,
    particleIntensity,
    selectedPetal,
    onSelectPetal,
    resetSignal,
    bloomTriggerSignal,
    budResetSignal,
    initialBloomTimeS,
    onTimelineUpdate,
    onSceneReady,
    isMobile,
  } = props;

  const { camera } = useThree();
  const controlsRef = useRef<OrbitControlsImpl>(null);
  const roseGroupRef = useRef<THREE.Group>(null);
  const userDraggingRef = useRef(false);
  const [metadata, setMetadata] = useState<RoseBloomMetadata | null>(null);
  const { scene } = useGLTF('/models/HolographicRubyRose_Bloom.glb');

  const petalRefs = useRef<Map<string, THREE.Object3D>>(new Map());
  const petalBaseQuats = useRef<Map<string, THREE.Quaternion>>(new Map());
  const petalMaterials = useRef<Map<string, THREE.MeshPhysicalMaterial>>(new Map());
  const metaMap = useMemo(() => {
    const m = new Map<string, RoseBloomMetadata['petals'][0]>();
    if (metadata) metadata.petals.forEach((p) => m.set(p.name, p));
    return m;
  }, [metadata]);

  const bloomClockRef = useRef(initialBloomTimeS !== null ? initialBloomTimeS : 0);
  const videoClockRef = useRef(0);
  const floatClockRef = useRef(0);
  const holoBlendRef = useRef(hologramMode ? 1 : 0);
  const sparkleScaleRef = useRef(0.35);
  const lastUiPushRef = useRef(-1);
  const tmpEuler = useMemo(() => new THREE.Euler(0, 0, 0, 'XYZ'), []);
  const tmpDeltaQ = useMemo(() => new THREE.Quaternion(), []);

  useEffect(() => {
    let alive = true;
    fetch('/models/rose_bloom_metadata.json')
      .then((r) => r.json())
      .then((d: RoseBloomMetadata) => {
        if (alive) setMetadata(d);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  // Physically based IOR 1.52 ruby crystal glass with subtle per-petal variation!
  const roseRoot = useMemo(() => {
    const rootClone = scene.clone(true);
    const pMap = new Map<string, THREE.Object3D>();
    const qMap = new Map<string, THREE.Quaternion>();
    const mMap = new Map<string, THREE.MeshPhysicalMaterial>();

    const deepRuby = new THREE.Color('#560016');
    const innerCrimson = new THREE.Color('#7C102D');
    const rubyRed = new THREE.Color('#8F001F');
    const transmittedRed = new THREE.Color('#C51D46');
    const edgeHighlight = new THREE.Color('#FFE3E8');
    const crystalWhite = new THREE.Color('#FFF9FF');
    const stemGreen = new THREE.Color('#274632');
    const stemDark = new THREE.Color('#11231A');
    const leafGreen = new THREE.Color('#54755B');

    let petalIdx = 0;
    rootClone.traverse((child) => {
      if (!(child instanceof THREE.Mesh)) return;
      const n = child.name;
      child.castShadow = true;
      child.receiveShadow = true;

      if (n.includes('Petal')) {
        const i = petalIdx++;
        const isCentral = n.includes('Central');
        const isInner = n.includes('Inner');
        const isMiddle = n.includes('Middle');
        const rVar = seededPetal(i, 1);
        const tVar = seededPetal(i, 2);
        const cVar = seededPetal(i, 3);

        const baseColor = (isCentral ? deepRuby : isInner ? innerCrimson : isMiddle ? rubyRed : transmittedRed)
          .clone()
          .offsetHSL(0, (cVar - 0.5) * 0.04, (cVar - 0.5) * 0.035);

        const mat = new THREE.MeshPhysicalMaterial({
          color: baseColor,
          metalness: 0.0,
          roughness: (isCentral ? 0.028 : isInner ? 0.024 : isMiddle ? 0.019 : 0.015) + rVar * 0.018,
          transmission: isCentral ? 0.58 : isInner ? 0.72 : isMiddle ? 0.82 : 0.90,
          thickness: (isCentral ? 0.024 : isInner ? 0.019 : isMiddle ? 0.014 : 0.010) + tVar * 0.004,
          ior: 1.52,
          attenuationColor: isCentral ? deepRuby : rubyRed,
          attenuationDistance: isCentral ? 0.020 : isInner ? 0.032 : isMiddle ? 0.046 : 0.062,
          clearcoat: 1.0,
          clearcoatRoughness: 0.010,
          iridescence: 0.22,
          iridescenceIOR: 1.52,
          reflectivity: 0.98,
          specularIntensity: 1.0,
          specularColor: edgeHighlight,
          sheen: 0.28,
          sheenColor: crystalWhite,
          emissive: new THREE.Color('#7C102D'),
          emissiveIntensity: 0.055,
          envMapIntensity: 1.9 + rVar * 0.35,
          side: THREE.DoubleSide,
        });
        child.material = mat;
        pMap.set(n, child);
        qMap.set(n, child.quaternion.clone());
        mMap.set(n, mat);
      } else if (n.includes('Leaf')) {
        child.material = new THREE.MeshPhysicalMaterial({
          color: leafGreen,
          metalness: 0.0,
          roughness: 0.048,
          transmission: 0.68,
          thickness: 0.009,
          ior: 1.52,
          attenuationColor: stemDark,
          attenuationDistance: 0.038,
          clearcoat: 1.0,
          clearcoatRoughness: 0.018,
          emissive: new THREE.Color('#162E20'),
          emissiveIntensity: 0.03,
          envMapIntensity: 1.45,
          side: THREE.DoubleSide,
        });
      } else {
        child.material = new THREE.MeshPhysicalMaterial({
          color: stemGreen,
          metalness: 0.0,
          roughness: 0.058,
          transmission: 0.45,
          thickness: 0.014,
          ior: 1.52,
          attenuationColor: stemDark,
          attenuationDistance: 0.028,
          clearcoat: 0.96,
          clearcoatRoughness: 0.022,
          envMapIntensity: 1.25,
        });
      }
    });

    petalRefs.current = pMap;
    petalBaseQuats.current = qMap;
    petalMaterials.current = mMap;
    return rootClone;
  }, [scene]);

  useEffect(() => {
    onSceneReady();
  }, [roseRoot, onSceneReady]);

  useEffect(() => {
    if (bloomTriggerSignal > 0) {
      bloomClockRef.current = 0;
      videoClockRef.current = 0;
    }
  }, [bloomTriggerSignal]);

  useEffect(() => {
    if (budResetSignal > 0) {
      bloomClockRef.current = 0;
      videoClockRef.current = 0;
    }
  }, [budResetSignal]);

  useEffect(() => {
    const preset = CAMERA_PRESETS[cameraPreset];
    camera.position.copy(preset.pos);
    if (camera instanceof THREE.PerspectiveCamera) {
      camera.fov = preset.fov;
      camera.updateProjectionMatrix();
    }
    if (controlsRef.current) {
      controlsRef.current.target.copy(preset.target);
      controlsRef.current.update();
    }
  }, [cameraPreset, resetSignal, camera]);

  useFrame((_, rawDelta) => {
    const dt = Math.min(0.05, rawDelta);
    if (!paused) {
      floatClockRef.current += dt;
      if (mode === 'video') {
        videoClockRef.current = (videoClockRef.current + dt) % 20.0;
      } else if (mode === 'wallpaper') {
        bloomClockRef.current = Math.max(bloomClockRef.current, 10.5) + dt;
      } else {
        bloomClockRef.current += dt;
      }
    }

    const tFloat = floatClockRef.current;
    let state: BloomTimelineState;
    let effectiveBloomT: number;

    if (mode === 'video') {
      const vs = getVideoModeState(videoClockRef.current);
      state = vs;
      effectiveBloomT = vs.mappedBloomTimeS;
    } else if (mode === 'wallpaper') {
      state = { phase: 'idle', phaseLabel: 'Live Wallpaper', progress: 1, sparkleEmissionScale: 0.28, videoTimeS: 0 };
      effectiveBloomT = 12.0;
    } else {
      state = getStandardBloomState(bloomClockRef.current);
      effectiveBloomT = bloomClockRef.current;
    }

    sparkleScaleRef.current = state.sparkleEmissionScale;

    if (lastUiPushRef.current < 0 || tFloat - lastUiPushRef.current > 0.08 || bloomClockRef.current === 0) {
      lastUiPushRef.current = tFloat;
      onTimelineUpdate(state);
    }

    const targetHolo = hologramMode ? 1 : 0;
    holoBlendRef.current += (targetHolo - holoBlendRef.current) * Math.min(1, dt * 5.0);
    const h = holoBlendRef.current;

    petalRefs.current.forEach((obj, name) => {
      const meta = metaMap.get(name);
      const baseQ = petalBaseQuats.current.get(name);
      if (!meta || !baseQ) return;

      const [t0, t1] = getPetalWindow(meta);
      const openK = evaluatePetalOpen(effectiveBloomT, t0, t1, 0.048);
      const idleWeight = Math.min(1, Math.max(0, (effectiveBloomT - 8.2) / 1.5));
      const breatheRad = THREE.MathUtils.degToRad(1.0) * Math.sin(tFloat * 1.12 + meta.index * 0.47) * idleWeight;

      // Positive R_z in Three.js pulls +X petal upward/inward into a tight closed ruby bud
      const closedRad = THREE.MathUtils.degToRad(Math.abs(meta.closed_pitch_deg));
      const angle = closedRad * (1 - openK) + breatheRad;
      tmpEuler.set(0, 0, angle);
      tmpDeltaQ.setFromEuler(tmpEuler);
      obj.quaternion.copy(baseQ).multiply(tmpDeltaQ);

      if (obj instanceof THREE.Mesh && obj.morphTargetInfluences && obj.morphTargetInfluences.length > 0) {
        obj.morphTargetInfluences[0] = THREE.MathUtils.clamp(1 - openK * 1.02, 0, 1);
      }

      const mat = petalMaterials.current.get(name);
      if (mat) {
        if (selectedPetal === name) {
          mat.emissive.set('#FFF9FF');
          mat.emissiveIntensity = 1.35;
        } else {
          const scan = 0.65 + 0.35 * Math.sin(tFloat * 3.6 + meta.index * 0.85);
          const baseE = 0.055 * lightingIntensity;
          const holoE = (0.95 + 0.72 * scan) * lightingIntensity;
          mat.emissive.set(h > 0.25 ? '#C51D46' : '#7C102D');
          mat.emissiveIntensity = baseE * (1 - h) + holoE * h;
        }
        mat.envMapIntensity = 1.85 * Math.max(0.35, lightingIntensity);
      }
    });

    if (roseGroupRef.current) {
      const floatY = Math.sin(tFloat * Math.PI * 2 * 0.25) * 0.02;
      const driftX = Math.sin(tFloat * 0.62) * 0.004;
      const driftZ = Math.cos(tFloat * 0.51) * 0.0035;
      roseGroupRef.current.position.set(driftX, floatY, driftZ);
      if ((autoRotate || mode === 'wallpaper') && !paused && !userDraggingRef.current && cameraPreset !== 'closeup') {
        const rotSpeed = mode === 'wallpaper' ? 0.11 : 0.18;
        roseGroupRef.current.rotation.y += dt * rotSpeed;
      }
    }

    if (mode === 'video' && !userDraggingRef.current && videoClockRef.current >= 15.0) {
      const p = (videoClockRef.current - 15.0) / 5.0;
      const basePreset = CAMERA_PRESETS[cameraPreset];
      const az = THREE.MathUtils.degToRad(-14 + 26 * Math.sin(p * Math.PI));
      const dist = basePreset.pos.length() - 0.16 * Math.sin(p * Math.PI);
      camera.position.set(Math.sin(az) * dist, basePreset.pos.y + 0.07 * Math.sin(p * Math.PI), Math.cos(az) * dist);
      if (controlsRef.current) {
        controlsRef.current.target.set(0.05, basePreset.target.y + 0.05 * Math.sin(p * Math.PI), 0);
        controlsRef.current.update();
      }
    }
  });

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    if (mode === 'wallpaper') return;
    const nm = e.object?.name || '';
    if (nm.includes('Petal')) {
      e.stopPropagation();
      onSelectPetal(selectedPetal === nm ? null : nm);
    }
  };

  return (
    <>
      {/* Infinite pure #020204 void — floor merges seamlessly with zero horizon line */}
      <color attach="background" args={['#020204']} />
      <fog attach="fog" args={['#020204', 2.8, 8.8]} />

      {/* Crisp pinpoint studio softbox reflection environment for cut-crystal petal edges */}
      <Environment resolution={512} frames={1}>
        <Lightformer form="rect" intensity={2.2 * lightingIntensity} color="#FFF9FF" position={[0, 2.5, 0.3]} rotation={[Math.PI / 2, 0, 0]} scale={[2.4, 0.45, 1]} />
        <Lightformer form="rect" intensity={4.6 * lightingIntensity} color="#FFD8EA" position={[-2.2, 1.05, 0.2]} rotation={[0, Math.PI / 2.2, 0]} scale={[0.26, 1.8, 1]} />
        <Lightformer form="rect" intensity={4.8 * lightingIntensity} color="#F2F6FF" position={[2.2, 1.05, 0.2]} rotation={[0, -Math.PI / 2.2, 0]} scale={[0.26, 1.8, 1]} />
        <Lightformer form="ring" intensity={5.2 * lightingIntensity} color="#FFE3E8" position={[0, 0.92, -2.2]} rotation={[0, 0, 0]} scale={1.1} />
      </Environment>

      {/* Dark cinematic crystal lighting — zero floor overexposure */}
      <ambientLight intensity={0.10 * lightingIntensity} color="#1A0E16" />
      <spotLight position={[0.42, 1.95, 1.28]} angle={0.48} penumbra={0.92} intensity={3.2 * lightingIntensity} color="#FFF9FF" />
      <directionalLight position={[-1.6, 1.15, 0.25]} intensity={2.2 * lightingIntensity} color="#FFD8EA" />
      <directionalLight position={[1.65, 1.12, 0.35]} intensity={2.4 * lightingIntensity} color="#F2F6FF" />
      <pointLight position={[0.05, 0.86, -0.92]} intensity={3.8 * lightingIntensity} color="#C51D46" distance={3.2} />
      <pointLight position={[-0.28, 0.48, 0.95]} intensity={0.55 * lightingIntensity} color="#FFE3E8" distance={2.4} />

      {/* Seamless infinite #020204 obsidian mirror floor with Fresnel & micro-roughness */}
      <ObsidianMirrorFloor isMobile={isMobile} reflectivity={0.78} fadeStart={1.35} fadeEnd={5.6} />

      {/* Hero rose floats alone — zero circular platform! */}
      <group ref={roseGroupRef} onClick={handleClick}>
        <primitive object={roseRoot} />
      </group>

      {/* World-space petal-emitted falling crystal sparkles inheriting live petal velocity! */}
      <CrystalPetalSparkles
        petalRefs={petalRefs}
        petalMeta={metadata?.petals ?? []}
        emissionScale={sparkleScaleRef.current}
        particleIntensity={particleIntensity}
        paused={paused}
        isMobile={isMobile}
      />

      {/* Multi-type fairy dust: hexagonal flakes, diamonds, 4-point star glints & distant motes */}
      <CrystalFairyDust intensity={particleIntensity} paused={paused} isMobile={isMobile} />

      <OrbitControls
        ref={controlsRef}
        target={[0.05, 0.28, 0.0]}
        enableDamping
        dampingFactor={0.06}
        minDistance={0.22}
        maxDistance={3.6}
        maxPolarAngle={Math.PI * 0.492}
        onStart={() => {
          userDraggingRef.current = true;
        }}
        onEnd={() => {
          userDraggingRef.current = false;
        }}
      />

      <EffectComposer multisampling={isMobile ? 0 : 4}>
        <Bloom mipmapBlur luminanceThreshold={1.12} intensity={0.30} radius={0.48} />
        <Vignette eskil={false} offset={0.22} darkness={0.46} />
        <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
      </EffectComposer>
    </>
  );
}

useGLTF.preload('/models/HolographicRubyRose_Bloom.glb');
