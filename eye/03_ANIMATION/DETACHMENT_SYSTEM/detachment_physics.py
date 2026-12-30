"""Calibrated spring-damped separation, aerodynamic drag, gravity & cubic Bézier physics (V7.1)."""
from __future__ import annotations

import math

import numpy as np
from mathutils import Euler, Quaternion, Vector

from flower_states import DetachState, DetachmentScheduleItem
from wind_field import SharedWindField

FLOOR_Y = -0.34           # Obsidian reflective floor in Blender meters
FLOOR_CLEARANCE = 0.038   # Keep detached flower centers >= -0.302 m (reflects cleanly without clipping!)
MAX_INIT_SPEED = 0.15     # m/s hard cap
AIR_RHO = 1.225           # kg/m^3
EFF_AREA = 0.0042         # Effective botanical silhouette area (m^2)
GRAVITY_MAG = 9.81        # m/s^2


def cubic_bezier(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, p3: np.ndarray, u: float) -> np.ndarray:
    u = max(0.0, min(1.0, u))
    mu = 1.0 - u
    return (mu ** 3) * p0 + 3.0 * (mu ** 2) * u * p1 + 3.0 * mu * (u ** 2) * p2 + (u ** 3) * p3


def push_outside_eye_ellipsoid(pos: np.ndarray) -> tuple[np.ndarray, float]:
    """Lightweight exclusion ellipsoid protecting pupil, iris & white rose sclera."""
    center = np.array([-0.020, 0.0, 0.0], dtype=np.float64)
    radii = np.array([0.365, 0.185, 0.175], dtype=np.float64)
    rel = (pos - center) / radii
    dist = float(np.linalg.norm(rel))
    if dist < 1.0 and dist > 1e-6:
        pushed = center + (rel / dist) * radii * 1.01
        return pushed, dist
    return pos, dist


def integrate_item_trajectory(
    item: DetachmentScheduleItem,
    wind: SharedWindField,
    fps: int = 24,
    total_frames: int = 360,
    reset_frame: int = 324,
) -> tuple[list[dict], dict]:
    """Substepped (1/120 s) simulation for one scheduled flower or individual 3D petal."""
    substeps = 5
    dt_frame = 1.0 / fps
    dt = dt_frame / substeps

    p0 = np.array(item.rest_pos, dtype=np.float64)
    p1 = p0 + np.array(item.bezier_p1_offset, dtype=np.float64)
    p2 = p0 + np.array(item.bezier_p2_offset, dtype=np.float64)
    p3 = p0 + np.array(item.bezier_p3_offset, dtype=np.float64)

    q_rest = Euler(tuple(item.rest_euler), "XYZ").to_quaternion().normalized()
    q_cur = q_rest.copy()

    # Outward release unit vector derived from Bézier P1-P0
    out_dir = p1 - p0
    out_dir = out_dir / max(1e-8, np.linalg.norm(out_dir))

    pos = p0.copy()
    vel = np.zeros(3, dtype=np.float64)
    ang_vel_rad = np.radians(np.array(item.ang_vel_deg_s, dtype=np.float64))
    ang_cur = np.zeros(3, dtype=np.float64)

    t_rel_end = item.t_release_start + item.release_dur
    t_part_start = t_rel_end + item.particle_start_offset
    t_dissolve_start = t_rel_end + item.full_vis_dur
    t_dissolve_end = t_dissolve_start + item.dissolve_dur
    total_flight_dur = max(1.0, t_dissolve_end - t_rel_end)

    k0 = 18.0       # N/m starting attachment stiffness
    zeta = 0.85     # damping ratio

    samples: list[dict] = []
    max_step_jump = 0.0
    min_y = float(p0[1])
    min_eye_ellipsoid = 99.0
    prev_pos = p0.copy()

    for f in range(total_frames):
        t = f * dt_frame
        # Reversible reset window (frames >= reset_frame restore exact V7 rest transform!)
        if f >= reset_frame:
            state = DetachState.ATTACHED
            pos = p0.copy()
            vel[:] = 0.0
            q_cur = q_rest.copy()
            dissolve = 0.0
            particle_on = 0.0
            visible = not item.is_petal
        elif t < item.t_release_start:
            state = DetachState.ATTACHED
            pos = p0.copy()
            vel[:] = 0.0
            q_cur = q_rest.copy()
            dissolve = 0.0
            particle_on = 0.0
            visible = not item.is_petal
        else:
            for _ in range(substeps):
                t_sub = t
                w_vel = wind.sample_velocity(pos, t_sub)
                if t_sub < t_rel_end:
                    # Spring-damped progressive detachment (zero snapping, max disp <= 0.015 m)
                    s = (t_sub - item.t_release_start) / max(1e-6, item.release_dur)
                    k_eff = k0 * ((1.0 - s) ** 2.0)
                    c_eff = 2.0 * zeta * math.sqrt(max(0.01, k0 * item.mass_kg))
                    pull_f = out_dir * (item.outward_impulse * item.mass_kg * 12.0 * (s ** 1.4)) + w_vel * (item.mass_kg * 0.25)
                    spring_f = -k_eff * (pos - p0) - c_eff * vel
                    acc = (spring_f + pull_f) / item.mass_kg
                    vel = vel + acc * dt
                    spd = float(np.linalg.norm(vel))
                    if spd > MAX_INIT_SPEED:
                        vel = vel * (MAX_INIT_SPEED / spd)
                    pos = pos + vel * dt
                    # Clamp max release displacement strictly <= 0.015 m
                    disp = pos - p0
                    dlen = float(np.linalg.norm(disp))
                    if dlen > 0.015:
                        pos = p0 + disp * (0.015 / dlen)
                    # Gentle bend tilt prior to snapping free
                    ang_cur = ang_vel_rad * (0.12 * s * s)
                else:
                    # Seed outward release velocity smoothly on first instant of free flight
                    if np.linalg.norm(vel) < item.outward_impulse * 0.35 and (t_sub - t_rel_end) < dt * 1.5:
                        vel = out_dir * item.outward_impulse
                    # Quadratic aerodynamic drag: -0.5 * rho * Cd * A * |v - u| * (v - u)
                    v_rel = vel - w_vel
                    rel_spd = float(np.linalg.norm(v_rel))
                    f_drag = -0.5 * AIR_RHO * item.drag_coeff * EFF_AREA * rel_spd * v_rel
                    # Linear botanical air damping so light petals never shoot away
                    f_lin_damp = -0.028 * v_rel
                    # Scaled gentle gravity (-Y in Blender)
                    f_grav = np.array([0.0, -item.mass_kg * GRAVITY_MAG * item.gravity_scale * 0.012, 0.0], dtype=np.float64)
                    # Smooth cubic Bézier trajectory steering
                    u = (t_sub - t_rel_end) / total_flight_dur
                    target = cubic_bezier(p0, p1, p2, p3, u)
                    f_bezier = (target - pos) * (item.mass_kg * 2.15)
                    acc = (f_drag + f_lin_damp + f_grav + f_bezier) / item.mass_kg
                    vel = vel + acc * dt
                    spd = float(np.linalg.norm(vel))
                    if spd > 0.16:
                        vel = vel * (0.16 / spd)
                    pos = pos + vel * dt

                    # Collision guard: eye exclusion ellipsoid + floor cushion
                    pos, e_dist = push_outside_eye_ellipsoid(pos)
                    min_eye_ellipsoid = min(min_eye_ellipsoid, e_dist)
                    if pos[1] < FLOOR_Y + FLOOR_CLEARANCE:
                        pos[1] = FLOOR_Y + FLOOR_CLEARANCE
                        if vel[1] < 0.0:
                            vel[1] *= -0.15

                    # Damped organic angular drift (never rapid spinning!)
                    ang_damp = math.exp(-0.22 * dt)
                    ang_cur = ang_cur * ang_damp + (ang_vel_rad * 0.22 * dt)

                q_spin = Euler((float(ang_cur[0]), float(ang_cur[1]), float(ang_cur[2])), "XYZ").to_quaternion()
                q_cur = (q_rest @ q_spin).normalized()

            if t < t_rel_end:
                state = DetachState.RELEASING
                dissolve = 0.0
                particle_on = 0.0
                visible = True
            elif t < t_rel_end + 0.35:
                state = DetachState.DETACHED
                dissolve = 0.0
                particle_on = 0.0
                visible = True
            elif t < t_dissolve_start:
                state = DetachState.DRIFTING
                dissolve = 0.0
                particle_on = 1.0 if t >= t_part_start else 0.0
                visible = True
            elif t < t_dissolve_end:
                state = DetachState.DISSOLVING
                d_u = (t - t_dissolve_start) / max(1e-6, item.dissolve_dur)
                dissolve = float(d_u * d_u * (3.0 - 2.0 * d_u))  # smoothstep!
                particle_on = 1.0 if t < (t_part_start + item.particle_dur) else 0.0
                visible = dissolve < 0.995
            else:
                state = DetachState.INACTIVE
                dissolve = 1.0
                particle_on = 0.0
                visible = False

            min_y = min(min_y, float(pos[1]))
            if f > 0 and state in (DetachState.RELEASING, DetachState.DETACHED, DetachState.DRIFTING, DetachState.DISSOLVING):
                jump = float(np.linalg.norm(pos - prev_pos))
                max_step_jump = max(max_step_jump, jump)

        prev_pos = pos.copy()
        samples.append({
            "f": f,
            "t": round(t, 4),
            "state": state.value,
            "pos": [round(float(pos[0]), 5), round(float(pos[1]), 5), round(float(pos[2]), 5)],
            "vel": [round(float(vel[0]), 5), round(float(vel[1]), 5), round(float(vel[2]), 5)],
            "quat": [round(float(q_cur.w), 5), round(float(q_cur.x), 5), round(float(q_cur.y), 5), round(float(q_cur.z), 5)],
            "dissolve": round(dissolve, 4),
            "particle_on": round(particle_on, 2),
            "visible": bool(visible),
        })

    stats = {
        "slot_id": item.slot_id,
        "proto": item.proto,
        "layer": item.layer,
        "style": item.trajectory_style,
        "is_petal": item.is_petal,
        "max_frame_step_m": round(max_step_jump, 5),
        "min_y_m": round(min_y, 4),
        "min_eye_ellipsoid_ratio": round(min_eye_ellipsoid, 3),
        "reset_error_m": round(float(np.linalg.norm(np.array(samples[-1]["pos"]) - p0)), 6),
        "t_release_start": item.t_release_start,
        "t_rel_end": round(t_rel_end, 3),
        "t_part_start": round(t_part_start, 3),
        "t_dissolve_start": round(t_dissolve_start, 3),
        "t_dissolve_end": round(t_dissolve_end, 3),
    }
    return samples, stats
