// ==============================================================================
// RoseAnimationController (v5 Master Spec — 10.0 s 3-Tier Blooming & Quality Presets)
//   - InnerCore (6 petals): 0.0 - 2.6 s
//   - Middle    (7 petals): 2.0 - 5.8 s
//   - OuterGuard(9 petals): 5.0 - 8.6 s
//   - Settle + Sparkles:    8.6 - 10.0 s -> Serene floating idle
// ==============================================================================

export type PresentationMode = 'interactive' | 'wallpaper' | 'video';
export type QualityPreset = 'ultra' | 'high' | 'balanced' | 'mobile';

export const QUALITY_CONFIG: Record<QualityPreset, { label: string; reflRes: number; multisampling: number; dustScale: number; sparkleScale: number; dprMax: number }> = {
  ultra:    { label: 'Ultra',    reflRes: 1024, multisampling: 4, dustScale: 1.25, sparkleScale: 1.25, dprMax: 2.0 },
  high:     { label: 'High',     reflRes: 1024, multisampling: 2, dustScale: 1.0,  sparkleScale: 1.0,  dprMax: 1.75 },
  balanced: { label: 'Balanced', reflRes: 512,  multisampling: 0, dustScale: 0.72, sparkleScale: 0.75, dprMax: 1.25 },
  mobile:   { label: 'Mobile',   reflRes: 256,  multisampling: 0, dustScale: 0.48, sparkleScale: 0.5,  dprMax: 1.25 },
};

export type BloomPhase =
  | 'closed_bud'
  | 'central_bloom'
  | 'inner_bloom'
  | 'middle_bloom'
  | 'outer_bloom'
  | 'sparkle_cascade'
  | 'settling'
  | 'cinematic_orbit'
  | 'idle';

export interface PetalMeta {
  index: number;
  name: string;
  ring: 'InnerCore' | 'Middle' | 'OuterGuard' | 'Central' | 'Inner' | 'Outer';
  material?: string;
  pivot_m: [number, number, number];
  yaw_rad: number;
  closed_pitch_deg: number;
  f_start: number;
  f_end: number;
  edge_emitters_local_m: [number, number, number][];
}

export interface RoseBloomMetadata {
  version?: string;
  bloom_duration_s: number;
  gravity_mps2: number;
  measurements_mm?: Record<string, number>;
  counts?: Record<string, number>;
  petals: PetalMeta[];
}

export function clamp01(x: number): number {
  return x < 0 ? 0 : x > 1 ? 1 : x;
}

export function smoothstep01(x: number): number {
  const t = clamp01(x);
  return t * t * (3 - 2 * t);
}

export function evaluatePetalOpen(tSec: number, tStart: number, tEnd: number, overshoot = 0.045): number {
  if (tSec <= tStart) return 0;
  if (tSec >= tEnd) {
    const dt = tSec - tEnd;
    if (dt > 1.8) return 1;
    return 1 + overshoot * Math.exp(-3.4 * dt) * Math.sin(Math.PI * 2.1 * dt);
  }
  const u = (tSec - tStart) / Math.max(0.05, tEnd - tStart);
  return 1 - Math.pow(1 - smoothstep01(u), 1.32);
}

export interface BloomTimelineState {
  phase: BloomPhase;
  phaseLabel: string;
  progress: number;
  sparkleEmissionScale: number;
  videoTimeS: number;
}

export function getStandardBloomState(bloomTimeS: number): BloomTimelineState {
  const t = Math.max(0, bloomTimeS);
  const progress = clamp01(t / 10.0);
  if (t < 0.05) return { phase: 'closed_bud', phaseLabel: 'Closed Bud', progress: 0, sparkleEmissionScale: 0.08, videoTimeS: 0 };
  if (t < 2.2) return { phase: 'inner_bloom', phaseLabel: 'Inner Core', progress, sparkleEmissionScale: 0.55, videoTimeS: t };
  if (t < 5.6) return { phase: 'middle_bloom', phaseLabel: 'Middle Tier', progress, sparkleEmissionScale: 1.35, videoTimeS: t };
  if (t < 8.6) return { phase: 'outer_bloom', phaseLabel: 'Outer Guard', progress, sparkleEmissionScale: 2.0, videoTimeS: t };
  if (t < 10.0) {
    const s = (t - 8.6) / 1.4;
    return { phase: 'settling', phaseLabel: 'Settling', progress, sparkleEmissionScale: 1.5 * (1 - s * 0.72), videoTimeS: t };
  }
  return { phase: 'idle', phaseLabel: 'Full Bloom', progress: 1, sparkleEmissionScale: 0.30, videoTimeS: 10.0 };
}

export function getVideoModeState(videoTimeS: number): BloomTimelineState & { mappedBloomTimeS: number } {
  const t = ((videoTimeS % 20) + 20) % 20;
  const progress = t / 20;
  if (t < 2) return { phase: 'closed_bud', phaseLabel: '0–2s · Closed Bud', progress, sparkleEmissionScale: 0.05, videoTimeS: t, mappedBloomTimeS: 0 };
  if (t < 5) return { phase: 'inner_bloom', phaseLabel: '2–5s · Inner Core', progress, sparkleEmissionScale: 0.65, videoTimeS: t, mappedBloomTimeS: ((t - 2) / 3) * 2.4 };
  if (t < 9) return { phase: 'middle_bloom', phaseLabel: '5–9s · Middle Tier', progress, sparkleEmissionScale: 1.45, videoTimeS: t, mappedBloomTimeS: 2.4 + ((t - 5) / 4) * 3.4 };
  if (t < 12) return { phase: 'outer_bloom', phaseLabel: '9–12s · Outer Guard', progress, sparkleEmissionScale: 2.1, videoTimeS: t, mappedBloomTimeS: 5.8 + ((t - 9) / 3) * 3.0 };
  if (t < 15) return { phase: 'settling', phaseLabel: '12–15s · Settling', progress, sparkleEmissionScale: 1.0, videoTimeS: t, mappedBloomTimeS: 8.8 + ((t - 12) / 3) * 1.4 };
  return { phase: 'cinematic_orbit', phaseLabel: '15–20s · Orbit', progress, sparkleEmissionScale: 0.35, videoTimeS: t, mappedBloomTimeS: 12.0 };
}

export function getPetalWindow(meta: PetalMeta): [number, number] {
  const map: Record<PetalMeta['ring'], [number, number]> = {
    InnerCore:  [0.0, 2.5],
    Central:    [0.0, 2.5],
    Inner:      [1.2, 3.8],
    Middle:     [2.1, 5.7],
    OuterGuard: [5.0, 8.6],
    Outer:      [5.0, 8.6],
  };
  const [b0, b1] = map[meta.ring] || [0, 8.5];
  const jitter = (((meta.index * 17) % 11) / 11) * 0.45 - 0.18;
  return [Math.max(0, b0 + jitter), Math.min(9.5, b1 + jitter)];
}
