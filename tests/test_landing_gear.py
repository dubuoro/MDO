"""Hand calculations of the gear angles."""

import math

import pytest

from core.structures.landing_gear import prop_clearance_m, tip_back_rad, turnover_rad


def test_tip_back_of_a_right_triangle():
    assert tip_back_rad(0.3, 0.0, 0.3) == pytest.approx(math.pi / 4)


def test_cg_over_the_main_wheels_has_no_tip_back():
    assert tip_back_rad(0.2, 0.2, 0.3) == 0.0


def test_turnover_with_the_cg_midway_on_a_wide_track():
    # arms 1 and 1, half track 1: sin(atan(1/2)) = 1/sqrt(5); side = 1/sqrt(5)
    side = 1 / math.sqrt(5)
    assert turnover_rad(-1, 1, 0, 2, 0.5) == pytest.approx(math.atan2(0.5, side))


def test_a_narrower_track_turns_over_sooner():
    wide = turnover_rad(-0.5, 0.1, 0.0, 0.6, 0.3)
    narrow = turnover_rad(-0.5, 0.1, 0.0, 0.3, 0.3)
    assert narrow > wide


def test_prop_clearance():
    assert prop_clearance_m(0.4, 0.5588) == pytest.approx(0.4 - 0.2794)
