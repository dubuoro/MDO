"""Tricycle gear checks in the side and front views (Raymer definitions).

Positions follow core/structures/mass_balance.py. Equations and limits:
docs/models/landing_gear.md.
"""

import math


def tip_back_rad(x_main_m: float, x_cg_m: float, cg_height_m: float) -> float:
    """Angle from the vertical through the main wheels to the CG, behind them."""
    return math.atan2(x_main_m - x_cg_m, cg_height_m)


def turnover_rad(
    x_nose_m: float,
    x_main_m: float,
    x_cg_m: float,
    track_m: float,
    cg_height_m: float,
) -> float:
    """Angle of the CG over the line joining the nose and a main wheel."""
    nose_arm_m, main_arm_m = x_cg_m - x_nose_m, x_main_m - x_cg_m
    side_m = nose_arm_m * math.sin(math.atan2(track_m / 2, nose_arm_m + main_arm_m))
    return math.atan2(cg_height_m, side_m)


def prop_clearance_m(axis_height_m: float, diameter_m: float) -> float:
    return axis_height_m - diameter_m / 2
