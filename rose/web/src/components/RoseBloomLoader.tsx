import React from 'react';
import { useProgress } from '@react-three/drei';

export interface RoseBloomLoaderProps {
  sceneReady: boolean;
  bloomProgress: number; // 0..1 from live 3D blooming animation
  dismissed: boolean;
}

/**
 * RoseBloomLoader — Minimal cinematic overlay rendered over the REAL 3D
 * blooming rosebud (NO GIF, NO pre-rendered video).
 * Reports real asset loading progress, rose initialization, material status,
 * and scene preparation status cleanly.
 */
export default function RoseBloomLoader({ sceneReady, bloomProgress, dismissed }: RoseBloomLoaderProps) {
  const { active, progress, item } = useProgress();
  if (dismissed) return null;

  const assetPct = sceneReady ? 100 : Math.min(99, Math.round(progress));
  const combinedPct = Math.round(assetPct * 0.65 + Math.min(1, bloomProgress) * 35);

  const stageText = !sceneReady
    ? active && item
      ? 'Loading Crystal Rose Geometry'
      : 'Preparing Shaders & Reflections'
    : bloomProgress < 0.92
      ? 'Blooming Ruby Crystal Petals'
      : 'Entering Interactive Showcase';

  return (
    <div
      className={`bloom-loader ${sceneReady && bloomProgress >= 0.96 ? 'fade-out' : ''}`}
      role="status"
      aria-live="polite"
    >
      <div className="loader-card">
        <div className="loader-eyebrow">Holographic Ruby Rose</div>
        <div className="loader-stage">{stageText}</div>
        <div className="loader-bar-track">
          <div className="loader-bar-fill" style={{ width: `${Math.max(4, combinedPct)}%` }} />
        </div>
        <div className="loader-meta">
          <span>Assets {assetPct}%</span>
          <span>Materials {sceneReady ? 'Ready' : 'Compiling'}</span>
          <span>Bloom {Math.round(Math.min(1, bloomProgress) * 100)}%</span>
        </div>
      </div>
    </div>
  );
}
