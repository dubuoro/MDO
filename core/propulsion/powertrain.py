"""Motor and propeller on a battery: thrust from the torque balance.

Voc(SoC) and the static anchor are provisional TODO_CONFIRM values (ASSUMPTIONS #44-47).
Equations, assumptions and limits: docs/models/powertrain.md.
"""

import argparse
import itertools
import math
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from core.catalog import Battery, Motor, load_catalog
from core.propulsion.prop_data import PropTable, coefficients, load_prop_table

# TODO_CONFIRM: straight line between an empty and a full LiPo cell, no source.
VOC_CELL_EMPTY_V = 3.5
VOC_CELL_FULL_V = 4.2
# TODO_CONFIRM: static thrust anchor, 1.0 until a bench test; it fades out by this J.
K_STATIC = 1.0
STATIC_BLEND_J = 0.1


def open_circuit_voltage_V(battery: Battery, soc: float) -> float:
    return battery.cells * (
        VOC_CELL_EMPTY_V + (VOC_CELL_FULL_V - VOC_CELL_EMPTY_V) * soc
    )


@dataclass(frozen=True)
class Operating:
    thrust_N: float
    rpm: float
    current_A: float  # drawn from the battery
    power_W: float  # electrical, at the pack terminals
    shaft_power_W: float
    extrapolated: bool  # the propeller table was left (rpm or J)


def operate(
    motor: Motor,
    table: PropTable,
    battery: Battery,
    *,
    speed_mps: float,
    rho_kgm3: float,
    soc: float = 1.0,
    k_static: float = K_STATIC,
    throttle: float = 1.0,
) -> Operating:
    """Equilibrium rpm where the motor torque equals the propeller torque.

    `throttle` is an ideal ESC: the motor sees `throttle` times the terminal voltage,
    so the battery supplies `throttle` times the motor current."""
    if not all(
        math.isfinite(v) for v in (speed_mps, rho_kgm3, soc, k_static, throttle)
    ):
        raise ValueError("inputs must be finite")
    if rho_kgm3 <= 0 or speed_mps < 0 or not 0 <= soc <= 1 or k_static <= 0:
        raise ValueError("density > 0, speed >= 0, 0 <= soc <= 1 and k_static > 0")
    if not 0 <= throttle <= 1:
        raise ValueError("throttle must be in [0, 1]")
    if throttle == 0:
        return Operating(0.0, 0.0, 0.0, 0.0, 0.0, False)
    v_oc = open_circuit_voltage_V(battery, soc)
    r_total = motor.resistance_ohm + throttle**2 * battery.internal_resistance_ohm
    k_e = 1 / motor.kv_radps_per_V  # V s/rad; the catalog stores Kv in SI
    diameter = table.diameter_m

    def motor_current(omega: float) -> float:
        return (throttle * v_oc - k_e * omega) / r_total

    def propeller(omega: float) -> tuple[float, float, bool]:
        n = omega / (2 * math.pi)
        ct, cp, extrapolated = coefficients(table, n * 60, speed_mps / (n * diameter))
        ct *= 1 + (k_static - 1) * max(
            0.0, 1 - speed_mps / (n * diameter) / STATIC_BLEND_J
        )
        return (
            ct * rho_kgm3 * n**2 * diameter**4,
            cp * rho_kgm3 * n**3 * diameter**5,
            extrapolated,
        )

    def residual(omega: float) -> float:
        return (
            k_e * (motor_current(omega) - motor.no_load_current_A)
            - propeller(omega)[1] / omega
        )

    omega_low, omega_high = 1e-3, throttle * v_oc / k_e
    if residual(omega_low) <= 0:  # the pack cannot even overcome the no-load current
        return Operating(0.0, 0.0, 0.0, 0.0, 0.0, False)
    if residual(omega_high) >= 0:  # the propeller drives the motor: no-load speed
        omega = omega_high
    else:
        omega = brentq(residual, omega_low, omega_high, xtol=1e-12, rtol=1e-13)
    thrust, shaft, extrapolated = propeller(omega)
    amps = throttle * motor_current(omega)
    terminals = (v_oc - amps * battery.internal_resistance_ohm) * amps
    return Operating(
        thrust, omega * 60 / (2 * math.pi), amps, terminals, shaft, extrapolated
    )


def throttle_for_thrust(
    motor: Motor,
    table: PropTable,
    battery: Battery,
    *,
    thrust_N: float,
    speed_mps: float,
    rho_kgm3: float,
    soc: float = 1.0,
) -> float:
    """The throttle in [0, 1] whose thrust equals `thrust_N` at this airspeed."""
    if not math.isfinite(thrust_N) or thrust_N < 0:
        raise ValueError("thrust must be finite and not negative")
    if thrust_N == 0:
        return 0.0

    def thrust_at(throttle: float) -> float:
        return operate(
            motor,
            table,
            battery,
            speed_mps=speed_mps,
            rho_kgm3=rho_kgm3,
            soc=soc,
            throttle=throttle,
        ).thrust_N

    if thrust_N > thrust_at(1.0):
        raise ValueError(f"{thrust_N:.1f} N is above the full-throttle thrust")
    # Thrust is not monotonic at low throttle (windmilling), so take the crossing
    # closest to full throttle: the first grid cell, from the top, that drops below.
    grid = [i / 50 for i in range(50, -1, -1)]
    for high, low in itertools.pairwise(grid):
        if thrust_at(low) <= thrust_N:
            return float(
                brentq(lambda d: thrust_at(d) - thrust_N, low, high, xtol=1e-12)
            )
    return 0.0


@dataclass(frozen=True)
class PolyThrust:
    """T = c0 + c1 V + c2 V^2 at `reference_density_kgm3`, as the take-off consumes it."""

    c0_N: float
    c1_N_per_mps: float
    c2_N_per_mps2: float
    reference_density_kgm3: float


def thrust_polynomial(
    motor: Motor,
    table: PropTable,
    battery: Battery,
    *,
    rho_kgm3: float,
    soc: float = 1.0,
    k_static: float = K_STATIC,
    speed_max_mps: float = 20.0,
) -> PolyThrust:
    """Least-squares quadratic of the solver's thrust over 0 to `speed_max_mps`."""
    speeds = np.linspace(0.0, speed_max_mps, 41)
    thrust = [
        operate(
            motor,
            table,
            battery,
            speed_mps=v,
            rho_kgm3=rho_kgm3,
            soc=soc,
            k_static=k_static,
        ).thrust_N
        for v in speeds
    ]
    c2, c1, c0 = np.polyfit(speeds, thrust, 2)
    return PolyThrust(float(c0), float(c1), float(c2), rho_kgm3)


# TODO_CONFIRM: the 2026 tunnel test's pack is unknown; the team's 6S 3300 mAh is used
# (engineer, 2026-12-02) with the synthetic generic-6s resistance scaled by capacity.
_PACK_CAPACITY_AH = 3.3


def provisional_pack(catalog) -> Battery:
    """The team's 6S 3300 mAh: the synthetic generic-6s resistance scaled by capacity."""
    generic = next(b for b in catalog.batteries if b.id == "generic-6s")
    return generic.model_copy(
        update={
            "capacity_Ah": _PACK_CAPACITY_AH,
            "internal_resistance_ohm": generic.internal_resistance_ohm
            * generic.capacity_Ah
            / _PACK_CAPACITY_AH,
        }
    )


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Model thrust against the 2026 tunnel measurement"
    )
    parser.add_argument("--soc", type=float, default=1.0)
    args = parser.parse_args(argv)
    catalog = load_catalog(root / "data" / "catalog")
    motor = next(m for m in catalog.motors if m.id == "tmotor-mn7005-kv230")
    prop = next(p for p in catalog.propellers if p.id == "apc-22x12e")
    pack = provisional_pack(catalog)
    with (root / "data" / "history" / "2026.toml").open("rb") as file:
        measured = tomllib.load(file)["thrust"]
    rho = measured["reference_density_kgm3"]
    table = load_prop_table(root / "data" / "catalog", prop)
    print(f"{motor.model} + {prop.model} on 6S 3300 mAh (provisional), rho {rho} kg/m3")
    print(f"{'V [m/s]':>8}{'measured [N]':>14}{'model [N]':>11}{'diff %':>8}")
    try:
        for speed in (0, 5, 10, 15, 20):
            point = operate(
                motor, table, pack, speed_mps=speed, rho_kgm3=rho, soc=args.soc
            )
            real = (
                measured["c0_N"]
                + measured["c1_N_per_mps"] * speed
                + measured["c2_N_per_mps2"] * speed**2
            )
            print(
                f"{speed:>8}{real:>14.1f}{point.thrust_N:>11.1f}"
                f"{100 * (point.thrust_N / real - 1):>8.1f}"
            )
            if speed == 0:
                static = point
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(
        f"static: {static.rpm:.0f} rpm, {static.current_A:.1f} A, "
        f"{static.power_W:.0f} W at the pack terminals"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
