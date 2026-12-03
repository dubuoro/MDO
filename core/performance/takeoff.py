"""Simplified take-off over an obstacle: ground roll, rotation and transition climb.

Equations, assumptions and limits: docs/models/takeoff.md.
"""

import math
from dataclasses import dataclass

from numba import njit

from core.aerodynamics.polar import drag_coefficient, lift_slope_per_rad
from core.aircraft_data import AircraftData
from core.geometry.parametric import geometry
from core.schemas import AircraftDesign

GRAVITY_MPS2 = 9.81
# Method of the 2026 performance report, pp. 17-20, after Gudmundsson.
LIFT_OFF_SPEED_FACTOR = 1.1  # times stall speed
ROTATION_TIME_S = 1.0
TRANSITION_SPEED_FACTOR = 1.15
TRANSITION_LOAD_FACTOR = 1.19
TRANSITION_CL_FRACTION = 1.85 / 2.2446  # of CLmax; TODO_CONFIRM (ASSUMPTIONS #29)
_TIME_STEP_S = 0.01
_MAX_ROLL_TIME_S = 60.0


@njit(cache=True)
def _ground_acceleration(
    speed,
    mass_kg,
    half_rho_s,
    cl_ground,
    cd_ground,
    thrust_c0_N,
    thrust_c1,
    thrust_c2,
    thrust_scale,
    friction,
):
    thrust_N = thrust_scale * (thrust_c0_N + thrust_c1 * speed + thrust_c2 * speed**2)
    drag_N = half_rho_s * speed * abs(speed) * cd_ground  # signed, for a tailwind
    lift_N = half_rho_s * max(speed, 0.0) ** 2 * cl_ground
    normal_N = max(mass_kg * GRAVITY_MPS2 - lift_N, 0.0)
    return (thrust_N - drag_N - friction * normal_N) / mass_kg


@njit(cache=True)
def takeoff_kernel(
    mass_kg,
    rho_kgm3,
    wing_area_m2,
    cl_max,
    cl_ground,
    cd_ground,
    cl_transition,
    cd_transition,
    thrust_c0_N,
    thrust_c1,
    thrust_c2,
    thrust_scale,
    friction,
    headwind_mps,
    obstacle_m,
):
    """Returns (ground distance to clear the obstacle, ground roll, roll time,
    lift-off airspeed, climb angle). Distances are inf when it cannot take off."""
    weight_N = mass_kg * GRAVITY_MPS2
    stall_mps = math.sqrt(2 * weight_N / (rho_kgm3 * wing_area_m2 * cl_max))
    lift_off_mps = LIFT_OFF_SPEED_FACTOR * stall_mps
    half_rho_s = 0.5 * rho_kgm3 * wing_area_m2

    # Ground roll in airspeed; the aircraft starts at rest, so at the headwind.
    forces = (
        mass_kg,
        half_rho_s,
        cl_ground,
        cd_ground,
        thrust_c0_N,
        thrust_c1,
        thrust_c2,
        thrust_scale,
        friction,
    )
    speed, roll_m, time_s = headwind_mps, 0.0, 0.0
    while speed < lift_off_mps:
        accel = _ground_acceleration(speed, *forces)
        if accel > 0:
            # Midpoint rule: second order, so the 10 ms step is accurate enough.
            step = min(_TIME_STEP_S, (lift_off_mps - speed) / accel)
            accel = _ground_acceleration(speed + accel * step / 2, *forces)
        if accel <= 0 or time_s > _MAX_ROLL_TIME_S:
            return math.inf, math.inf, math.inf, lift_off_mps, 0.0
        # The last step is shortened, so distance varies smoothly with the inputs.
        remaining_s = (lift_off_mps - speed) / accel
        step = min(_TIME_STEP_S, remaining_s)
        next_speed = lift_off_mps if step == remaining_s else speed + accel * step
        roll_m += ((speed + next_speed) / 2 - headwind_mps) * step
        time_s += step
        speed = next_speed

    rotation_m = max(lift_off_mps - headwind_mps, 0.0) * ROTATION_TIME_S

    climb_mps = TRANSITION_SPEED_FACTOR * stall_mps
    thrust_N = thrust_scale * (
        thrust_c0_N + thrust_c1 * climb_mps + thrust_c2 * climb_mps**2
    )
    sine = min(thrust_N / weight_N - cd_transition / cl_transition, 0.99)
    if sine <= 0:
        return math.inf, roll_m, time_s, lift_off_mps, 0.0
    angle = math.asin(sine)
    radius_m = climb_mps**2 / (GRAVITY_MPS2 * (TRANSITION_LOAD_FACTOR - 1))
    arc_height_m = radius_m * (1 - math.cos(angle))
    if arc_height_m >= obstacle_m:
        air_m = math.sqrt(radius_m**2 - (radius_m - obstacle_m) ** 2)
    else:
        air_m = radius_m * sine + (obstacle_m - arc_height_m) / math.tan(angle)
    air_m *= max(climb_mps - headwind_mps, 0.0) / climb_mps
    return roll_m + rotation_m + air_m, roll_m, time_s, lift_off_mps, angle


@dataclass(frozen=True)
class Takeoff:
    distance_m: float  # to clear the obstacle
    ground_roll_m: float
    ground_time_s: float
    lift_off_speed_mps: float
    climb_angle_rad: float


def simulate_takeoff(
    design: AircraftDesign,
    data: AircraftData,
    *,
    mass_kg: float,
    rho_kgm3: float,
    obstacle_height_m: float,
    headwind_mps: float = 0.0,  # at wing height
    thrust_factor: float = 1.0,
    friction: float | None = None,  # dry runway by default
    clmax: float | None = None,  # 3D maximum lift, default from the aircraft data
    clmax_factor: float = 1.0,  # uncertainty multipliers, see core/robustness
    cd0_factor: float = 1.0,
    thrust_override=None,  # a PolyThrust from the catalog powertrain (M3)
) -> Takeoff:
    thrust = data.thrust if thrust_override is None else thrust_override
    ground = data.ground
    if thrust.reference_density_kgm3 is None:
        raise ValueError("the thrust curve has no reference density")
    shape = geometry(design)
    incidence_change = design.wing_incidence_rad - data.design.wing_incidence_rad
    cl_ground = ground.cl_ground + lift_slope_per_rad(shape.aspect_ratio) * (
        incidence_change
    )
    # Ground effect on the lift-dependent drag, wing at height h.
    ratio = (16 * ground.wing_height_m / design.span_m) ** 2
    induced = drag_coefficient(cl_ground, 0.0, shape.aspect_ratio)
    cd0 = data.drag.cd0 * cd0_factor
    cd_ground = cd0 + induced * ratio / (1 + ratio)
    cl_max = (data.wing_lift.clmax if clmax is None else clmax) * clmax_factor
    cl_transition = TRANSITION_CL_FRACTION * cl_max
    return Takeoff(
        *takeoff_kernel(
            mass_kg,
            rho_kgm3,
            shape.wing_area_m2,
            cl_max,
            cl_ground,
            cd_ground,
            cl_transition,
            drag_coefficient(cl_transition, cd0, shape.aspect_ratio),
            thrust.c0_N,
            thrust.c1_N_per_mps,
            thrust.c2_N_per_mps2,
            thrust_factor * rho_kgm3 / thrust.reference_density_kgm3,
            data.friction.dry if friction is None else friction,
            headwind_mps,
            obstacle_height_m,
        )
    )
