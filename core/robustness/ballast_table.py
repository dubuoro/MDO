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
from core.robustness.monte_carlo import (
    distances_m,
    largest_mass_at_quantile_kg,
    quantile_m,
)
from core.schemas import AircraftDesign, ResolvedDesign, Scenario

# Axes of the table: TODO_CONFIRM (ASSUMPTIONS #33).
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
    *,
    quantile: float | None = None,
    sample_set=None,
) -> list[dict]:
    """One row per scenario. The structure is the one sized for `resolved`, so
    masses above its take-off mass are flagged. With `quantile` and `sample_set`
    the take-off distance is that quantile under uncertainty, against the
    regulation limit instead of the nominal margin (D033)."""
    limits = setup.regulation.limits
    rows = []
    for scenario in scenarios or grid():
        condition = conditions_of((scenario,), setup)
        ((_, density, headwind),) = condition
        if quantile is None:
            mtow_kg = largest_takeoff_mass_kg(
                design, resolved.empty_mass_kg, condition, setup, clmax=resolved.clmax
            )
            (takeoff,) = takeoffs(design, mtow_kg, condition, setup, resolved.clmax)
            distance_m, runway = takeoff.distance_m, runway_m(setup)
        else:
            mtow_kg = largest_mass_at_quantile_kg(
                design,
                resolved.empty_mass_kg,
                scenario,
                setup,
                quantile,
                sample_set,
                resolved.clmax,
            )
            distance_m = quantile_m(
                distances_m(
                    design, mtow_kg, condition, setup, sample_set, resolved.clmax
                ),
                quantile,
            )
            runway = setup.regulation.limits.takeoff_distance_max_m
        fits = distance_m <= runway
        payload_kg = mtow_kg - resolved.empty_mass_kg if fits else 0.0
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
                "runway_margin": setup.takeoff_margin if quantile is None else 0.0,
                "takeoff_quantile": quantile,
                "thrust_factor": setup.thrust_factor,
            }
        )
    return rows
