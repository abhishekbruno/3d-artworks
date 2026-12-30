"""Shared spatial wind field for both attached and detached botanical flowers (V7.1).

W(x, t) = W_primary + W_gust + W_secondary
Travelling wave model: W(x, t) = A * sin(k*x - w*t + phi)
Coordinates: Blender meters (X horizontal, +Y up, +Z forward toward camera).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class WindFieldConfig:
    primary_dir: tuple[float, float, float] = (0.86, 0.36, -0.14)
    base_speed: float = 0.085          # m/s dominant gentle breeze
    gust_amplitude: float = 0.068      # m/s slow swell peak
    gust_period_a: float = 12.0        # s primary travelling swell
    gust_period_b: float = 19.4        # s secondary incommensurate swell
    wave_number: float = 3.10          # rad/m coherent spatial phase
    turbulence_ratio: float = 0.08     # 8% of primary wind (within 5–12% spec)


class SharedWindField:
    """Deterministic continuous spatial wind field evaluated by attached & detached flowers."""

    def __init__(self, cfg: WindFieldConfig | None = None) -> None:
        self.cfg = cfg or WindFieldConfig()
        d = np.array(self.cfg.primary_dir, dtype=np.float64)
        self.base_dir = d / max(1e-8, np.linalg.norm(d))

    def gust_envelope(self, t: float) -> float:
        sa = 0.5 + 0.5 * math.sin(2.0 * math.pi * t / self.cfg.gust_period_a)
        sb = 0.5 + 0.5 * math.sin(2.0 * math.pi * t / self.cfg.gust_period_b + 1.9)
        return float((0.65 * sa + 0.35 * sb) ** 2.0)

    def direction_at(self, t: float) -> np.ndarray:
        yaw = 0.14 * math.sin(t * 0.24) + 0.06 * math.sin(t * 0.11 + 1.3)
        ca, sa = math.cos(yaw), math.sin(yaw)
        x = self.base_dir[0] * ca - self.base_dir[2] * sa
        z = self.base_dir[0] * sa + self.base_dir[2] * ca
        v = np.array([x, self.base_dir[1] + 0.05 * math.sin(t * 0.18 + 0.6), z], dtype=np.float64)
        return v / max(1e-8, np.linalg.norm(v))

    def sample_velocity(self, pos: np.ndarray, t: float) -> np.ndarray:
        """Return continuous local wind velocity vector (m/s) at world position `pos` and time `t`."""
        d = self.direction_at(t)
        gust = self.gust_envelope(t)

        # Travelling spatial wave propagating smoothly along wind direction
        proj = float(np.dot(pos, d))
        omega = 2.0 * math.pi / self.cfg.gust_period_a * 2.1
        wave = 0.65 * math.sin(self.cfg.wave_number * proj - omega * t) + \
               0.35 * math.sin(self.cfg.wave_number * 0.56 * proj - omega * 0.68 * t + float(pos[1]) * 2.0 + 1.3)

        primary = d * (self.cfg.base_speed * (0.82 + 0.22 * wave))
        w_gust = d * (self.cfg.gust_amplitude * gust * (0.75 + 0.25 * math.cos(proj * 1.8 - t * 0.6)))

        # Low-frequency smooth spatial turbulence (strictly 8% of primary speed)
        turb_amp = self.cfg.base_speed * self.cfg.turbulence_ratio
        w_sec = np.array([
            math.sin(float(pos[1]) * 3.2 + t * 0.55 + float(pos[2]) * 1.7),
            math.sin(float(pos[0]) * 2.7 + t * 0.48 + 1.1),
            math.cos(float(pos[0]) * 2.3 - float(pos[1]) * 1.9 + t * 0.41),
        ], dtype=np.float64) * turb_amp

        return primary + w_gust + w_sec

    def local_speed_scalar(self, pos: np.ndarray, t: float) -> float:
        return float(np.linalg.norm(self.sample_velocity(pos, t)))
