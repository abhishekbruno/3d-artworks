import { useEffect, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import * as THREE from 'three';

export type CameraPresetKey = 'front' | 'threeQuarter' | 'side' | 'rear' | 'macro' | 'floor';

export const CAMERA_PRESETS: Record<
  CameraPresetKey,
  { pos: [number, number, number]; target: [number, number, number] }
> = {
  front: { pos: [0.0, 0.02, 1.38], target: [0.0, 0.0, 0.02] },
  threeQuarter: { pos: [0.84, 0.16, 1.02], target: [0.0, 0.0, 0.02] },
  side: { pos: [-1.28, 0.0, 0.0], target: [0.0, 0.0, 0.0] },
  rear: { pos: [0.0, 0.02, -1.36], target: [0.0, 0.0, -0.04] },
  macro: { pos: [0.16, 0.04, 0.44], target: [0.08, 0.01, 0.06] },
  floor: { pos: [0.34, 0.04, 1.65], target: [0.0, -0.14, 0.0] },
};

interface CameraRigProps {
  activePreset: CameraPresetKey | null;
  presetVersion: number;
  autoRotate: boolean;
  onUserInteract: () => void;
  onExposeControls?: (api: {
    setPresetInstant: (key: CameraPresetKey) => void;
    getCameraState: () => { pos: number[]; target: number[] };
  }) => void;
}

export function CameraRig({
  activePreset,
  presetVersion,
  autoRotate,
  onUserInteract,
  onExposeControls,
}: CameraRigProps) {
  const controlsRef = useRef<OrbitControlsImpl>(null);
  const { camera } = useThree();
  const goalPos = useRef<THREE.Vector3 | null>(null);
  const goalTgt = useRef<THREE.Vector3 | null>(null);

  useEffect(() => {
    if (!activePreset) return;
    const p = CAMERA_PRESETS[activePreset];
    goalPos.current = new THREE.Vector3(...p.pos);
    goalTgt.current = new THREE.Vector3(...p.target);
  }, [activePreset, presetVersion]);

  useEffect(() => {
    if (!onExposeControls) return;
    onExposeControls({
      setPresetInstant: (key: CameraPresetKey) => {
        const p = CAMERA_PRESETS[key];
        goalPos.current = null;
        goalTgt.current = null;
        camera.position.set(...p.pos);
        if (controlsRef.current) {
          controlsRef.current.target.set(...p.target);
          controlsRef.current.update();
        }
      },
      getCameraState: () => ({
        pos: [
          Number(camera.position.x.toFixed(4)),
          Number(camera.position.y.toFixed(4)),
          Number(camera.position.z.toFixed(4)),
        ],
        target: controlsRef.current
          ? [
              Number(controlsRef.current.target.x.toFixed(4)),
              Number(controlsRef.current.target.y.toFixed(4)),
              Number(controlsRef.current.target.z.toFixed(4)),
            ]
          : [0, 0, 0],
      }),
    });
  }, [camera, onExposeControls]);

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.05);
    const controls = controlsRef.current;
    if (!controls) return;

    if (goalPos.current && goalTgt.current) {
      const k = 1 - Math.exp(-5.5 * dt);
      camera.position.lerp(goalPos.current, k);
      controls.target.lerp(goalTgt.current, k);
      if (
        camera.position.distanceTo(goalPos.current) < 0.002 &&
        controls.target.distanceTo(goalTgt.current) < 0.002
      ) {
        camera.position.copy(goalPos.current);
        controls.target.copy(goalTgt.current);
        goalPos.current = null;
        goalTgt.current = null;
      }
      controls.update();
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.055}
      enablePan={false}
      enableRotate
      enableZoom
      rotateSpeed={0.72}
      zoomSpeed={0.85}
      minDistance={0.28}
      maxDistance={4.0}
      autoRotate={autoRotate && !goalPos.current}
      autoRotateSpeed={0.34}
      target={CAMERA_PRESETS.front.target}
      onStart={() => {
        goalPos.current = null;
        goalTgt.current = null;
        onUserInteract();
      }}
    />
  );
}
