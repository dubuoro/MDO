"""L1 aerodynamics: verified against theory and the L0 estimators, not validated."""

import numpy as np
import pytest
from test_evaluate import REFERENCE, SETUP

from core.aerodynamics.aero_model import analyze
from core.aerodynamics.np_estimate import neutral_point
from core.aerodynamics.polar import lift_slope_per_rad
from core.geometry.parametric import geometry

DESIGN = REFERENCE.design
SHIFT = SETUP.data.stability.fuselage_np_shift
SHAPE = geometry(DESIGN)
AIR = {"speed_mps": 13.0, "rho_kgm3": 1.16, "temp_K": 300.0}
RESULT = analyze(DESIGN, fuselage_np_shift=SHIFT, **AIR)
NP_ERR_TOL = 0.06  # of the MAC; ASSUMPTIONS #37


def test_lift_slope_is_close_to_helmbold():
    assert (
        abs(RESULT.cl_alpha_per_rad / lift_slope_per_rad(SHAPE.aspect_ratio) - 1) < 0.10
    )


def test_polar_is_ordered_and_cambered_airfoil_lifts_at_zero_alpha():
    assert np.all(np.diff(RESULT.cl) > 0) and np.all(np.diff(RESULT.cd) > 0)
    assert RESULT.alpha_zero_lift_rad < 0  # Selig 1223 is highly cambered


def test_section_stall_gives_a_plausible_clmax_at_a_wing_station():
    assert 1.5 < RESULT.cl_max < 2.6
    assert abs(RESULT.stall_y_m) <= DESIGN.span_m / 2
    lift = RESULT.cl_alpha_per_rad * (
        RESULT.alpha_stall_rad - RESULT.alpha_zero_lift_rad
    )
    assert RESULT.cl_max <= lift  # the tail adds lift at the same angle


def test_neutral_point_agrees_with_l0_within_tolerance():
    for update in (
        {},
        {"htail_area_m2": 0.12, "tail_arm_m": 1.8},
        {"rect_fraction": 0.0},
    ):
        design = DESIGN.model_copy(update=update)
        l1 = analyze(design, fuselage_np_shift=SHIFT, **AIR).x_np_m
        l0 = neutral_point(design, SETUP.data.stability).x_m
        assert abs(l1 - l0) / geometry(design).mac_m < NP_ERR_TOL


def test_smaller_tail_moves_the_neutral_point_forward():
    small = DESIGN.model_copy(update={"htail_area_m2": 0.12})
    assert analyze(small, **AIR).x_np_m < analyze(DESIGN, **AIR).x_np_m


def test_tip_reynolds_follows_speed():
    slow = analyze(DESIGN, **{**AIR, "speed_mps": 6.5})
    assert abs(slow.min_tip_reynolds / RESULT.min_tip_reynolds - 0.5) < 1e-9


def test_monoplane_results_are_unchanged():
    # Captured before the biplane refactor (M2); the monoplane path must not move.
    assert RESULT.cl_alpha_per_rad == pytest.approx(4.131364756336516, rel=1e-9)
    assert RESULT.cl_max == pytest.approx(2.051190337248115, rel=1e-9)
    assert analyze(DESIGN, **AIR).x_np_m == pytest.approx(0.23653732084528736, rel=1e-9)
    assert RESULT.oswald_efficiency == pytest.approx(1.0167289460334916, rel=1e-9)
    assert RESULT.min_tip_reynolds == pytest.approx(285928.46487893345, rel=1e-9)
    assert RESULT.alpha_stall_rad == pytest.approx(0.3303698121655865, rel=1e-9)
    assert abs(RESULT.stall_y_m) == pytest.approx(0.013397, rel=1e-9)  # +-y strips tie
