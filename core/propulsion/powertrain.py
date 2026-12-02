"""Motor and propeller on a battery: thrust from the torque balance.

Voc(SoC) and the static anchor are provisional TODO_CONFIRM values (ASSUMPTIONS #44-47).
Equations, assumptions and limits: docs/models/powertrain.md.
"""

import math
from dataclasses import dataclass

from scipy.optimize import brentq

from core.catalog import Battery, Motor
from core.propulsion.prop_data import PropTable, coefficients

# TODO_CONFIRM: straight line between an empty and a full LiPo cell, no source.
VOC_CELL_EMPTY_V = 3.5
VOC_CELL_FULL_V = 4.2
# TODO_CONFIRM: static thrust anchor, 1.0 until a bench test; it fades out by this J.
K_STATIC = 1.0
STATIC_BLEND_J = 0.1


@dataclass(frozen=True)
class Operating:
    thrust_N: float
    rpm: float
    current_A: float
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
) -> Operating:
    """Equilibrium rpm where the motor torque equals the propeller torque."""
    if not all(math.isfinite(v) for v in (speed_mps, rho_kgm3, soc, k_static)):
        raise ValueError("inputs must be finite")
    if rho_kgm3 <= 0 or speed_mps < 0 or not 0 <= soc <= 1 or k_static <= 0:
        raise ValueError("density > 0, speed >= 0, 0 <= soc <= 1 and k_static > 0")
    v_oc = battery.cells * (
        VOC_CELL_EMPTY_V + (VOC_CELL_FULL_V - VOC_CELL_EMPTY_V) * soc
    )
    r_total = motor.resistance_ohm + battery.internal_resistance_ohm
    k_e = 1 / motor.kv_radps_per_V  # V s/rad; the catalog stores Kv in SI
    diameter = table.diameter_m

    def current(omega: float) -> float:
        return (v_oc - k_e * omega) / r_total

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
            k_e * (current(omega) - motor.no_load_current_A)
            - propeller(omega)[1] / omega
        )

    omega_low, omega_high = 1e-3, v_oc / k_e
    if residual(omega_low) <= 0:  # the pack cannot even overcome the no-load current
        return Operating(0.0, 0.0, 0.0, 0.0, 0.0, False)
    if residual(omega_high) >= 0:  # the propeller drives the motor: no-load speed
        omega = omega_high
    else:
        omega = brentq(residual, omega_low, omega_high, xtol=1e-12, rtol=1e-13)
    thrust, shaft, extrapolated = propeller(omega)
    amps = current(omega)
    terminals = (v_oc - amps * battery.internal_resistance_ohm) * amps
    return Operating(
        thrust, omega * 60 / (2 * math.pi), amps, terminals, shaft, extrapolated
    )
