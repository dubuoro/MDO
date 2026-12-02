"""Linear flight modes from VLM stability derivatives and caller-supplied inertia.

Equations, assumptions and limits: docs/models/stability.md.
"""

import math
from dataclasses import dataclass

import aerosandbox as asb
import numpy as np

from core.aerodynamics.aero_model import (
    _CHORD_PANELS,
    _SPAN_PANELS,
    TAIL_AIRFOIL,
    AeroFailure,
    _airplane,
)
from core.geometry.parametric import geometry
from core.schemas import AircraftDesign

# Provisional: the fin is not a design variable (ASSUMPTIONS #39). TODO_CONFIRM
VTAIL_ASPECT_RATIO = 2.0
_VLM_SPEED_MPS = 13.0  # inviscid: the derivatives do not depend on it
_KEYS = (
    "CL CD CLa CDa Cma CLq Cmq CYb Clb Cnb CYp Clp Cnp CYr Clr Cnr".split()
)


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


def derivatives(
    design: AircraftDesign, *, x_cg_m: float, alpha_rad: float
) -> dict[str, float]:
    """Dimensionless VLM derivatives at `alpha_rad`, moments about `x_cg_m`
    (x from the wing root leading edge, aft positive).

    Forces are in wind axes and moments in body axes (AeroSandbox); the small
    rotation by alpha between body and stability axes is neglected.
    """
    shape = geometry(design)
    airplane, _ = _airplane(design, shape.mac_m, shape.wing_area_m2, x_cg_m)
    fin_span = math.sqrt(VTAIL_ASPECT_RATIO * design.vtail_area_m2)
    fin_chord = design.vtail_area_m2 / fin_span
    x_fin = design.root_chord_m / 4 + design.tail_arm_m - fin_chord / 4
    fin = asb.Wing(
        name="fin",
        symmetric=False,
        xsecs=[
            asb.WingXSec(
                xyz_le=[x_fin, 0.0, z], chord=fin_chord, airfoil=asb.Airfoil(TAIL_AIRFOIL)
            )
            for z in (0.0, fin_span)
        ],
    )
    airplane.wings.append(fin)
    op = asb.OperatingPoint(velocity=_VLM_SPEED_MPS, alpha=math.degrees(alpha_rad))
    vlm = asb.VortexLatticeMethod(
        airplane,
        op,
        spanwise_resolution=_SPAN_PANELS,
        chordwise_resolution=_CHORD_PANELS,
    )
    result = vlm.run_with_stability_derivatives()
    out = {key: float(result[key]) for key in _KEYS}
    if not all(math.isfinite(v) for v in out.values()):
        raise AeroFailure("non-finite stability derivatives")
    return out
