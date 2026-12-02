"""Solver consistency (M2): the L1 VLM model against AeroBuildup on the reference
monoplane. Measured gaps are far above a swap-in tolerance, so the VLM stays the
single solver (D037, ASSUMPTIONS #40). The bounds below pin today's gap, not a goal."""

import math

import aerosandbox as asb
import numpy as np
from test_evaluate import REFERENCE

from core.aerodynamics.aero_model import _airplane, analyze
from core.geometry.parametric import geometry

DESIGN = REFERENCE.design
SHAPE = geometry(DESIGN)
VLM = analyze(DESIGN, speed_mps=13.0, rho_kgm3=1.16, temp_K=300.0)
ALPHAS_DEG = np.arange(-2.0, 11.0, 2.0)


def _aerobuildup() -> tuple[float, float, float]:
    """(CL_alpha per rad, zero-lift alpha in rad, neutral point x in m)."""
    airplane, _ = _airplane(
        DESIGN, SHAPE.mac_m, SHAPE.wing_area_m2, DESIGN.root_chord_m / 4
    )
    cl, cm = [], []
    for alpha in ALPHAS_DEG:
        op = asb.OperatingPoint(velocity=13.0, alpha=alpha)
        out = asb.AeroBuildup(airplane, op).run()
        cl.append(float(np.ravel(out["CL"])[0]))
        cm.append(float(np.ravel(out["Cm"])[0]))
    alphas = np.radians(ALPHAS_DEG)
    slope, zero = np.polyfit(alphas, cl, 1)
    cm_slope = np.polyfit(alphas, cm, 1)[0]
    return (
        slope,
        -zero / slope,
        DESIGN.root_chord_m / 4 - cm_slope / slope * SHAPE.mac_m,
    )


def test_aerobuildup_agrees_with_the_vlm_in_sign_and_order_of_magnitude():
    slope, alpha_zero, x_np = _aerobuildup()
    assert abs(slope / VLM.cl_alpha_per_rad - 1) < 0.25  # measured 0.18
    assert abs(alpha_zero - VLM.alpha_zero_lift_rad) < math.radians(
        4.0
    )  # measured 3.3 deg
    assert alpha_zero < 0 and VLM.alpha_zero_lift_rad < 0  # cambered airfoil in both
    assert abs(x_np - VLM.x_np_m) < 0.30 * SHAPE.mac_m  # measured 0.27
