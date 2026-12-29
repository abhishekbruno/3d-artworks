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
  QualityPreset,
  QUALITY_CONFIG,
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
  qualityPreset: QualityPreset;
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
}

// Authoritative 250 mm real-world metric framing (rose hovers 30 mm above 360 mm obsidian disc!)
const CAMERA_PRESETS: Record<CameraPreset, { pos: THREE.Vector3; target: THREE.Vector3; fov: number }> = {
  landscape: { pos: new THREE.Vector3(-0.20, 0.25, 0.72), target: new THREE.Vector3(0.03, 0.11, 0.0), fov: 36 },
  portrait:  { pos: new THREE.Vector3(-0.18, 0.24, 0.88), target: new THREE.Vector3(0.03, 0.11, 0.0), fov: 40 },
  closeup:   { pos: new THREE.Vector3(-0.07, 0.30, 0.18), target: new THREE.Vector3(0.055, 0.225, 0.0), fov: 36 },
};

function seeded(i: number, salt: number) {
  const x = Math.sin(i * 19.13 + salt * 73.91) * 43758.5453;
  return x - Math.floor(x);
}

export default function RoseScene(props: RoseSceneProps) {
  const {
    mode, cameraPreset, qualityPreset, hologramMode, autoRotate, paused,
    lightingIntensity, particleIntensity, selectedPetal, onSelectPetal,
    resetSignal, bloomTriggerSignal, budResetSignal, initialBloomTimeS,
    onTimelineUpdate, onSceneReady,
  } = props;

  const qCfg = QUALITY_CONFIG[qualityPreset];
  const { camera } = useThree();
  const controlsRef = useRef<OrbitControlsImpl>(null);
  const roseGroupRef = useRef<THREE.Group>(null);
  const userDraggingRef = useRef(false);
  const [metadata, setMetadata] = useState<RoseBloomMetadata | null>(null);
  const { scene } = useGLTF('/models/HolographicRubyRose_MasterV5.glb');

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
    fetch('/models/rose_v5_metadata.json')
      .then((r) => r.json())
      .then((d: RoseBloomMetadata) => { if (alive) setMetadata(d); })
      .catch(() => { });
    return () => { alive = false; };
  }, []);

  // Beer-Lambert-inspired physically based blown-glass crystal materials (IOR 1.52 - 1.56)
  const roseRoot = useMemo(() => {
    const rootClone = scene.clone(true);
    const pMap = new Map<string, THREE.Object3D>();
    const qMap = new Map<string, THREE.Quaternion>();
    const mMap = new Map<string, THREE.MeshPhysicalMaterial>();

    const innerHex = new THREE.Color('#6E0622');
    const midHex = new THREE.Color('#960628');
    const outerHex = new THREE.Color('#DF4A72');
    const rimPink = new THREE.Color('#FFE3E8');
    const crystalWhite = new THREE.Color('#FFF9FF');
    const stemGreen = new THREE.Color('#2B5038');
    const stemDark = new THREE.Color('#152B1E');
    const leafGreen = new THREE.Color('#5B8062');
    const thornCol = new THREE.Color('#3B242B');

    let pi = 0;
    rootClone.traverse((child) => {
      if (!(child instanceof THREE.Mesh)) return;
      const n = child.name;
      if (n.includes('Petal')) {
        const i = pi++;
        const isInner = n.includes('Inner');
        const isMid = n.includes('Mid');
        const rv = seeded(i, 1);
        const tv = seeded(i, 2);
        const mat = new THREE.MeshPhysicalMaterial({
          color: (isInner ? innerHex : isMid ? midHex : outerHex).clone().offsetHSL(0, (rv - 0.5) * 0.04, (rv - 0.5) * 0.03),
          metalness: 0.0,
          roughness: (isInner ? 0.024 : isMid ? 0.020 : 0.015) + rv * 0.014,
          transmission: isInner ? 0.72 : isMid ? 0.84 : 0.92,
          thickness: (isInner ? 0.004 : isMid ? 0.0034 : 0.0028) + tv * 0.001,
          ior: isInner ? 1.55 : isMid ? 1.54 : 1.56,
          attenuationColor: isInner ? new THREE.Color('#4B0013') : isMid ? new THREE.Color('#6E001C') : new THREE.Color('#A8143A'),
          attenuationDistance: isInner ? 0.009 : isMid ? 0.016 : 0.026,
          clearcoat: 1.0,
          clearcoatRoughness: 0.009,
          iridescence: 0.16,
          iridescenceIOR: 1.52,
          specularIntensity: 1.0,
          specularColor: rimPink,
          sheen: 0.28,
          sheenColor: crystalWhite,
          emissive: new THREE.Color('#7C102D'),
          emissiveIntensity: 0.06,
          envMapIntensity: 1.95,
          side: THREE.DoubleSide,
        });
        child.material = mat;
        pMap.set(n, child);
        qMap.set(n, child.quaternion.clone());
        mMap.set(n, mat);
      } else if (n.includes('Leaf')) {
        child.material = new THREE.MeshPhysicalMaterial({
          color: leafGreen, metalness: 0.0, roughness: 0.028, transmission: 0.72,
          thickness: 0.0016, ior: 1.52, attenuationColor: stemDark, attenuationDistance: 0.014,
          clearcoat: 1.0, clearcoatRoughness: 0.014, emissive: new THREE.Color('#162E20'), emissiveIntensity: 0.04, envMapIntensity: 1.55,
        });
      } else if (n.includes('Thorn')) {
        child.material = new THREE.MeshPhysicalMaterial({
          color: thornCol, metalness: 0.0, roughness: 0.024, transmission: 0.62,
          thickness: 0.003, ior: 1.52, attenuationColor: new THREE.Color('#260812'), attenuationDistance: 0.010,
          clearcoat: 1.0, clearcoatRoughness: 0.012, envMapIntensity: 1.4,
        });
      } else {
        child.material = new THREE.MeshPhysicalMaterial({
          color: stemGreen, metalness: 0.0, roughness: 0.030, transmission: 0.66,
          thickness: 0.004, ior: 1.52, attenuationColor: stemDark, attenuationDistance: 0.012,
          clearcoat: 1.0, clearcoatRoughness: 0.014, envMapIntensity: 1.4,
        });
      }
    });

    petalRefs.current = pMap;
    petalBaseQuats.current = qMap;
    petalMaterials.current = mMap;
    return rootClone;
  }, [scene]);

  useEffect(() => { onSceneReady(); }, [roseRoot, onSceneReady]);
  useEffect(() => { if (bloomTriggerSignal > 0) { bloomClockRef.current = 0; videoClockRef.current = 0; } }, [bloomTriggerSignal]);
  useEffect(() => { if (budResetSignal > 0) { bloomClockRef.current = 0; videoClockRef.current = 0; } }, [budResetSignal]);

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
      if (mode === 'video') videoClockRef.current = (videoClockRef.current + dt) % 20.0;
      else if (mode === 'wallpaper') bloomClockRef.current = Math.max(bloomClockRef.current, 11.0) + dt;
      else bloomClockRef.current += dt;
    }

    const tFloat = floatClockRef.current;
    let state: BloomTimelineState;
    let effT: number;
    if (mode === 'video') { const vs = getVideoModeState(videoClockRef.current); state = vs; effT = vs.mappedBloomTimeS; }
    else if (mode === 'wallpaper') { state = { phase: 'idle', phaseLabel: 'Live Wallpaper', progress: 1, sparkleEmissionScale: 0.28, videoTimeS: 0 }; effT = 12.0; }
    else { state = getStandardBloomState(bloomClockRef.current); effT = bloomClockRef.current; }

    sparkleScaleRef.current = state.sparkleEmissionScale;
    if (lastUiPushRef.current < 0 || tFloat - lastUiPushRef.current > 0.08 || bloomClockRef.current === 0) {
      lastUiPushRef.current = tFloat;
      onTimelineUpdate(state);
    }

    holoBlendRef.current += ((hologramMode ? 1 : 0) - holoBlendRef.current) * Math.min(1, dt * 5.0);
    const h = holoBlendRef.current;

    petalRefs.current.forEach((obj, name) => {
      const meta = metaMap.get(name);
      const baseQ = petalBaseQuats.current.get(name);
      if (!meta || !baseQ) return;
      const [t0, t1] = getPetalWindow(meta);
      const openK = evaluatePetalOpen(effT, t0, t1, 0.045);
      const breathe = THREE.MathUtils.degToRad(0.9) * Math.sin(tFloat * 1.1 + meta.index * 0.45) * Math.min(1, Math.max(0, (effT - 8.5) / 1.5));
      // GLB rest pose baked frame-1 closed pitch (+abs(closed_pitch_deg) around local glTF Z); rotate by -abs * openK to open cleanly to exact frame-330 pose.
      const angle = -THREE.MathUtils.degToRad(Math.abs(meta.closed_pitch_deg)) * openK + breathe;
      tmpEuler.set(0, 0, angle);
      tmpDeltaQ.setFromEuler(tmpEuler);
      obj.quaternion.copy(baseQ).multiply(tmpDeltaQ);

      if (obj instanceof THREE.Mesh && obj.morphTargetInfluences && obj.morphTargetInfluences.length > 0) {
        obj.morphTargetInfluences[0] = THREE.MathUtils.clamp(1 - openK * 1.02, 0, 1);
      }
      const mat = petalMaterials.current.get(name);
      if (mat) {
        if (selectedPetal === name) { mat.emissive.set('#FFF9FF'); mat.emissiveIntensity = 1.4; }
        else {
          const scan = 0.65 + 0.35 * Math.sin(tFloat * 3.6 + meta.index * 0.85);
          mat.emissive.set(h > 0.25 ? '#C51D46' : '#7C102D');
          mat.emissiveIntensity = (0.06 * (1 - h) + (0.95 + 0.72 * scan) * h) * lightingIntensity;
        }
        mat.envMapIntensity = 1.95 * Math.max(0.35, lightingIntensity);
      }
    });

    // Hover 30 mm (+/- 4.5 mm @ 0.25 Hz) tilted 20 deg clockwise!
    if (roseGroupRef.current) {
      roseGroupRef.current.position.set(
        Math.sin(tFloat * 0.7) * 0.002,
        0.0 + Math.sin(tFloat * Math.PI * 2 * 0.25) * 0.0045,
        Math.cos(tFloat * 0.6) * 0.0018,
      );
      if ((autoRotate || mode === 'wallpaper') && !paused && !userDraggingRef.current && cameraPreset !== 'closeup') {
        roseGroupRef.current.rotation.y += dt * (mode === 'wallpaper' ? 0.10 : 0.18);
      }
    }
  });

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    if (mode === 'wallpaper') return;
    const nm = e.object?.name || '';
    if (nm.includes('Petal')) { e.stopPropagation(); onSelectPetal(selectedPetal === nm ? null : nm); }
  };

  return (
    <>
      <color attach="background" args={['#020204']} />
      <fog attach="fog" args={['#020204', 1.4, 4.5]} />

      <Environment resolution={512} frames={1}>
        <Lightformer form="rect" intensity={2.6 * lightingIntensity} color="#FFF9FF" position={[0, 1.2, 0.15]} rotation={[Math.PI / 2, 0, 0]} scale={[1.2, 0.25, 1]} />
        <Lightformer form="rect" intensity={5.0 * lightingIntensity} color="#FFD8EA" position={[-1.1, 0.55, 0.1]} rotation={[0, Math.PI / 2.2, 0]} scale={[0.14, 0.9, 1]} />
        <Lightformer form="rect" intensity={5.2 * lightingIntensity} color="#F2F6FF" position={[1.1, 0.55, 0.1]} rotation={[0, -Math.PI / 2.2, 0]} scale={[0.14, 0.9, 1]} />
        <Lightformer form="ring" intensity={5.4 * lightingIntensity} color="#FFE3E8" position={[0, 0.45, -1.0]} rotation={[0, 0, 0]} scale={0.55} />
      </Environment>

      <ambientLight intensity={0.14 * lightingIntensity} color="#1A0E16" />
      <spotLight position={[0.18, 0.95, 0.62]} angle={0.48} penumbra={0.92} intensity={2.6 * lightingIntensity} color="#FFF9FF" />
      <directionalLight position={[-0.8, 0.55, 0.12]} intensity={2.2 * lightingIntensity} color="#FFD8EA" />
      <directionalLight position={[0.85, 0.55, 0.15]} intensity={2.4 * lightingIntensity} color="#F2F6FF" />
      <pointLight position={[0.03, 0.42, -0.45]} intensity={1.8 * lightingIntensity} color="#C51D46" distance={2.0} />

      {/* 360 mm x 10 mm bevelled obsidian mirror disc with live planar reflection & pink caustics! */}
      <ObsidianMirrorFloor resolution={qCfg.reflRes} reflectivity={0.86} paused={paused} />

      <group ref={roseGroupRef} onClick={handleClick}>
        <primitive object={roseRoot} />
      </group>

      <CrystalPetalSparkles
        petalRefs={petalRefs}
        petalMeta={metadata?.petals ?? []}
        emissionScale={sparkleScaleRef.current}
        particleIntensity={particleIntensity}
        paused={paused}
        countScale={qCfg.sparkleScale}
      />

      <CrystalFairyDust intensity={particleIntensity} paused={paused} countScale={qCfg.dustScale} />

      <OrbitControls
        ref={controlsRef}
        target={[0.03, 0.11, 0.0]}
        enableDamping
        dampingFactor={0.06}
        minDistance={0.10}
        maxDistance={1.65}
        maxPolarAngle={Math.PI * 0.49}
        onStart={() => { userDraggingRef.current = true; }}
        onEnd={() => { userDraggingRef.current = false; }}
      />

      <EffectComposer multisampling={qCfg.multisampling}>
        <Bloom mipmapBlur luminanceThreshold={1.14} intensity={0.28} radius={0.46} />
        <Vignette eskil={false} offset={0.22} darkness={0.42} />
        <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
      </EffectComposer>
    </>
  );
}

useGLTF.preload('/models/HolographicRubyRose_MasterV5.glb');
