"""Linear flight modes from VLM stability derivatives and caller-supplied inertia.

Equations, assumptions and limits: docs/models/stability.md.
"""

import math
from dataclasses import dataclass

import aerosandbox as asb
import numpy as np

from core.aerodynamics.aero_model import (
    analyze,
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
_KEYS = "CL CD CLa CDa Cma CLq Cmq CYb Clb Cnb CYp Clp Cnp CYr Clr Cnr".split()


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
    return {
        "short_period": _mode("short_period", short),
        "phugoid": _mode("phugoid", phugoid),
    }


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
                xyz_le=[x_fin, 0.0, z],
                chord=fin_chord,
                airfoil=asb.Airfoil(TAIL_AIRFOIL),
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


@dataclass(frozen=True)
class Inertia:
    ixx_kgm2: float
    iyy_kgm2: float
    izz_kgm2: float
    ixz_kgm2: float = 0.0


@dataclass(frozen=True)
class Modes:
    longitudinal: dict[str, Mode]
    lateral: dict[str, Mode]
    cl_trim: float
    alpha_trim_rad: float


_G = 9.80665


def _longitudinal_matrix(d, *, cd, k, m, c, iyy, u) -> np.ndarray:
    """States (u, w, q, theta), level flight, CL_u = CD_u = Cm_u = 0, no Mw-dot."""
    a = k / (m * u)  # q S / (m U)
    xu, xw = -2 * cd * a, (d["CL"] - d["CDa"]) * a
    zu, zw = -2 * d["CL"] * a, -(d["CLa"] + cd) * a
    zq = -d["CLq"] * a * c / 2
    mw = d["Cma"] * k * c / (iyy * u)
    mq = d["Cmq"] * k * c**2 / (2 * iyy * u)
    return np.array(
        [
            [xu, xw, 0.0, -_G],
            [zu, zw, u + zq, 0.0],
            [0.0, mw, mq, 0.0],
            [0.0, 0.0, 1.0, 0.0],
        ]
    )


def _lateral_matrix(d, *, k, m, b, inertia: Inertia, u) -> np.ndarray:
    """States (v, p, r, phi), level flight; Ixz coupling by inverting the inertia."""
    a = k / (m * u)
    mom = np.array(  # rows: roll, yaw moment per (v, p, r)
        [
            [
                d["Clb"] * k * b / u,
                d["Clp"] * k * b**2 / (2 * u),
                d["Clr"] * k * b**2 / (2 * u),
            ],
            [
                d["Cnb"] * k * b / u,
                d["Cnp"] * k * b**2 / (2 * u),
                d["Cnr"] * k * b**2 / (2 * u),
            ],
        ]
    )
    inv = np.linalg.inv(
        [[inertia.ixx_kgm2, -inertia.ixz_kgm2], [-inertia.ixz_kgm2, inertia.izz_kgm2]]
    )
    rates = inv @ mom
    return np.array(
        [
            [d["CYb"] * a, d["CYp"] * a * b / 2, d["CYr"] * a * b / 2 - u, _G],
            [*rates[0], 0.0],
            [*rates[1], 0.0],
            [0.0, 1.0, 0.0, 0.0],
        ]
    )


def stability_modes(
    design: AircraftDesign,
    *,
    mass_kg: float,
    inertia: Inertia,
    speed_mps: float,
    rho_kgm3: float,
    temp_K: float,
    x_cg_m: float,
    fuselage_np_shift: float = 0.0,
) -> Modes:
    """Linear modes in level flight at `speed_mps`, trimmed at CL = W / (q S)."""
    if min(mass_kg, speed_mps, rho_kgm3, temp_K) <= 0:
        raise ValueError("mass, speed, density and temperature must be positive")
    if min(inertia.ixx_kgm2, inertia.iyy_kgm2, inertia.izz_kgm2) <= 0 or (
        inertia.ixz_kgm2**2 >= inertia.ixx_kgm2 * inertia.izz_kgm2
    ):
        raise ValueError("inertia must be positive definite")
    shape = geometry(design)
    k = 0.5 * rho_kgm3 * speed_mps**2 * shape.wing_area_m2  # q S
    cl_trim = mass_kg * _G / k
    polar = analyze(
        design,
        speed_mps=speed_mps,
        rho_kgm3=rho_kgm3,
        temp_K=temp_K,
        fuselage_np_shift=fuselage_np_shift,
    )
    if not polar.cl[0] <= cl_trim <= polar.cl[-1]:
        raise AeroFailure(f"trim CL {cl_trim:.3g} outside the polar")
    alpha = float(np.interp(cl_trim, polar.cl, polar.alpha_rad))
    d = derivatives(design, x_cg_m=x_cg_m, alpha_rad=alpha)
    d["CL"] = cl_trim  # trim lift of the whole aircraft; the VLM CL is untrimmed
    cd = float(np.interp(cl_trim, polar.cl, polar.cd))
    longitudinal = _longitudinal_matrix(
        d, cd=cd, k=k, m=mass_kg, c=shape.mac_m, iyy=inertia.iyy_kgm2, u=speed_mps
    )
    lateral = _lateral_matrix(
        d, k=k, m=mass_kg, b=design.span_m, inertia=inertia, u=speed_mps
    )
    return Modes(
        longitudinal_modes(longitudinal), lateral_modes(lateral), cl_trim, alpha
    )
