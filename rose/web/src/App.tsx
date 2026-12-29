import React, { Suspense, useCallback, useEffect, useMemo, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import {
  Film,
  Flower2,
  Focus,
  Maximize2,
  Minimize2,
  Monitor,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  SlidersHorizontal,
  Smartphone,
  Sparkles,
  Tv,
  X,
} from 'lucide-react';
import RoseScene, { type CameraPreset } from './components/RoseScene';
import RoseBloomLoader from './components/RoseBloomLoader';
import type { BloomTimelineState, PresentationMode } from './controllers/RoseAnimationController';

function formatPetalName(raw: string | null) {
  if (!raw) return 'None';
  return raw.replace('GEO-Rose_', '').replace('SM_Rose_', '').split('_').join(' ');
}

function getInitialQuery() {
  const params = new URLSearchParams(window.location.search);
  const modeRaw = params.get('mode');
  const orientRaw = params.get('orient');
  const camRaw = params.get('cam');
  const bloomRaw = params.get('bloom');

  const mode: PresentationMode =
    modeRaw === 'wallpaper' ? 'wallpaper' : modeRaw === 'video' ? 'video' : 'interactive';
  const portrait =
    orientRaw === 'portrait' ? true : orientRaw === 'landscape' ? false : window.innerHeight > window.innerWidth;
  const cameraPreset: CameraPreset = camRaw === 'closeup' ? 'closeup' : portrait ? 'portrait' : 'landscape';

  let initialBloomTimeS: number | null = null;
  if (bloomRaw === 'bud') initialBloomTimeS = 0.0;
  else if (bloomRaw === 'central') initialBloomTimeS = 1.2;
  else if (bloomRaw === 'mid') initialBloomTimeS = 4.5;
  else if (bloomRaw === 'outer') initialBloomTimeS = 7.0;
  else if (bloomRaw === 'full') initialBloomTimeS = 11.0;

  return {
    mode,
    cameraPreset,
    initialBloomTimeS,
    initialPaused: params.get('pause') === '1',
    hudOpen: params.get('hud') === '1',
    skipLoader: bloomRaw !== null || mode !== 'interactive' || camRaw !== null,
  };
}

export default function App() {
  const init = useMemo(() => getInitialQuery(), []);
  const isMobile = useMemo(() => window.innerWidth <= 768 || /Mobi|Android|iPhone/i.test(navigator.userAgent), []);
  const [mode, setMode] = useState<PresentationMode>(init.mode);
  const [cameraPreset, setCameraPreset] = useState<CameraPreset>(init.cameraPreset);
  const [hologramMode, setHologramMode] = useState(false);
  const [autoRotate, setAutoRotate] = useState(!init.initialPaused);
  const [autoBloom, setAutoBloom] = useState(true);
  const [paused, setPaused] = useState(init.initialPaused);
  // §9: Clean clutter-free default presentation — controls open ONLY when requested!
  const [hudOpen, setHudOpen] = useState(init.hudOpen);
  const [lightingIntensity, setLightingIntensity] = useState(1.0);
  const [particleIntensity, setParticleIntensity] = useState(1.0);
  const [selectedPetal, setSelectedPetal] = useState<string | null>(null);
  const [resetSignal, setResetSignal] = useState(0);
  const [bloomTriggerSignal, setBloomTriggerSignal] = useState(0);
  const [budResetSignal, setBudResetSignal] = useState(0);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [sceneReady, setSceneReady] = useState(false);
  const [loaderDismissed, setLoaderDismissed] = useState(init.skipLoader);
  const [timeline, setTimeline] = useState<BloomTimelineState>({
    phase: 'closed_bud',
    phaseLabel: 'Closed Bud',
    progress: 0,
    sparkleEmissionScale: 0.1,
    videoTimeS: 0,
  });

  useEffect(() => {
    if (loaderDismissed) return;
    if (sceneReady && (!autoBloom || timeline.progress >= 0.96)) {
      const id = window.setTimeout(() => setLoaderDismissed(true), 420);
      return () => window.clearTimeout(id);
    }
  }, [loaderDismissed, sceneReady, autoBloom, timeline.progress]);

  const toggleFullscreen = useCallback(() => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  }, []);

  const handleResetView = useCallback(() => {
    setSelectedPetal(null);
    setCameraPreset(window.innerHeight > window.innerWidth ? 'portrait' : 'landscape');
    setResetSignal((s) => s + 1);
  }, []);

  const handleReplayBloom = useCallback(() => {
    setPaused(false);
    setBloomTriggerSignal((s) => s + 1);
  }, []);

  const handleResetBud = useCallback(() => {
    setPaused(true);
    setBudResetSignal((s) => s + 1);
  }, []);

  useEffect(() => {
    const onFs = () => setIsFullscreen(Boolean(document.fullscreenElement));
    const onResize = () => {
      const p = new URLSearchParams(window.location.search);
      if (p.get('orient') === null && p.get('cam') === null) {
        setCameraPreset((cur) => (cur === 'closeup' ? 'closeup' : window.innerHeight > window.innerWidth ? 'portrait' : 'landscape'));
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'h' || e.key === 'H') setHologramMode((v) => !v);
      else if (e.key === ' ') {
        e.preventDefault();
        setPaused((v) => !v);
      } else if (e.key === 'r' || e.key === 'R') handleResetView();
      else if (e.key === 'c' || e.key === 'C') setCameraPreset((cur) => (cur === 'closeup' ? (window.innerHeight > window.innerWidth ? 'portrait' : 'landscape') : 'closeup'));
      else if (e.key === 'b' || e.key === 'B') handleReplayBloom();
      else if (e.key === 'w' || e.key === 'W') setMode((m) => (m === 'wallpaper' ? 'interactive' : 'wallpaper'));
      else if (e.key === 'v' || e.key === 'V') setMode((m) => (m === 'video' ? 'interactive' : 'video'));
      else if (e.key === 'p' || e.key === 'P') setCameraPreset((cur) => (cur === 'portrait' ? 'landscape' : 'portrait'));
      else if (e.key === 'Escape') {
        setMode('interactive');
        setHudOpen(false);
      }
    };
    document.addEventListener('fullscreenchange', onFs);
    window.addEventListener('resize', onResize);
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('fullscreenchange', onFs);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [handleResetView, handleReplayBloom]);

  const hideAllUI = mode === 'wallpaper';

  return (
    <div className={`app-shell ${hideAllUI ? 'wallpaper-mode' : ''}`}>
      {/* Discreet single toggle pill — ZERO default branding, cards, or debug overlays! */}
      {!hideAllUI && (
        <button
          className={`minimal-toggle-pill ${hudOpen ? 'open' : ''}`}
          onClick={() => setHudOpen((v) => !v)}
          aria-label="Toggle Controls"
        >
          {hudOpen ? <X size={13} /> : <SlidersHorizontal size={13} />}
          <span>{hudOpen ? 'Close' : 'Controls'}</span>
        </button>
      )}

      {hideAllUI && (
        <button className="wallpaper-exit-hint" onClick={() => setMode('interactive')}>
          Esc / W
        </button>
      )}

      {mode === 'video' && (
        <div className="video-timeline-bar">
          <div className="video-timeline-fill" style={{ width: `${timeline.progress * 100}%` }} />
        </div>
      )}

      {!hideAllUI && hudOpen && (
        <div className="hud-panel">
          <div className="hud-section-title">Presentation</div>
          <div className="hud-row-3">
            <button
              className={`hud-btn ${mode === 'interactive' ? 'active' : ''}`}
              onClick={() => setMode('interactive')}
              title="Interactive Showcase"
            >
              <Flower2 size={12} />
            </button>
            <button
              className="hud-btn"
              onClick={() => {
                setHudOpen(false);
                setMode('wallpaper');
              }}
              title="Live Wallpaper Mode (W)"
            >
              <Tv size={12} />
            </button>
            <button
              className={`hud-btn ${mode === 'video' ? 'active' : ''}`}
              onClick={() => {
                setMode('video');
                setPaused(false);
                setBloomTriggerSignal((s) => s + 1);
              }}
              title="20s Cinematic Video Mode (V)"
            >
              <Film size={12} />
            </button>
          </div>

          <div className="hud-section-title">Bloom</div>
          <div className="hud-row">
            <button className="hud-btn active" onClick={handleReplayBloom}>
              <Flower2 size={12} />
              Bloom
            </button>
            <button className="hud-btn" onClick={handleResetBud}>
              Bud
            </button>
          </div>
          <div className="hud-row">
            <button className={`hud-btn ${paused ? 'active' : ''}`} onClick={() => setPaused((v) => !v)}>
              {paused ? <Play size={12} /> : <Pause size={12} />}
              {paused ? 'Resume' : 'Pause'}
            </button>
            <button className={`hud-btn ${autoBloom ? 'active' : ''}`} onClick={() => setAutoBloom((v) => !v)}>
              Auto
            </button>
          </div>

          <div className="hud-section-title">Camera & Glass</div>
          <div className="hud-row-3">
            <button className={`hud-btn ${cameraPreset === 'landscape' ? 'active' : ''}`} onClick={() => setCameraPreset('landscape')} title="Landscape">
              <Monitor size={12} />
            </button>
            <button className={`hud-btn ${cameraPreset === 'portrait' ? 'active' : ''}`} onClick={() => setCameraPreset('portrait')} title="Portrait">
              <Smartphone size={12} />
            </button>
            <button className={`hud-btn ${cameraPreset === 'closeup' ? 'active' : ''}`} onClick={() => setCameraPreset('closeup')} title="Crystal Close-Up (C)">
              <Focus size={12} />
            </button>
          </div>

          <button className={`hud-btn ${hologramMode ? 'active' : ''}`} onClick={() => setHologramMode((v) => !v)}>
            <Sparkles size={13} />
            {hologramMode ? 'Hologram' : 'Ruby Crystal'}
          </button>

          <div className="hud-row">
            <button className={`hud-btn ${autoRotate ? 'active' : ''}`} onClick={() => setAutoRotate((v) => !v)}>
              <RefreshCw size={12} />
              Orbit
            </button>
            <button className="hud-btn" onClick={handleResetView}>
              <RotateCcw size={12} />
              Reset
            </button>
          </div>

          <div className="slider-group">
            <div className="slider-label">
              <span>Lighting</span>
              <span>{lightingIntensity.toFixed(2)}×</span>
            </div>
            <input
              className="hud-slider"
              type="range"
              min={0.35}
              max={2.2}
              step={0.05}
              value={lightingIntensity}
              onChange={(e) => setLightingIntensity(parseFloat(e.target.value))}
            />
          </div>

          <div className="slider-group">
            <div className="slider-label">
              <span>Fairy Dust</span>
              <span>{particleIntensity.toFixed(2)}×</span>
            </div>
            <input
              className="hud-slider"
              type="range"
              min={0}
              max={2.2}
              step={0.05}
              value={particleIntensity}
              onChange={(e) => setParticleIntensity(parseFloat(e.target.value))}
            />
          </div>

          <div className="petal-readout">
            <label>Petal</label>
            <span>{formatPetalName(selectedPetal)}</span>
          </div>

          <button className="hud-btn" onClick={toggleFullscreen}>
            {isFullscreen ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
            {isFullscreen ? 'Exit' : 'Fullscreen'}
          </button>
        </div>
      )}

      <RoseBloomLoader sceneReady={sceneReady} bloomProgress={timeline.progress} dismissed={loaderDismissed} />

      <Suspense fallback={null}>
        <Canvas
          shadows
          dpr={isMobile ? [1, 1.5] : [1, 2]}
          camera={{ position: [-0.42, 0.64, 1.72], fov: 38, near: 0.02, far: 45 }}
          gl={{ antialias: true, powerPreference: 'high-performance', alpha: false }}
        >
          <RoseScene
            mode={mode}
            cameraPreset={cameraPreset}
            hologramMode={hologramMode}
            autoRotate={autoRotate}
            paused={paused}
            lightingIntensity={lightingIntensity}
            particleIntensity={particleIntensity}
            selectedPetal={selectedPetal}
            onSelectPetal={setSelectedPetal}
            resetSignal={resetSignal}
            bloomTriggerSignal={bloomTriggerSignal}
            budResetSignal={budResetSignal}
            initialBloomTimeS={init.initialBloomTimeS !== null ? init.initialBloomTimeS : autoBloom ? 0 : 12}
            onTimelineUpdate={setTimeline}
            onSceneReady={() => setSceneReady(true)}
            isMobile={isMobile}
          />
        </Canvas>
      </Suspense>
    </div>
  );
}
