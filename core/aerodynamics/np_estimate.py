"""Fast neutral point, analytical backend: monoplane with a conventional tail only.

x is measured from the wing root leading edge, positive aft.
Equations and limits: docs/models/aerodynamics_l0.md.
"""

import math
from dataclasses import dataclass

from core.aerodynamics.polar import lift_slope_per_rad
from core.aircraft_data import Stability
from core.geometry.parametric import geometry
from core.schemas import AircraftDesign


@dataclass(frozen=True)
class NeutralPoint:
    x_m: float
    mac_fraction: float  # from the leading edge of the mean aerodynamic chord


def neutral_point(design: AircraftDesign, stability: Stability) -> NeutralPoint:
    if design.topology != "mono_high":
        raise NotImplementedError("the analytical neutral point is a monoplane model")
    shape = geometry(design)
    wing_slope = lift_slope_per_rad(shape.aspect_ratio)
    tail_slope = lift_slope_per_rad(design.htail_aspect_ratio)
    downwash = 2 * wing_slope / (math.pi * shape.aspect_ratio)  # d(epsilon)/d(alpha)
    shift = (
        stability.tail_efficiency
        * shape.htail_volume
        * (tail_slope / wing_slope)
        * (1 - downwash)
        - stability.fuselage_np_shift
    )
    # Unswept quarter-chord line: every section has its aerodynamic centre at c_r / 4.
    x_ac_m = design.root_chord_m / 4
    return NeutralPoint(
        x_m=float(x_ac_m + shift * shape.mac_m), mac_fraction=float(0.25 + shift)
    )


def static_margin(x_np_m: float, x_cg_m: float, mac_m: float) -> float:
    """Positive when the centre of gravity is ahead of the neutral point."""
    return (x_np_m - x_cg_m) / mac_m


def cg_for_static_margin_m(x_np_m: float, margin: float, mac_m: float) -> float:
    return x_np_m - margin * mac_m
