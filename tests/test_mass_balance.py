"""Acceptance tests of the CG and battery placement (hand calculations)."""

import pytest

from core.structures.mass_balance import battery_x_m, cg_x_m


def test_cg_of_two_masses():
    assert cg_x_m([(1.0, 0.0), (3.0, 4.0)]) == pytest.approx(3.0)


def test_battery_reaches_the_target_cg():
    parts = [(2.0, 0.5), (1.0, 1.5)]
    x_bat, shortfall = battery_x_m(parts, 1.0, 0.8, 0.0, 1.0)
    assert shortfall == 0.0
    assert cg_x_m([*parts, (1.0, x_bat)]) == pytest.approx(0.8)


def test_battery_clamps_and_reports_the_missing_shift():
    # The target needs x = -1.0 but the window starts at 0.0.
    x_bat, shortfall = battery_x_m([(3.0, 2.0)], 1.0, 1.25, 0.0, 1.0)
    assert x_bat == 0.0
    assert shortfall == pytest.approx(1.0)


def test_battery_clamps_at_the_far_end():
    x_bat, shortfall = battery_x_m([(1.0, 0.0)], 1.0, 3.0, 0.0, 1.0)
    assert x_bat == 1.0
    assert shortfall == pytest.approx(5.0)  # needs x = 6 for CG 3


# --- evaluate ---------------------------------------------------------------

import dataclasses
from pathlib import Path

from test_evaluate import REFERENCE, REGULATION, by_name

from core.aerodynamics.np_estimate import neutral_point, static_margin
from core.evaluate import evaluate, make_setup
from core.geometry.parametric import geometry

DATA = Path(__file__).parents[1] / "data"
SETUP = make_setup(
    REFERENCE,
    REGULATION,
    catalog_dir=DATA / "catalog",
    reference_path=DATA / "reference_dummy" / "aircraft.toml",
)


def run(setup=SETUP):
    return evaluate(REFERENCE.design, SETUP.reference.scenarios, "L0", setup=setup)


def margins(result, setup=SETUP):
    x_np = neutral_point(REFERENCE.design, REFERENCE.stability).x_m
    mac = geometry(REFERENCE.design).mac_m
    return {
        p.load_case: static_margin(x_np, p.cg_m[0], mac)
        for p in result.resolved.mass_properties
    }


def test_full_case_meets_the_target_margin_and_all_cases_are_reported():
    result = run()
    margin = margins(result)
    assert margin["full"] == pytest.approx(SETUP.target_static_margin)
    assert set(margin) == {"full", "partial", "empty"}
    assert by_name(result)["battery_fit"].violation <= 0
    assert by_name(result)["cg_envelope"].violation <= 0
    assert result.resolved.x_bat_m is not None


def test_a_window_that_cannot_reach_the_target_fails_battery_fit():
    layout = REFERENCE.layout.model_copy(
        update={"battery_x_min_m": 0.10, "battery_x_max_m": 0.15}
    )
    setup = dataclasses.replace(
        SETUP, data=REFERENCE.model_copy(update={"layout": layout})
    )
    assert by_name(run(setup))["battery_fit"].violation > 0


def test_without_a_layout_the_cg_stays_imposed():
    setup = dataclasses.replace(
        SETUP, data=REFERENCE.model_copy(update={"layout": None})
    )
    result = run(setup)
    assert result.resolved.x_bat_m is None
    assert by_name(result)["battery_fit"].violation <= 0


def test_reference_gear_passes_and_a_forward_main_gear_fails_tip_back():
    result = run()
    assert all(by_name(result)[n].violation <= 0 for n in ("tip_back", "turnover"))
    layout = REFERENCE.layout.model_copy(update={"gear_x_m": 0.0})
    setup = dataclasses.replace(
        SETUP, data=REFERENCE.model_copy(update={"layout": layout})
    )
    assert by_name(run(setup))["tip_back"].violation > 0


def test_a_narrow_track_fails_turnover_and_a_low_prop_fails_clearance():
    narrow = REFERENCE.layout.model_copy(update={"gear_track_m": 0.1})
    setup = dataclasses.replace(
        SETUP, data=REFERENCE.model_copy(update={"layout": narrow})
    )
    assert by_name(run(setup))["turnover"].violation > 0
    low = REFERENCE.layout.model_copy(update={"prop_axis_height_m": 0.2})
    setup = dataclasses.replace(
        SETUP, data=REFERENCE.model_copy(update={"layout": low})
    )
    design = REFERENCE.design.model_copy(
        update={
            "motor": SETUP.reference.motor,
            "propeller": SETUP.reference.propeller,
            "battery": SETUP.reference.battery,
        }
    )
    result = evaluate(design, SETUP.reference.scenarios, "L0", setup=setup)
    assert by_name(result)["prop_clearance"].violation > 0
