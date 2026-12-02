"""Linear flight modes from VLM stability derivatives and caller-supplied inertia.

Equations, assumptions and limits: docs/models/stability.md.
"""

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Mode:
    name: str
    eigenvalue: complex
    omega_n_radps: float
    zeta: float  # +-1 for a real root: stable / unstable
    time_to_double_s: float  # inf unless the root has a positive real part


def _mode(name: str, root: complex) -> Mode:
    omega = abs(root)
    if root.imag == 0:
        zeta = 1.0 if root.real < 0 else -1.0
    else:
        zeta = -root.real / omega
    double = math.log(2) / root.real if root.real > 0 else math.inf
    return Mode(name, complex(root), float(omega), float(zeta), float(double))


def _roots(matrix: np.ndarray) -> np.ndarray:
    matrix = np.asarray(matrix, dtype=float)
    if matrix.shape != (4, 4) or not np.all(np.isfinite(matrix)):
        raise ValueError("expected a finite 4x4 matrix")
    return np.linalg.eigvals(matrix)


def _pairs(roots: np.ndarray) -> tuple[list[complex], list[complex]]:
    """One root per complex pair (positive imaginary part), and the real roots."""
    complex_roots = [r for r in roots if abs(r.imag) > 1e-9 and r.imag > 0]
    real_roots = [r.real + 0j for r in roots if abs(r.imag) <= 1e-9]
    return complex_roots, real_roots


def longitudinal_modes(matrix: np.ndarray) -> dict[str, Mode]:
    complex_roots, real_roots = _pairs(_roots(matrix))
    if len(complex_roots) == 2:
        short, phugoid = sorted(complex_roots, key=abs, reverse=True)
    else:  # overdamped: two real roots per mode, report the one nearer zero
        real_roots.sort(key=abs, reverse=True)
        short, phugoid = real_roots[1], real_roots[-1]
        if len(complex_roots) == 1:  # one complex pair and two real roots
            short, phugoid = (
                (complex_roots[0], real_roots[-1])
                if abs(complex_roots[0]) > abs(real_roots[-1])
                else (real_roots[0], complex_roots[0])
            )
    return {"short_period": _mode("short_period", short), "phugoid": _mode("phugoid", phugoid)}


def lateral_modes(matrix: np.ndarray) -> dict[str, Mode]:
    complex_roots, real_roots = _pairs(_roots(matrix))
    if len(complex_roots) != 1 or len(real_roots) != 2:
        raise ValueError("lateral modes need one complex pair and two real roots")
    roll, spiral = sorted(real_roots, key=abs, reverse=True)
    return {
        "dutch_roll": _mode("dutch_roll", complex_roots[0]),
        "roll": _mode("roll", roll),
        "spiral": _mode("spiral", spiral),
    }
