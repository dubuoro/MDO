"""Largest payload of a built aircraft in each weather, within the runway margin.

L0: no uncertainty percentile and no centre of gravity check (D032).
"""

import itertools
import math

from core.environment.atmosphere import density_altitude_m
from core.evaluate import (
    Setup,
    conditions_of,
    largest_takeoff_mass_kg,
    runway_m,
    takeoffs,
)
from core.schemas import AircraftDesign, ResolvedDesign, Scenario

# Axes of the table: TODO_CONFIRMAR (ASSUMPTIONS #33).
FIELD_ALTITUDES_M = (400.0, 600.0, 800.0)  # pressure altitude
TEMPS_DEGC = (15, 20, 25, 30, 35, 40)
HEADWINDS_MPS = (0.0, 2.0, 4.0)  # at the wind reference height
REL_HUMIDITY_PCT = 75  # the humid, less dense side


def grid() -> tuple[Scenario, ...]:
    return tuple(
        Scenario.model_validate(
            {
                "name": f"{altitude:.0f}m_{temp}C_{headwind:.0f}mps",
                "temp_degC": temp,
                "rel_humidity_pct": REL_HUMIDITY_PCT,
                "altitude_m": altitude,
                "headwind_mps": headwind,
            }
        )
        for altitude, temp, headwind in itertools.product(
            FIELD_ALTITUDES_M, TEMPS_DEGC, HEADWINDS_MPS
        )
    )


def ballast_table(
    design: AircraftDesign,
    resolved: ResolvedDesign,
    setup: Setup,
    scenarios: tuple[Scenario, ...] | None = None,
) -> list[dict]:
    """One row per scenario. The structure is the one sized for `resolved`, so
    masses above its take-off mass are flagged."""
    limits = setup.regulation.limits
    rows = []
    for scenario in scenarios or grid():
        condition = conditions_of((scenario,), setup)
        ((_, density, headwind),) = condition
        mtow_kg = largest_takeoff_mass_kg(
            design, resolved.empty_mass_kg, condition, setup
        )
        (takeoff,) = takeoffs(design, mtow_kg, condition, setup)
        fits = takeoff.distance_m <= runway_m(setup)
        payload_kg = mtow_kg - resolved.empty_mass_kg if fits else 0.0
        distance_m = takeoff.distance_m
        rows.append(
            {
                "field_altitude_m": scenario.altitude_m,
                "temp_degC": round(scenario.temp_K - 273.15, 2),
                "rel_humidity": scenario.rel_humidity,
                "headwind_10m_mps": scenario.headwind_mps,
                "headwind_at_wing_mps": headwind,
                "air_density_kgm3": density,
                "density_altitude_m": float(density_altitude_m(density)),
                "takes_off": fits,
                "max_payload_kg": payload_kg,
                "mtow_kg": mtow_kg,
                "takeoff_distance_m": (
                    distance_m if math.isfinite(distance_m) else None
                ),
                "meets_minimum_payload": payload_kg >= limits.payload_min_kg,
                "above_structural_design": mtow_kg > resolved.mtow_kg + 0.001,
                "runway_margin": setup.takeoff_margin,
                "thrust_factor": setup.thrust_factor,
            }
        )
    return rows
