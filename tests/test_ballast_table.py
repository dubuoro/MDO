"""Ballast table: the largest payload of a built aircraft in each weather."""

import itertools

import pytest
from test_evaluate import REFERENCE, REGULATION, SCENARIOS, SETUP

from core.evaluate import evaluate, make_setup
from core.performance.takeoff import simulate_takeoff
from core.robustness.ballast_table import ballast_table, grid

DESIGN = REFERENCE.design
RESOLVED = evaluate(DESIGN, SCENARIOS, "L0", setup=SETUP).resolved
ROWS = ballast_table(DESIGN, RESOLVED, SETUP)
AXES = ("field_altitude_m", "temp_degC", "headwind_10m_mps")


def test_one_row_per_weather_with_the_margin_stated():
    assert len(ROWS) == len(grid()) == len({tuple(r[a] for a in AXES) for r in ROWS})
    assert all(row["runway_margin"] == 0.05 for row in ROWS)
    assert all(row["thrust_factor"] == 1.0 for row in ROWS)


@pytest.mark.parametrize(
    "axis, sign",
    [("field_altitude_m", -1), ("temp_degC", -1), ("headwind_10m_mps", 1)],
)
def test_payload_follows_the_weather(axis, sign):
    others = [name for name in AXES if name != axis]
    lines = {}
    for row in ROWS:
        lines.setdefault(tuple(row[name] for name in others), []).append(row)
    for line in lines.values():
        line.sort(key=lambda row: row[axis])
        payloads = [sign * row["max_payload_kg"] for row in line]
        assert all(a < b for a, b in itertools.pairwise(payloads))


def test_denser_air_means_lower_density_altitude():
    ordered = sorted(ROWS, key=lambda row: row["density_altitude_m"])
    densities = [row["air_density_kgm3"] for row in ordered]
    assert densities == sorted(densities, reverse=True)


def test_each_row_fills_the_runway_with_the_built_empty_mass():
    for row in ROWS:
        assert row["takes_off"]
        assert row["mtow_kg"] == pytest.approx(
            RESOLVED.empty_mass_kg + row["max_payload_kg"]
        )
        check = simulate_takeoff(
            DESIGN,
            REFERENCE,
            mass_kg=row["mtow_kg"],
            rho_kgm3=row["air_density_kgm3"],
            headwind_mps=row["headwind_at_wing_mps"],
            obstacle_height_m=REGULATION.limits.obstacle_height_m,
        )
        assert check.distance_m == pytest.approx(55.0 * 0.95, abs=0.01)
        assert row["takeoff_distance_m"] == check.distance_m
        assert row["above_structural_design"] == (row["mtow_kg"] > RESOLVED.mtow_kg)
        assert row["meets_minimum_payload"] == (row["max_payload_kg"] >= 5.0)
    assert {row["above_structural_design"] for row in ROWS} == {True, False}


def test_the_critical_scenario_reproduces_the_evaluated_payload():
    critical = next(s for s in SCENARIOS.scenarios if s.name == "hot_humid")
    (row,) = ballast_table(DESIGN, RESOLVED, SETUP, (critical,))
    assert row["max_payload_kg"] == pytest.approx(RESOLVED.payload_kg, abs=0.001)
    assert not row["above_structural_design"]


def test_an_aircraft_that_cannot_take_off_gets_no_payload():
    weak = make_setup(REFERENCE, REGULATION, thrust_factor=0.01)
    for row in ballast_table(DESIGN, RESOLVED, weak):
        assert not row["takes_off"]
        assert row["max_payload_kg"] == 0.0
        assert row["takeoff_distance_m"] is None
        assert not row["meets_minimum_payload"]
