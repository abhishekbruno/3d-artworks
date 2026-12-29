// ==============================================================================
// RoseAnimationController — Central time-based animation coordinator for:
//   - Standard 9.5 s Blooming (AN_Rose_Bloom):
//       0.0 - 1.5 s: Central bloom
//       1.5 - 3.5 s: Inner petals unfold
//       3.5 - 5.5 s: Middle petals unfold
//       5.5 - 8.0 s: Outer petals spread outward/downward
//       8.0 - 9.5 s: Spring-damper final settlement -> idle floating
//   - 20.0 s Cinematic Video Mode (seamless loop):
//       0 - 2 s:  Closed ruby-glass rosebud
//       2 - 4 s:  Central petals begin opening
//       4 - 7 s:  Inner and middle petals unfold
//       7 - 10 s: Outer petals open completely
//       10 - 12 s: Crystal sparkles cascade from petal edges
//       12 - 15 s: Fully bloomed rose settles into serene float
//       15 - 20 s: Slow cinematic camera movement
//   - Live Wallpaper Mode: full bloom, gentle float, slow rotation, occasional sparkles
// ==============================================================================

export type PresentationMode = 'interactive' | 'wallpaper' | 'video';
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
  ring: 'Central' | 'Inner' | 'Middle' | 'Outer';
  pivot_m: [number, number, number];
  yaw_rad: number;
  closed_pitch_deg: number;
  f_start: number;
  f_end: number;
  t_start_9_5s: number;
  t_end_9_5s: number;
  edge_emitters_local_m: [number, number, number][];
}

export interface RoseBloomMetadata {
  total_petals: number;
  flower_center_local_m: [number, number, number];
  rose_clearance_m: number;
  bloom_duration_s: number;
  video_duration_s: number;
  fps: number;
  gravity_mps2: number;
  petals: PetalMeta[];
}

export function clamp01(x: number): number {
  return x < 0 ? 0 : x > 1 ? 1 : x;
}

export function smoothstep01(x: number): number {
  const t = clamp01(x);
  return t * t * (3 - 2 * t);
}

/** Smooth cubic opening with subtle spring-damper elastic overshoot at settlement. */
export function evaluatePetalOpen(
  tSec: number,
  tStart: number,
  tEnd: number,
  overshoot = 0.048,
): number {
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
  progress: number; // 0..1
  sparkleEmissionScale: number; // 0..2.2
  videoTimeS: number; // 0..20
}

/** Standard 9.5 s AN_Rose_Bloom timeline status. */
export function getStandardBloomState(bloomTimeS: number): BloomTimelineState {
  const t = Math.max(0, bloomTimeS);
  const progress = clamp01(t / 9.5);
  if (t < 0.05) {
    return { phase: 'closed_bud', phaseLabel: 'Closed Bud', progress: 0, sparkleEmissionScale: 0.08, videoTimeS: 0 };
  }
  if (t < 1.5) {
    return { phase: 'central_bloom', phaseLabel: 'Central Bloom', progress, sparkleEmissionScale: 0.45, videoTimeS: t };
  }
  if (t < 3.5) {
    return { phase: 'inner_bloom', phaseLabel: 'Inner Petals', progress, sparkleEmissionScale: 0.9, videoTimeS: t };
  }
  if (t < 5.5) {
    return { phase: 'middle_bloom', phaseLabel: 'Middle Petals', progress, sparkleEmissionScale: 1.45, videoTimeS: t };
  }
  if (t < 8.0) {
    return { phase: 'outer_bloom', phaseLabel: 'Outer Petals', progress, sparkleEmissionScale: 2.0, videoTimeS: t };
  }
  if (t < 9.5) {
    const settleK = (t - 8.0) / 1.5;
    return {
      phase: 'settling',
      phaseLabel: 'Settling',
      progress,
      sparkleEmissionScale: 1.6 * (1 - settleK * 0.72),
      videoTimeS: t,
    };
  }
  return { phase: 'idle', phaseLabel: 'Full Bloom', progress: 1, sparkleEmissionScale: 0.32, videoTimeS: 9.5 };
}

/** 20.0 s Cinematic Video Mode timeline status & normalized petal clock. */
export function getVideoModeState(videoTimeS: number): BloomTimelineState & { mappedBloomTimeS: number } {
  const t = ((videoTimeS % 20) + 20) % 20;
  const progress = t / 20;
  if (t < 2) {
    return { phase: 'closed_bud', phaseLabel: '0–2s · Closed Rosebud', progress, sparkleEmissionScale: 0.05, videoTimeS: t, mappedBloomTimeS: 0 };
  }
  if (t < 4) {
    const u = (t - 2) / 2;
    return { phase: 'central_bloom', phaseLabel: '2–4s · Central Opening', progress, sparkleEmissionScale: 0.55, videoTimeS: t, mappedBloomTimeS: u * 1.8 };
  }
  if (t < 7) {
    const u = (t - 4) / 3;
    return { phase: 'middle_bloom', phaseLabel: '4–7s · Inner & Middle Unfold', progress, sparkleEmissionScale: 1.35, videoTimeS: t, mappedBloomTimeS: 1.8 + u * 3.9 };
  }
  if (t < 10) {
    const u = (t - 7) / 3;
    return { phase: 'outer_bloom', phaseLabel: '7–10s · Outer Opening', progress, sparkleEmissionScale: 2.0, videoTimeS: t, mappedBloomTimeS: 5.7 + u * 2.5 };
  }
  if (t < 12) {
    return { phase: 'sparkle_cascade', phaseLabel: '10–12s · Crystal Sparkles', progress, sparkleEmissionScale: 2.4, videoTimeS: t, mappedBloomTimeS: 8.2 + (t - 10) * 0.6 };
  }
  if (t < 15) {
    const u = (t - 12) / 3;
    return { phase: 'settling', phaseLabel: '12–15s · Settling', progress, sparkleEmissionScale: 1.1 * (1 - u * 0.68), videoTimeS: t, mappedBloomTimeS: 9.4 + u * 2.0 };
  }
  return { phase: 'cinematic_orbit', phaseLabel: '15–20s · Cinematic Orbit', progress, sparkleEmissionScale: 0.35, videoTimeS: t, mappedBloomTimeS: 12.0 };
}

/** Deterministic petal timing window mapped to the 9.5 s standard bloom clock. */
export function getPetalWindow(meta: PetalMeta): [number, number] {
  const baseByRing: Record<PetalMeta['ring'], [number, number]> = {
    Central: [0.0, 1.8],
    Inner: [1.4, 3.6],
    Middle: [3.2, 5.6],
    Outer: [5.3, 8.2],
  };
  const [b0, b1] = baseByRing[meta.ring];
  const jitter = ((meta.index * 17) % 11) / 11 * 0.42 - 0.16;
  return [Math.max(0, b0 + jitter), Math.min(9.0, b1 + jitter)];
}
