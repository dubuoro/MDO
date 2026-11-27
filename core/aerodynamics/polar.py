"""L0 lift slope and parabolic polar. Sources and limits: docs/models/aerodynamics_l0.md."""

import numpy as np


def lift_slope_per_rad(aspect_ratio):
    """Helmbold, unswept wing of any aspect ratio, thin-airfoil section slope 2 pi."""
    return 2 * np.pi * aspect_ratio / (np.sqrt(aspect_ratio**2 + 4) + 2)


def oswald_efficiency(aspect_ratio):
    """Raymer, straight wing of moderate aspect ratio."""
    return 1.78 * (1 - 0.045 * aspect_ratio**0.68) - 0.64


def drag_coefficient(cl, cd0, aspect_ratio):
    return cd0 + cl**2 / (np.pi * oswald_efficiency(aspect_ratio) * aspect_ratio)
