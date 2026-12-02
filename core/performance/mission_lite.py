"""Energy of one flight round: take-off, climb, cruise for the rest of the mission
time, idle landing, against the usable battery energy.

The provisional constants are TODO_CONFIRM values (ASSUMPTIONS #48-52).
Equations, assumptions and limits: docs/models/mission_lite.md.
"""

import math
from dataclasses import dataclass

from core.aerodynamics.polar import drag_coefficient
from core.aircraft_data import AircraftData
from core.catalog import Battery, Motor
from core.geometry.parametric import geometry
from core.performance.takeoff import Takeoff
from core.propulsion.powertrain import (
    open_circuit_voltage_V,
    operate,
    throttle_for_thrust,
)
from core.propulsion.prop_data import PropTable
from core.schemas import AircraftDesign

G_MPS2 = 9.80665
CRUISE_ALTITUDE_M = 30.0  # TODO_CONFIRM
K_CRUISE = 1.3  # TODO_CONFIRM: cruise speed over stall speed
LANDING_TIME_S = 15.0  # TODO_CONFIRM: approach and landing at idle
USABLE_FRACTION = 0.8  # TODO_CONFIRM (ASSUMPTIONS #18)
RESERVE_FRACTION = 0.2  # TODO_CONFIRM: turns, avionics, servos


@dataclass(frozen=True)
class Mission:
    energy_J: dict[str, float]  # takeoff, climb, cruise, landing
    e_req_Wh: float  # phases plus the reserve
    e_usable_Wh: float
    margin: float  # (e_req - e_usable) / e_usable, hard constraint <= 0
    peak_power_W: float  # full throttle at standstill, at the pack terminals
    peak_current_A: float
    c_rate: float
    cruise_time_s: float
    cruise_throttle: float


def mission_lite(
    design: AircraftDesign,
    data: AircraftData,
    motor: Motor,
    table: PropTable,
    battery: Battery,
    *,
    mass_kg: float,
    rho_kgm3: float,
    takeoff: Takeoff,
    clmax: float,
    mission_time_s: float = 70.0,  # engineer, 2026-12-02: 60 to 70 s
    altitude_m: float = CRUISE_ALTITUDE_M,
    k_cruise: float = K_CRUISE,
    landing_time_s: float = LANDING_TIME_S,
    usable_fraction: float = USABLE_FRACTION,
    reserve_fraction: float = RESERVE_FRACTION,
    soc: float = 1.0,
) -> Mission:
    numbers = (mass_kg, rho_kgm3, clmax, mission_time_s, altitude_m, k_cruise)
    if not all(math.isfinite(v) and v > 0 for v in numbers):
        raise ValueError("mass, density, clmax, time and altitude must be positive")
    if k_cruise <= 1 or not 0 < usable_fraction <= 1 or not 0 < reserve_fraction <= 1:
        raise ValueError("k_cruise > 1 and both fractions in (0, 1]")
    if landing_time_s < 0:
        raise ValueError("landing time must not be negative")

    def power_at(speed: float, throttle: float = 1.0):
        return operate(
            motor,
            table,
            battery,
            speed_mps=speed,
            rho_kgm3=rho_kgm3,
            soc=soc,
            throttle=throttle,
        )

    shape = geometry(design)
    weight = mass_kg * G_MPS2
    speed = k_cruise * math.sqrt(2 * weight / (rho_kgm3 * shape.wing_area_m2 * clmax))
    q_s = 0.5 * rho_kgm3 * speed**2 * shape.wing_area_m2
    drag = q_s * drag_coefficient(weight / q_s, data.drag.cd0, shape.aspect_ratio)

    # Take-off at full throttle: mean power over the roll, then the air part at lift-off speed.
    p_roll = (power_at(0.0).power_W + power_at(takeoff.lift_off_speed_mps).power_W) / 2
    air_time = (
        max(0.0, takeoff.distance_m - takeoff.ground_roll_m)
        / takeoff.lift_off_speed_mps
    )
    p_lof = power_at(takeoff.lift_off_speed_mps).power_W
    takeoff_time = takeoff.ground_time_s + air_time
    e_takeoff = p_roll * takeoff.ground_time_s + p_lof * air_time

    # Climb at the cruise speed with the excess thrust.
    full = power_at(speed)
    climb_rate = speed * (full.thrust_N - drag) / weight
    if climb_rate <= 0:
        raise ValueError("the aircraft cannot climb at full throttle")
    climb_time = altitude_m / climb_rate
    e_climb = full.power_W * climb_time

    # Cruise: the throttle that balances the drag, for the rest of the mission.
    throttle = throttle_for_thrust(
        motor,
        table,
        battery,
        thrust_N=drag,
        speed_mps=speed,
        rho_kgm3=rho_kgm3,
        soc=soc,
    )
    cruise_time = max(0.0, mission_time_s - landing_time_s - takeoff_time - climb_time)
    e_cruise = power_at(speed, throttle).power_W * cruise_time

    energy = {
        "takeoff": e_takeoff,
        "climb": e_climb,
        "cruise": e_cruise,
        "landing": 0.0,
    }
    e_req = sum(energy.values()) / 3600 * (1 + reserve_fraction)
    e_usable = (
        battery.capacity_Ah
        * (
            open_circuit_voltage_V(battery, 1.0)
            + open_circuit_voltage_V(battery, 1.0 - usable_fraction)
        )
        / 2
    )
    static = power_at(0.0)
    return Mission(
        energy_J=energy,
        e_req_Wh=e_req,
        e_usable_Wh=e_usable,
        margin=(e_req - e_usable) / e_usable,
        peak_power_W=static.power_W,
        peak_current_A=static.current_A,
        c_rate=static.current_A / battery.capacity_Ah,
        cruise_time_s=cruise_time,
        cruise_throttle=throttle,
    )
