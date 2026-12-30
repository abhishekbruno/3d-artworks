import { Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import * as THREE from 'three';
import { FloralEyeSculpture } from './components/FloralEyeSculpture';
import { InfiniteStarfield } from './components/InfiniteStarfield';
import { ReflectiveFloor } from './components/ReflectiveFloor';
import { StudioLighting } from './components/StudioLighting';
import { CAMERA_PRESETS, CameraRig, type CameraPresetKey } from './components/CameraRig';

interface InstanceManifest {
  totalInstances: number;
  instances: Array<{
    proto: string;
    family: 'ruby' | 'rose' | 'iris';
    layer: string;
    position: [number, number, number];
    euler: [number, number, number];
    scale: number;
    phase: number;
    gust: number;
  }>;
}

declare global {
  interface Window {
    __EYE_VIEWER__?: {
      isReady: () => boolean;
      getStats: () => Record<string, unknown>;
      setPreset: (key: CameraPresetKey) => void;
      setAutoRotate: (v: boolean) => void;
      setWindStrength: (v: number) => void;
      triggerDetachment?: (includePetal?: boolean, styleHint?: number) => boolean;
      resetDetachments?: () => void;
      getCameraState: () => { pos: number[]; target: number[] };
    };
  }
}

export default function App() {
  const [manifest, setManifest] = useState<InstanceManifest | null>(null);
  const [activePreset, setActivePreset] = useState<CameraPresetKey | null>('front');
  const [presetVersion, setPresetVersion] = useState(0);
  const [autoRotate, setAutoRotate] = useState(true);
  const [windStrength, setWindStrength] = useState(1.0);
  const [ready, setReady] = useState(false);

  const statsRef = useRef<Record<string, unknown>>({});
  const detachApiRef = useRef<{
    trigger: (includePetal?: boolean, styleHint?: number) => boolean;
    reset: () => void;
    getStats: () => { active: number; totalEvents: number; aliveMotes: number; stateSummary: string[] };
  } | null>(null);
  const controlsApiRef = useRef<{
    setPresetInstant: (key: CameraPresetKey) => void;
    getCameraState: () => { pos: number[]; target: number[] };
  } | null>(null);

  useEffect(() => {
    let alive = true;
    fetch('/models/infinity_floral_eye_instances.json')
      .then((r) => r.json())
      .then((data: InstanceManifest) => {
        if (alive) setManifest(data);
      })
      .catch((err) => {
        console.error('Failed to load instance manifest:', err);
      });
    return () => {
      alive = false;
    };
  }, []);

  const triggerPreset = useCallback((key: CameraPresetKey) => {
    setActivePreset(key);
    setPresetVersion((v) => v + 1);
    setAutoRotate(false);
  }, []);

  const toggleFullscreen = useCallback(() => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  }, []);

  const handleReady = useCallback(
    (stats: {
      instanceCount: number;
      drawCalls: number;
      triangles: number;
      instancedMeshCount: number;
      coreMeshCount: number;
    }) => {
      statsRef.current = stats;
      setReady(true);
    },
    []
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === '1') triggerPreset('front');
      else if (e.key === '2') triggerPreset('threeQuarter');
      else if (e.key === '3') triggerPreset('side');
      else if (e.key === '4') triggerPreset('rear');
      else if (e.key === '5') triggerPreset('macro');
      else if (e.key === '6') triggerPreset('floor');
      else if (e.key === 't' || e.key === 'T') detachApiRef.current?.trigger(false);
      else if (e.key === 'r' || e.key === 'R') {
        detachApiRef.current?.reset();
        triggerPreset('front');
        setAutoRotate(true);
      } else if (e.key === 'f' || e.key === 'F') toggleFullscreen();
      else if (e.code === 'Space') {
        e.preventDefault();
        setAutoRotate((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [triggerPreset, toggleFullscreen]);

  useEffect(() => {
    window.__EYE_VIEWER__ = {
      isReady: () => ready,
      getStats: () => ({
        ...statsRef.current,
        detachment: detachApiRef.current?.getStats() ?? null,
        autoRotate,
        windStrength,
        imgTagCount: document.querySelectorAll('img').length,
      }),
      setPreset: (key: CameraPresetKey) => {
        setActivePreset(key);
        setAutoRotate(false);
        controlsApiRef.current?.setPresetInstant(key);
      },
      setAutoRotate: (v: boolean) => setAutoRotate(v),
      setWindStrength: (v: number) => setWindStrength(v),
      triggerDetachment: (includePetal?: boolean, styleHint?: number) => detachApiRef.current?.trigger(includePetal, styleHint) ?? false,
      resetDetachments: () => detachApiRef.current?.reset(),
      getCameraState: () =>
        controlsApiRef.current?.getCameraState() ?? { pos: [0, 0, 0], target: [0, 0, 0] },
    };
  }, [ready, autoRotate, windStrength]);

  return (
    <>
      <Canvas
        dpr={[1, 2]}
        camera={{
          position: CAMERA_PRESETS.front.pos,
          fov: 40,
          near: 0.02,
          far: 80,
        }}
        gl={{
          antialias: true,
          powerPreference: 'high-performance',
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.0,
        }}
        onCreated={({ gl }) => {
          gl.domElement.addEventListener(
            'webglcontextlost',
            (e) => {
              e.preventDefault();
              console.error('WebGL context lost');
            },
            false
          );
        }}
      >
        <StudioLighting />
        <InfiniteStarfield />
        <ReflectiveFloor />
        <Suspense fallback={null}>
          {manifest && (
            <FloralEyeSculpture
              manifest={manifest}
              windStrength={windStrength}
              detachApiRef={detachApiRef}
              onReady={handleReady}
            />
          )}
        </Suspense>
        <CameraRig
          activePreset={activePreset}
          presetVersion={presetVersion}
          autoRotate={autoRotate}
          onUserInteract={() => setAutoRotate(false)}
          onExposeControls={(api) => {
            controlsApiRef.current = api;
          }}
        />
      </Canvas>

      {/* Minimal artwork-only camera & wind controls (zero dashboards or dev UI) */}
      <nav className="minimal-bar" aria-label="Artwork controls">
        <button className={activePreset === 'front' ? 'active' : ''} onClick={() => triggerPreset('front')}>Front</button>
        <button className={activePreset === 'threeQuarter' ? 'active' : ''} onClick={() => triggerPreset('threeQuarter')}>3/4</button>
        <button className={activePreset === 'side' ? 'active' : ''} onClick={() => triggerPreset('side')}>Side</button>
        <button className={activePreset === 'rear' ? 'active' : ''} onClick={() => triggerPreset('rear')}>Rear</button>
        <button className={activePreset === 'macro' ? 'active' : ''} onClick={() => triggerPreset('macro')}>Macro</button>
        <span className="sep" />
        <label className="wind-ctl" aria-label="Wind intensity">
          <span>Wind</span>
          <input
            type="range"
            min={0}
            max={2}
            step={0.05}
            value={windStrength}
            onChange={(e) => setWindStrength(parseFloat(e.target.value))}
          />
        </label>
        <span className="sep" />
        <button className={autoRotate ? 'active' : ''} onClick={() => setAutoRotate((v) => !v)}>Auto</button>
        <button onClick={() => { detachApiRef.current?.reset(); triggerPreset('front'); setAutoRotate(true); }}>Reset</button>
        <button onClick={toggleFullscreen}>Full</button>
      </nav>
    </>
  );
}
