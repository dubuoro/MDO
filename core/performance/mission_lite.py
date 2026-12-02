"""Energy of one flight round: take-off, climb, cruise for the rest of the mission
time, idle landing, against the usable battery energy.

The provisional constants are TODO_CONFIRM values (ASSUMPTIONS #48-52).
Equations, assumptions and limits: docs/models/mission_lite.md.
"""

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

from core.aerodynamics.polar import drag_coefficient
from core.aircraft_data import AircraftData, load_aircraft_data
from core.catalog import Battery, Motor, load_catalog
from core.geometry.parametric import geometry
from core.performance.takeoff import Takeoff, simulate_takeoff
from core.propulsion.powertrain import (
    open_circuit_voltage_V,
    operate,
    provisional_pack,
    throttle_for_thrust,
)
from core.propulsion.prop_data import PropTable, load_prop_table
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
    if k_cruise <= 1 or not 0 < usable_fraction <= 1 or not 0 <= reserve_fraction <= 1:
        raise ValueError("k_cruise > 1 and both fractions in (0, 1]")
    take = (takeoff.ground_time_s, takeoff.distance_m, takeoff.ground_roll_m)
    if not all(math.isfinite(v) for v in take) or not (
        math.isfinite(takeoff.lift_off_speed_mps) and takeoff.lift_off_speed_mps > 0
    ):
        raise ValueError(
            "the take-off result must be finite with a positive lift-off speed"
        )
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
        * usable_fraction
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


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Energy of one flight round")
    parser.add_argument("--mission-time-s", type=float, default=70.0)
    parser.add_argument("--soc", type=float, default=1.0)
    args = parser.parse_args(argv)
    data = load_aircraft_data(root / "data" / "reference_dummy" / "model.toml")
    catalog = load_catalog(root / "data" / "catalog")
    motor = next(m for m in catalog.motors if m.id == "tmotor-mn7005-kv230")
    prop = next(p for p in catalog.propellers if p.id == "apc-22x12e")
    table = load_prop_table(root / "data" / "catalog", prop)
    mass_kg, rho = data.design_point.mtow_kg, 1.1081
    try:
        takeoff = simulate_takeoff(
            data.design, data, mass_kg=mass_kg, rho_kgm3=rho, obstacle_height_m=0.9
        )
        mission = mission_lite(
            data.design,
            data,
            motor,
            table,
            provisional_pack(catalog),
            mass_kg=mass_kg,
            rho_kgm3=rho,
            takeoff=takeoff,
            clmax=data.wing_lift.clmax,
            mission_time_s=args.mission_time_s,
            soc=args.soc,
        )
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"{mass_kg} kg, {rho} kg/m3, 6S 3300 mAh (provisional), {motor.model}")
    for phase, joules in mission.energy_J.items():
        print(f"{phase:<10}{joules / 3600:>8.2f} Wh")
    print(
        f"required {mission.e_req_Wh:.2f} Wh with reserve, usable {mission.e_usable_Wh:.1f} Wh"
    )
    print(f"margin {mission.margin:+.2f} (<= 0 passes)")
    print(
        f"cruise {mission.cruise_time_s:.0f} s at throttle {mission.cruise_throttle:.2f}; "
        f"peak power {mission.peak_power_W:.0f} W, {mission.peak_current_A:.1f} A, "
        f"{mission.c_rate:.1f} C"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
