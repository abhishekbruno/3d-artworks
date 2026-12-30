"""Detachment state machine, strict zone permissions & density-preserving scheduler (V7.1)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

import numpy as np


class DetachState(str, Enum):
    ATTACHED = "ATTACHED"
    RELEASING = "RELEASING"
    DETACHED = "DETACHED"
    DRIFTING = "DRIFTING"
    DISSOLVING = "DISSOLVING"
    INACTIVE = "INACTIVE"


TrajectoryStyle = Literal["upward", "lateral", "depth"]

# Strict anatomical permissions (Section 3)
ALLOWED_LAYERS = {
    "EYELIDS_SupportClusters": "primary",
    "EYELIDS_MediumLilies": "allowed",
    "EYELIDS_HeroLilies": "rare",
}
FORBIDDEN_LAYERS = {
    "SCLERA_PearlGardenRoses",
    "IRIS_InnerCups",
    "IRIS_MainBlossoms",
    "IRIS_LimbalTrans",
    "REAR_360_EyeballCrown",
}


@dataclass
class DetachmentScheduleItem:
    slot_id: int
    source_index: int
    proto: str
    layer: str
    family: str
    size_class: str
    is_petal: bool
    trajectory_style: TrajectoryStyle
    rest_pos: list[float]
    rest_euler: list[float]
    rest_scale: float
    t_release_start: float
    release_dur: float = 0.65
    full_vis_dur: float = 2.2
    particle_start_offset: float = 1.9
    particle_dur: float = 1.5
    dissolve_dur: float = 2.6
    mass_kg: float = 0.012
    drag_coeff: float = 1.45
    gravity_scale: float = 0.22
    outward_impulse: float = 0.055
    ang_vel_deg_s: tuple[float, float, float] = (4.5, 7.2, -3.8)
    bezier_p1_offset: list[float] = field(default_factory=list)
    bezier_p2_offset: list[float] = field(default_factory=list)
    bezier_p3_offset: list[float] = field(default_factory=list)


def is_zone_allowed(layer: str, pos: np.ndarray) -> bool:
    if layer in FORBIDDEN_LAYERS or layer not in ALLOWED_LAYERS:
        return False
    x, y, _z = float(pos[0]), float(pos[1]), float(pos[2])
    # Strictly exclude inner aperture (sclera / iris / pupil / cornea)!
    nx = (x + 0.020) / 0.36
    ny = y / 0.165
    if (nx * nx + ny * ny) < 1.05:
        return False
    return True


def select_scheduled_candidates(instances: list[dict], min_site_spacing: float = 0.14) -> list[DetachmentScheduleItem]:
    """Deterministically select 4 outer spider lilies + 1 rare sculpted 3D petal across 3 quiet-spaced events.

    Enforces:
      - Zero sclera / iris / pupil / cornea detachment.
      - Minimum spacing >= 0.14 m between detachment sites (no empty patches!).
      - Balanced mix of upward, lateral, and depth (floor-skimming reflection) arcs.
    """
    chosen_pos: list[np.ndarray] = []

    def pick_best(layer_filter: str, target_xy: tuple[float, float], require_outer: bool = True) -> tuple[int, dict]:
        best_i = -1
        best_d = 1e9
        tx, ty = target_xy
        for i, rec in enumerate(instances):
            if rec["layer"] != layer_filter:
                continue
            p = np.array(rec["position"], dtype=np.float64)
            if require_outer and not is_zone_allowed(rec["layer"], p):
                continue
            if any(np.linalg.norm(p[:2] - cp[:2]) < min_site_spacing for cp in chosen_pos):
                continue
            d = math.hypot(p[0] - tx, p[1] - ty)
            if d < best_d:
                best_d = d
                best_i = i
        if best_i < 0:
            raise RuntimeError(f"No valid candidate found for {layer_filter} near {target_xy}")
        rec = instances[best_i]
        chosen_pos.append(np.array(rec["position"], dtype=np.float64))
        return best_i, rec

    # Event 1 (t = 1.2 s): Outer upper-right Supporting spider lily -> gentle upward drift
    i1, r1 = pick_best("EYELIDS_SupportClusters", (0.14, 0.24))
    # Event 2 (t = 2.5 s): Outer temporal right Medium spider lily -> lateral atmospheric drift
    i2, r2 = pick_best("EYELIDS_MediumLilies", (0.38, 0.05))
    # Rare individual 3D petal detaching from outer upper-left lily (t = 2.9 s) -> lateral drift
    i_pet, r_pet = pick_best("EYELIDS_HeroLilies", (-0.28, 0.18))
    # Event 3 (t = 4.3 s): Rare outer brow Hero spider lily -> gentle upward/depth arc
    i3, r3 = pick_best("EYELIDS_HeroLilies", (0.24, 0.24))
    # Event 3 companion (t = 4.8 s): Outer lower-left Supporting lily -> floor-skimming reflection drift
    i4, r4 = pick_best("EYELIDS_SupportClusters", (-0.16, -0.22))

    # Note: petal does NOT hide its parent flower (keeps parent visually intact!)
    items = [
        DetachmentScheduleItem(
            slot_id=0, source_index=i1, proto=r1["proto"], layer=r1["layer"],
            family=r1["family"], size_class=r1["sizeClass"], is_petal=False,
            trajectory_style="upward",
            rest_pos=r1["position"], rest_euler=r1["euler"], rest_scale=r1["scale"],
            t_release_start=1.20, release_dur=0.65, full_vis_dur=2.10,
            particle_start_offset=1.95, particle_dur=1.60, dissolve_dur=2.70,
            mass_kg=0.0085, drag_coeff=1.55, gravity_scale=0.18, outward_impulse=0.052,
            ang_vel_deg_s=(5.2, 6.8, -4.1),
            bezier_p1_offset=[0.04, 0.07, 0.03],
            bezier_p2_offset=[0.22, 0.20, -0.04],
            bezier_p3_offset=[0.46, 0.34, -0.18],
        ),
        DetachmentScheduleItem(
            slot_id=1, source_index=i2, proto=r2["proto"], layer=r2["layer"],
            family=r2["family"], size_class=r2["sizeClass"], is_petal=False,
            trajectory_style="lateral",
            rest_pos=r2["position"], rest_euler=r2["euler"], rest_scale=r2["scale"],
            t_release_start=2.50, release_dur=0.65, full_vis_dur=2.25,
            particle_start_offset=2.10, particle_dur=1.65, dissolve_dur=2.75,
            mass_kg=0.0110, drag_coeff=1.40, gravity_scale=0.22, outward_impulse=0.064,
            ang_vel_deg_s=(-3.8, 8.6, 5.4),
            bezier_p1_offset=[0.08, 0.03, 0.04],
            bezier_p2_offset=[0.28, 0.08, 0.01],
            bezier_p3_offset=[0.52, 0.06, -0.16],
        ),
        DetachmentScheduleItem(
            slot_id=2, source_index=-1, proto="SM_Ruby_DetachedPetal", layer="PETAL_SINGLE",
            family="ruby", size_class="petal", is_petal=True,
            trajectory_style="lateral",
            rest_pos=[r_pet["position"][0] - 0.012, r_pet["position"][1] + 0.014, r_pet["position"][2] + 0.008],
            rest_euler=r_pet["euler"], rest_scale=max(0.95, r_pet["scale"] * 1.15),
            t_release_start=2.90, release_dur=0.60, full_vis_dur=2.40,
            particle_start_offset=2.20, particle_dur=1.40, dissolve_dur=2.50,
            mass_kg=0.0038, drag_coeff=1.95, gravity_scale=0.16, outward_impulse=0.046,
            ang_vel_deg_s=(8.4, -6.2, 9.5),
            bezier_p1_offset=[-0.05, 0.04, 0.07],
            bezier_p2_offset=[-0.16, 0.14, 0.16],
            bezier_p3_offset=[-0.34, 0.24, 0.22],
        ),
        DetachmentScheduleItem(
            slot_id=3, source_index=i3, proto=r3["proto"], layer=r3["layer"],
            family=r3["family"], size_class=r3["sizeClass"], is_petal=False,
            trajectory_style="depth",
            rest_pos=r3["position"], rest_euler=r3["euler"], rest_scale=r3["scale"],
            t_release_start=4.30, release_dur=0.65, full_vis_dur=2.50,
            particle_start_offset=2.30, particle_dur=1.70, dissolve_dur=2.85,
            mass_kg=0.0145, drag_coeff=1.32, gravity_scale=0.20, outward_impulse=0.058,
            ang_vel_deg_s=(3.6, -5.8, 4.9),
            bezier_p1_offset=[0.06, 0.06, -0.05],
            bezier_p2_offset=[0.24, 0.18, -0.22],
            bezier_p3_offset=[0.44, 0.26, -0.52],
        ),
        DetachmentScheduleItem(
            slot_id=4, source_index=i4, proto=r4["proto"], layer=r4["layer"],
            family=r4["family"], size_class=r4["sizeClass"], is_petal=False,
            trajectory_style="depth",
            rest_pos=r4["position"], rest_euler=r4["euler"], rest_scale=r4["scale"],
            t_release_start=4.80, release_dur=0.65, full_vis_dur=2.20,
            particle_start_offset=2.05, particle_dur=1.55, dissolve_dur=2.65,
            mass_kg=0.0085, drag_coeff=1.52, gravity_scale=0.26, outward_impulse=0.048,
            ang_vel_deg_s=(-4.8, 6.2, -3.5),
            bezier_p1_offset=[-0.04, -0.03, 0.08],
            bezier_p2_offset=[0.10, -0.06, 0.20],
            bezier_p3_offset=[0.32, -0.05, 0.30],
        ),
    ]
    return items
