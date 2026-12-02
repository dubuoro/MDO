"""Priors on the take-off model and the common sample sets that propagate them.

Every half-width is TODO_CONFIRMAR (ASSUMPTIONS #34): provisional, uniform, no source.
"""

from dataclasses import dataclass

import numpy as np
from scipy.stats import qmc

N_LOOP = 64  # reduced set; ASSUMPTIONS #14
N_FULL = 1024  # ASSUMPTIONS #35
QUANTILE = 0.90  # in-loop quantile; ASSUMPTIONS #14
BALLAST_QUANTILE = 0.95  # ballast table margin policy; ASSUMPTIONS #35


@dataclass(frozen=True)
class Priors:
    """Half-width of a uniform multiplier around 1, per uncertain quantity."""

    clmax: float = 0.10
    cd0: float = 0.15
    thrust: float = 0.10
    friction: float = 0.25
    mass: float = 0.03
    wind: float = 0.50  # full set only: reduced loop ignores the wind


def samples(n: int, seed: int, *, full: bool, priors: Priors = Priors()) -> np.ndarray:
    """(n, 5) multipliers [clmax, cd0, thrust, friction, mass]; (n, 6) with wind if
    `full`. Scrambled Sobol: the same seed gives the same set for every candidate."""
    half = np.array(
        [priors.clmax, priors.cd0, priors.thrust, priors.friction, priors.mass]
        + ([priors.wind] if full else [])
    )
    unit = qmc.Sobol(len(half), scramble=True, seed=seed).random(n)
    return 1 + half * (2 * unit - 1)
