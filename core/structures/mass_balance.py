"""Longitudinal CG of point masses and battery placement.

x is measured from the wing root leading edge, positive aft. Limits and equations:
docs/models/mass_balance.md.
"""

from collections.abc import Sequence

Part = tuple[float, float]  # (mass_kg, x_m)


def cg_x_m(parts: Sequence[Part]) -> float:
    return sum(m * x for m, x in parts) / sum(m for m, _ in parts)


def battery_x_m(
    others: Sequence[Part],
    battery_kg: float,
    x_cg_target_m: float,
    x_min_m: float,
    x_max_m: float,
) -> tuple[float, float]:
    """Battery position that puts the CG at the target, clamped to its window.

    Returns (x_m, shortfall_m): the shift the window could not provide, 0 when it fits.
    """
    total_kg = battery_kg + sum(m for m, _ in others)
    needed_m = (x_cg_target_m * total_kg - sum(m * x for m, x in others)) / battery_kg
    x_m = min(max(needed_m, x_min_m), x_max_m)
    return x_m, abs(needed_m - x_m)
