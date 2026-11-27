"""L0 polar and analytical neutral point: hand calculations and the 2026 reports."""

import math
from pathlib import Path

import pytest

from core.aerodynamics.np_estimate import (
    cg_for_static_margin_m,
    neutral_point,
    static_margin,
)
from core.aerodynamics.polar import (
    drag_coefficient,
    lift_slope_per_rad,
    oswald_efficiency,
)
from core.aircraft_data import load_aircraft_data
from core.geometry.parametric import geometry

DATA = Path(__file__).parents[1] / "data"
REFERENCE = load_aircraft_data(DATA / "reference_dummy" / "model.toml")
TEAM = load_aircraft_data(DATA / "history" / "2026.toml")


def design(**changes):
    return type(REFERENCE.design).model_validate(
        {**REFERENCE.design.model_dump(), **changes}
    )


def point(**changes):
    return neutral_point(design(**changes), REFERENCE.stability)


def test_lift_slope_tends_to_thin_airfoil_theory():
    assert lift_slope_per_rad(1e6) == pytest.approx(2 * math.pi, rel=1e-5)
    assert lift_slope_per_rad(4.3956) == pytest.approx(4.04418, abs=1e-4)


def test_lift_slope_against_the_2026_wind_tunnel_wing():
    # Tunnel, 1:3.4375 model: 4.022 per radian.
    aspect_ratio = geometry(TEAM.design).aspect_ratio
    assert lift_slope_per_rad(aspect_ratio) == pytest.approx(4.022, rel=0.01)


def test_parabolic_polar():
    assert oswald_efficiency(4.4) == pytest.approx(0.920627, abs=1e-5)
    assert drag_coefficient(0.0, 0.05, 4.4) == pytest.approx(0.05)
    assert drag_coefficient(1.0, 0.05, 4.4) == pytest.approx(0.128580, abs=1e-5)


def test_neutral_point_by_hand():
    # V_H = 0.687351, a_t/a_w = 0.901609, 1 - de/da = 0.414277, fuselage 0.02.
    result = point()
    assert result.mac_fraction == pytest.approx(0.461063, abs=1e-5)
    # Root leading edge datum, quarter-chord line unswept.
    assert result.x_m == pytest.approx(0.222182, abs=1e-5)


def test_team_neutral_point_against_its_reports():
    # The stability report gives 0.43 (final) and 0.47 (preliminary).
    result = neutral_point(TEAM.design, TEAM.stability)
    assert result.mac_fraction == pytest.approx(0.449, abs=0.002)
    assert 0.43 <= result.mac_fraction <= 0.47


@pytest.mark.parametrize(
    "change", [{"htail_area_m2": 0.25}, {"tail_arm_m": 1.4}, {"htail_aspect_ratio": 5}]
)
def test_a_stronger_tail_moves_the_neutral_point_aft(change):
    assert point(**change).x_m > point().x_m


def test_static_margin_and_its_inverse():
    assert static_margin(0.30, 0.25, 0.5) == pytest.approx(0.10)
    assert static_margin(0.30, 0.35, 0.5) < 0
    cg_m = cg_for_static_margin_m(0.30, 0.12, 0.5)
    assert static_margin(0.30, cg_m, 0.5) == pytest.approx(0.12)
