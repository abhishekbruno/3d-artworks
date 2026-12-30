"""Sparse restrained dissolution mote trajectories drifting in the shared wind field (V7.1)."""
from __future__ import annotations

import math
import random

import numpy as np

from wind_field import SharedWindField

PALETTE_HEX = [
    ("#F6EFE2", 0.55),  # warm white
    ("#D4A24E", 0.30),  # muted gold
    ("#A81E26", 0.15),  # rare subtle ruby-red
]


def _pick_color(rng: random.Random) -> str:
    r = rng.random()
    acc = 0.0
    for hx, w in PALETTE_HEX:
        acc += w
        if r <= acc:
            return hx
    return "#F6EFE2"


def generate_sparse_particles(
    slot_id: int,
    item_samples: list[dict],
    t_part_start: float,
    part_dur: float,
    wind: SharedWindField,
    fps: int = 24,
    total_frames: int = 360,
    reset_frame: int = 324,
    count: int = 10,
) -> list[dict]:
    """Emit `8–12` tiny (1.4–2.6 mm) motes from real detached petal-tip offsets."""
    rng = random.Random(7100 + slot_id * 37)
    dt = 1.0 / fps
    particles = []

    for p_idx in range(count):
        t_spawn = t_part_start + rng.uniform(0.0, max(0.2, part_dur * 0.72))
        f_spawn = min(total_frames - 2, max(0, int(round(t_spawn * fps))))
        life = rng.uniform(1.6, 2.7)
        radius = rng.uniform(0.0014, 0.0026)  # 1.4–2.6 mm tiny sparkling mote!
        color = _pick_color(rng)

        # Spawn offset on actual outer petal rim
        ang = rng.uniform(0.0, math.tau)
        rad = rng.uniform(0.012, 0.032)
        local_off = np.array([math.cos(ang) * rad, math.sin(ang) * rad, rng.uniform(-0.006, 0.008)], dtype=np.float64)

        pos = np.array(item_samples[f_spawn]["pos"], dtype=np.float64) + local_off
        vel = np.array(item_samples[f_spawn]["vel"], dtype=np.float64) * 0.6 + np.array([
            rng.uniform(-0.012, 0.012), rng.uniform(0.005, 0.022), rng.uniform(-0.012, 0.012)
        ])

        track = []
        for f in range(total_frames):
            t = f * dt
            if f >= reset_frame or t < t_spawn or t > t_spawn + life:
                track.append({"f": f, "p": [round(float(pos[0]), 5), round(float(pos[1]), 5), round(float(pos[2]), 5)], "s": 0.0})
                continue
            w = wind.sample_velocity(pos, t)
            vel = vel * 0.94 + w * 0.06
            pos = pos + vel * dt
            u = (t - t_spawn) / life
            # Soft fade in & gradual fade out (zero pop or firework burst!)
            env = math.sin(max(0.0, min(1.0, u)) * math.pi) ** 0.7
            track.append({
                "f": f,
                "p": [round(float(pos[0]), 5), round(float(pos[1]), 5), round(float(pos[2]), 5)],
                "s": round(float(radius * env), 6),
            })
        particles.append({
            "id": f"MOTE_{slot_id}_{p_idx}",
            "slot_id": slot_id,
            "color": color,
            "radius_m": round(radius, 5),
            "t_spawn": round(t_spawn, 3),
            "life_s": round(life, 3),
            "track": track,
        })
    return particles
