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
    analyze,
)
from core.geometry.parametric import geometry
from core.schemas import AircraftDesign

# Provisional: the fin is not a design variable (ASSUMPTIONS #39). TODO_CONFIRM
VTAIL_ASPECT_RATIO = 2.0
_VLM_SPEED_MPS = 13.0  # inviscid: the derivatives do not depend on it
_KEYS = [
    "CL",
    "CD",
    "CLa",
    "CDa",
    "Cma",
    "CLq",
    "Cmq",
    "CYb",
    "Clb",
    "Cnb",
    "CYp",
    "Clp",
    "Cnp",
    "CYr",
    "Clr",
    "Cnr",
]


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
        zeta = float(np.sign(-root.real))  # 1 stable, 0 neutral, -1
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
    complex_roots = [r for r in roots if r.imag > 1e-9]
    real_roots = [r.real + 0j for r in roots if abs(r.imag) <= 1e-9]
    return complex_roots, real_roots


def longitudinal_modes(matrix: np.ndarray) -> dict[str, Mode]:
    complex_roots, real_roots = _pairs(_roots(matrix))
    if len(complex_roots) == 2:
        short, phugoid = sorted(complex_roots, key=abs, reverse=True)
    elif len(complex_roots) == 1:  # one pair and two real roots
        pair = complex_roots[0]
        other = max(real_roots, key=lambda r: r.real)  # never hide an unstable root
        short, phugoid = (pair, other) if abs(pair) > abs(other) else (other, pair)
    else:  # overdamped: report the root nearer zero of each pair of real roots
        real_roots.sort(key=abs, reverse=True)
        short, phugoid = real_roots[1], real_roots[-1]
    return {
        "short_period": _mode("short_period", short),
        "phugoid": _mode("phugoid", phugoid),
    }


def lateral_modes(matrix: np.ndarray) -> dict[str, Mode]:
    complex_roots, real_roots = _pairs(_roots(matrix))
    if complex_roots:  # Dutch roll is the fastest complex pair
        complex_roots.sort(key=abs, reverse=True)
        dutch, rest = complex_roots[0], complex_roots[1:] + real_roots
    else:  # overdamped: all real, Dutch roll is the second fastest
        real_roots.sort(key=abs, reverse=True)
        dutch = real_roots[1]
        rest = [real_roots[0], real_roots[3]]
    rest.sort(key=abs, reverse=True)
    return {
        "dutch_roll": _mode("dutch_roll", dutch),
        "roll": _mode("roll", rest[0]),
        "spiral": _mode("spiral", rest[-1]),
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
    """Linear modes in level flight at `speed_mps`, trimmed at CL = W / (q S).

    `inertia.ixz_kgm2` is the product of inertia in stability axes.
    """
    values = (mass_kg, speed_mps, rho_kgm3, temp_K, x_cg_m, fuselage_np_shift)
    if not all(map(math.isfinite, (*values, *vars(inertia).values()))):
        raise ValueError("inputs must be finite")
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
    d["Cma"] += (
        d["CLa"] * fuselage_np_shift
    )  # fuselage moves the NP forward (L1 convention)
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


# Spec limits, TODO_CONFIRM (ASSUMPTIONS #39); the module reports, it never judges.
MIN_SHORT_PERIOD_ZETA = 0.3
MIN_DUTCH_ROLL_ZETA = 0.1
MIN_SPIRAL_TIME_TO_DOUBLE_S = 12.0
# Demo only: radii of gyration over the span, not a mass model. TODO_CONFIRM
_DEMO_RADII = (0.25, 0.30, 0.40)
_DEMO_RHO_KGM3, _DEMO_TEMP_K, _DEMO_STATIC_MARGIN = 1.16, 300.0, 0.10


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys
    from pathlib import Path

    from core.aircraft_data import load_aircraft_data

    parser = argparse.ArgumentParser(description="Linear flight modes of a design")
    parser.add_argument(
        "--data",
        type=Path,
        default=Path(__file__).resolve().parents[2]
        / "data"
        / "reference_dummy"
        / "model.toml",
    )
    parser.add_argument("--mass-kg", type=float, default=8.0)
    parser.add_argument("--speed-mps", type=float, default=13.0)
    args = parser.parse_args(argv)
    design = load_aircraft_data(args.data).design
    shape = geometry(design)
    x_np = analyze(
        design, speed_mps=13.0, rho_kgm3=_DEMO_RHO_KGM3, temp_K=_DEMO_TEMP_K
    ).x_np_m
    rx, ry, rz = (r * design.span_m for r in _DEMO_RADII)
    inertia = Inertia(args.mass_kg * rx**2, args.mass_kg * ry**2, args.mass_kg * rz**2)
    try:
        modes = stability_modes(
            design,
            mass_kg=args.mass_kg,
            inertia=inertia,
            speed_mps=args.speed_mps,
            rho_kgm3=_DEMO_RHO_KGM3,
            temp_K=_DEMO_TEMP_K,
            x_cg_m=x_np - _DEMO_STATIC_MARGIN * shape.mac_m,
        )
    except (ValueError, AeroFailure) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(
        f"CL trim {modes.cl_trim:.3f}, alpha trim {np.degrees(modes.alpha_trim_rad):.2f} deg"
    )
    print(f"{'mode':<13}{'eigenvalue':>22}{'omega_n':>10}{'zeta':>8}{'t_double':>10}")
    for mode in (*modes.longitudinal.values(), *modes.lateral.values()):
        print(
            f"{mode.name:<13}{mode.eigenvalue:>22.4f}{mode.omega_n_radps:>10.3f}"
            f"{mode.zeta:>8.3f}{mode.time_to_double_s:>10.2f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
