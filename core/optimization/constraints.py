"""Hard constraints, the only ones in G: dimensionless, satisfied when g <= 0."""

from dataclasses import dataclass

import numpy as np

from core.schemas import ConstraintResult, EvalResult

G_CLIP = 10.0
# Constraints of a stage that was not reached: the clip value, so that passing a
# stage always ranks better than failing it.
G_SENTINEL = G_CLIP


@dataclass(frozen=True)
class Constraint:
    name: str
    stage: str
    sense: str  # "upper": value <= limit; "lower": value >= limit


# The order of G. Take-off sits in stage 1 at L0 (D008).
CONSTRAINTS = (
    Constraint("span", "0", "upper"),
    Constraint("vtail_volume", "0", "lower"),
    Constraint("htail_volume", "0", "lower"),
    Constraint("mass_convergence", "1", "upper"),
    Constraint("aero_solver", "1", "upper"),  # 0 solved, 1 failed (L1)
    Constraint("mtow", "1", "upper"),
    Constraint("payload", "1", "lower"),
    Constraint("takeoff", "1", "upper"),
    # Mission energy margin (e_req - e_usable) / e_usable; trivially met without a
    # catalog powertrain.
    Constraint("energy", "1", "upper"),
    # Value 1 + excess against limit 1: the battery shift the window cannot give, over
    # its length; the static margin outside the load case envelope.
    Constraint("battery_fit", "1", "upper"),
    Constraint("cg_envelope", "1", "upper"),
    # Gear (D045): tip-back out of its range (1 + excursion over the range width),
    # turnover angle against its limit, propeller clearance against its minimum.
    Constraint("tip_back", "1", "upper"),
    Constraint("turnover", "1", "upper"),
    Constraint("prop_clearance", "1", "lower"),
)


def normalized(value: float | None, limit: float | None, sense: str) -> float:
    """None: not computed, or not finite (e.g. the aircraft cannot take off)."""
    if value is None:
        return G_SENTINEL
    excess = value - limit if sense == "upper" else limit - value
    return min(excess / abs(limit), G_CLIP)


def constraint_results(raw: dict) -> tuple[ConstraintResult, ...]:
    """raw maps a constraint name to (value, limit); missing names were not computed."""
    results = []
    for constraint in CONSTRAINTS:
        value, limit = raw.get(constraint.name, (None, None))
        results.append(
            ConstraintResult(
                name=constraint.name,
                value=value,
                limit=limit,
                violation=normalized(value, limit, constraint.sense),
            )
        )
    return tuple(results)


def violations(result: EvalResult) -> np.ndarray:
    return np.array([item.violation for item in result.constraints])
