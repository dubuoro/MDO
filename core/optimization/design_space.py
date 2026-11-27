"""Objectives of the L0 problem, all minimized and always finite.

Mode A (payload is a design variable): -flight points, empty mass, -take-off margin.
Mode B (payload is an output): -flight points, empty mass.
"""

from core.evaluate import Setup
from core.schemas import AircraftDesign, EvalResult

LIFTING_SURFACES = 2  # wing and horizontal tail of the conventional monoplane


def f_cut(design: AircraftDesign, setup: Setup) -> tuple[float, ...]:
    """The worst value of each objective, given to cut candidates."""
    worst = (0.0, setup.regulation.limits.mtow_max_kg)
    return worst if design.payload_kg is None else (*worst, 1.0)


def objectives(
    design: AircraftDesign, result: EvalResult, setup: Setup
) -> tuple[float, ...]:
    if result.cut_stage is not None:
        return f_cut(design, setup)
    resolved = result.resolved
    proxy = setup.ruleset.proxy_objectives(
        payload_kg=resolved.payload_kg,
        empty_mass_kg=resolved.empty_mass_kg,
        span_m=design.span_m,
        lifting_surfaces=LIFTING_SURFACES,
    )
    values = (-proxy["flight_points"], resolved.empty_mass_kg)
    if design.payload_kg is None:
        return values
    takeoff = next(item for item in result.constraints if item.name == "takeoff")
    runway_m = setup.regulation.limits.takeoff_distance_max_m
    return (*values, -(runway_m - takeoff.value) / runway_m)
