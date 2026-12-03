"""Take-off distance under uncertainty: reduced (in the loop) and full (finalists).

Equations, assumptions and limits: docs/models/monte_carlo.md.
"""

from functools import cache

import numpy as np

from core.evaluate import Setup, conditions_of, largest_takeoff_mass_kg
from core.performance.takeoff import simulate_takeoff
from core.robustness.uncertainty import N_FULL, N_LOOP, QUANTILE, samples
from core.schemas import AircraftDesign, Scenario

SEED = 1  # recorded in every result that uses the sets


@cache
def loop_samples() -> np.ndarray:
    return samples(N_LOOP, SEED, full=False)


def distances_m(
    design, mtow_kg, conditions, setup: Setup, sample_set, clmax=None
) -> np.ndarray:
    """Critical (worst condition) take-off distance of each sample row."""
    if design.motor is not None:
        raise ValueError(
            "the catalog powertrain is not supported in the robustness paths yet"
        )
    obstacle_m = setup.regulation.limits.obstacle_height_m
    out = []
    for row in sample_set:
        clmax_factor, cd0, thrust, friction, mass, *wind = row
        out.append(
            max(
                simulate_takeoff(
                    design,
                    setup.data,
                    mass_kg=mtow_kg * mass,
                    rho_kgm3=density,
                    headwind_mps=headwind * (wind[0] if wind else 1.0),
                    thrust_factor=setup.thrust_factor * thrust,
                    friction=setup.data.friction.dry * friction,
                    clmax=clmax,
                    clmax_factor=clmax_factor,
                    cd0_factor=cd0,
                    obstacle_height_m=obstacle_m,
                ).distance_m
                for _, density, headwind in conditions
            )
        )
    return np.array(out)


def quantile_m(distances: np.ndarray, q: float = QUANTILE) -> float:
    # "higher": never interpolates towards an infinite distance (no take-off).
    return float(np.quantile(distances, q, method="higher"))


def takeoff_quantile_m(
    design, mtow_kg, scenarios, setup, *, full=False, q=QUANTILE, clmax=None
):
    sample_set = samples(N_FULL if full else N_LOOP, SEED, full=full)
    conditions = conditions_of(scenarios, setup)
    return quantile_m(
        distances_m(design, mtow_kg, conditions, setup, sample_set, clmax), q
    )


def robustness_margin(quantile_distance_m: float, setup: Setup) -> float:
    """(S_max - S_q) / S_max against the regulation limit, which the quantile
    replaces the nominal runway margin for (D033)."""
    limit = setup.regulation.limits.takeoff_distance_max_m
    return (limit - quantile_distance_m) / limit


def largest_mass_at_quantile_kg(
    design: AircraftDesign,
    lightest_kg,
    scenario: Scenario,
    setup,
    q,
    sample_set,
    clmax=None,
) -> float:
    conditions = conditions_of((scenario,), setup)
    return largest_takeoff_mass_kg(
        design,
        lightest_kg,
        conditions,
        setup,
        distance_of=lambda mass: quantile_m(
            distances_m(design, mass, conditions, setup, sample_set, clmax), q
        ),
        clmax=clmax,
        limit_m=setup.regulation.limits.takeoff_distance_max_m,
    )


AGREEMENT_TOLERANCE = 0.05  # relative; TODO_CONFIRM (ASSUMPTIONS #35)


def compare(design, mtow_kg, scenarios, setup: Setup, clmax=None) -> dict:
    """Reduced and full quantiles of one aircraft, and whether the loop's is
    optimistic by more than the tolerance."""
    reduced = takeoff_quantile_m(design, mtow_kg, scenarios, setup, clmax=clmax)
    full = takeoff_quantile_m(design, mtow_kg, scenarios, setup, full=True, clmax=clmax)
    return {
        "takeoff_q_reduced_m": reduced,
        "takeoff_q_full_m": full,
        "robustness_margin": robustness_margin(full, setup),
        "mc_agrees": reduced >= full * (1 - AGREEMENT_TOLERANCE),
    }
