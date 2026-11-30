"""Design variables and objectives of the L0 problem; objectives are minimized.

Mode A (payload is a design variable): -flight points, empty mass, -take-off margin.
Mode B (payload is an output): -flight points, empty mass.
"""

from typing import Literal

import numpy as np

from core.evaluate import Setup
from core.schemas import AircraftDesign, EvalResult

Mode = Literal["A", "B"]
LIFTING_SURFACES = 2  # wing and horizontal tail of the conventional monoplane
# Search ranges of the conventional monoplane: TODO_CONFIRMAR (ASSUMPTIONS #31).
# The span ceiling comes from the regulation.
_SPAN_MIN_M = 1.0
_BOUNDS = (
    ("root_chord_m", 0.30, 0.70),
    ("taper_ratio", 0.4, 1.0),  # tip chord over root chord
    ("rect_fraction", 0.0, 1.0),
    ("htail_area_m2", 0.05, 0.60),
    ("vtail_area_m2", 0.02, 0.40),
    ("tail_arm_m", 0.8, 2.0),
)
# Quantization step of each gene: TODO_CONFIRMAR (ASSUMPTIONS #32).
_STEPS = {
    "span_m": 0.005,
    "root_chord_m": 0.0025,
    "taper_ratio": 0.005,
    "rect_fraction": 0.01,
    "htail_area_m2": 0.001,
    "vtail_area_m2": 0.001,
    "tail_arm_m": 0.005,
    "payload_kg": 0.01,
}


def variables(setup: Setup, mode: Mode) -> tuple[tuple[str, float, float], ...]:
    """(name, low, high) of each gene, in genome order."""
    limits = setup.regulation.limits
    genes = (("span_m", _SPAN_MIN_M, limits.span_max_m), *_BOUNDS)
    if mode == "B":
        return genes
    return (*genes, ("payload_kg", limits.payload_min_kg, limits.mtow_max_kg))


def quantize(x: np.ndarray, setup: Setup, mode: Mode) -> np.ndarray:
    """Snaps one genome, or one per row, to the grid of each gene. Idempotent."""
    names, low, high = zip(*variables(setup, mode), strict=True)
    step = np.array([_STEPS[name] for name in names])
    return np.clip(np.round(x / step) * step, low, high)


def design_from(x: np.ndarray, setup: Setup, mode: Mode) -> AircraftDesign:
    """Incidence and tail aspect ratio stay as in the aircraft data (D030)."""
    names = [name for name, _, _ in variables(setup, mode)]
    genes = dict(zip(names, map(float, x), strict=True))
    genes["tip_chord_m"] = genes.pop("taper_ratio") * genes["root_chord_m"]
    base = setup.data.design.model_dump(exclude={"payload_kg"})
    return AircraftDesign.model_validate(base | genes)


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
