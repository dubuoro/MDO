"""The L0 cascade: stage cuts, normalized constraints and finite objectives."""

import math
import tomllib
from pathlib import Path

import numpy as np
import pytest

from core.aircraft_data import load_aircraft_data
from core.catalog import load_catalog, load_reference
from core.evaluate import evaluate, make_setup
from core.optimization.constraints import (
    CONSTRAINTS,
    G_CLIP,
    normalized,
    violations,
)
from core.optimization.design_space import f_cut, objectives
from core.schemas import Regulation, ScenarioSet

DATA = Path(__file__).parents[1] / "data"
with (DATA / "regulations" / "2027.toml").open("rb") as file:
    REGULATION = Regulation.model_validate(tomllib.load(file))
REFERENCE = load_aircraft_data(DATA / "reference_dummy" / "model.toml")
SCENARIOS = load_reference(
    DATA / "reference_dummy" / "aircraft.toml", load_catalog(DATA / "catalog")
).scenarios
SETUP = make_setup(REFERENCE, REGULATION)
NAMES = [constraint.name for constraint in CONSTRAINTS]


def design(**changes):
    return type(REFERENCE.design).model_validate(
        {**REFERENCE.design.model_dump(), **changes}
    )


def run(setup=SETUP, scenarios=SCENARIOS, **changes):
    return evaluate(design(**changes), scenarios, "L0", setup=setup)


def by_name(result):
    return {item.name: item for item in result.constraints}


def distances(result):
    return {
        item.scenario: dict(item.outputs)["takeoff_distance_m"]
        for item in result.per_scenario
    }


def test_design_is_not_changed():
    candidate = design()
    before = hash(candidate), candidate.model_dump()
    evaluate(candidate, SCENARIOS, "L0", setup=SETUP)
    assert (hash(candidate), candidate.model_dump()) == before


def test_levels_above_l1_do_not_exist_yet():
    with pytest.raises(NotImplementedError, match="L2"):
        evaluate(design(), SCENARIOS, "L2", setup=SETUP)


def test_payload_output_fills_the_runway_with_the_margin():
    result = run()
    assert result.cut_stage is None
    assert result.fidelity_level == "L0"
    resolved = result.resolved
    assert resolved.mtow_kg == pytest.approx(
        resolved.empty_mass_kg + resolved.payload_kg
    )
    assert resolved.empty_mass_kg == pytest.approx(
        SETUP.mass_model.empty_mass_kg(design(), resolved.mtow_kg)
    )
    takeoff = by_name(result)["takeoff"]
    assert takeoff.limit == pytest.approx(55.0 * 0.95)
    assert takeoff.value == pytest.approx(takeoff.limit, abs=0.01)
    assert takeoff.violation <= 0
    # The hot scenario is the critical one.
    assert max(distances(result), key=distances(result).get) == "hot_humid"
    assert takeoff.value == pytest.approx(distances(result)["hot_humid"])


def test_centre_of_gravity_is_imposed_at_the_target_static_margin():
    resolved = run().resolved
    assert resolved.x_bat_m is None
    (full,) = resolved.mass_properties
    x_np = SETUP_NEUTRAL_POINT()
    assert full.cg_m[0] == pytest.approx(x_np - 0.09 * resolved.cref_m)


def SETUP_NEUTRAL_POINT():
    from core.aerodynamics.np_estimate import neutral_point

    return neutral_point(design(), REFERENCE.stability).x_m


def test_given_payload_is_checked_against_the_runway():
    output = run().resolved.payload_kg
    light = run(payload_kg=output - 0.5)
    heavy = run(payload_kg=output + 0.5)
    assert light.cut_stage is None and light.resolved.payload_kg == output - 0.5
    assert heavy.cut_stage == "1"
    assert by_name(heavy)["takeoff"].violation > 0


def test_margin_and_headwind_move_the_payload():
    base = run().resolved.payload_kg
    wide = run(setup=make_setup(REFERENCE, REGULATION, takeoff_margin=0.0))
    assert wide.resolved.payload_kg > base
    windy = ScenarioSet(
        scenarios=[
            s.model_copy(update={"headwind_mps": 3.0}) for s in SCENARIOS.scenarios
        ]
    )
    assert run(scenarios=windy).resolved.payload_kg > base
    weak = run(setup=make_setup(REFERENCE, REGULATION, thrust_factor=0.9))
    assert weak.resolved.payload_kg < base


@pytest.mark.parametrize(
    "change, name",
    [
        ({"span_m": 4.5}, "span"),
        ({"vtail_area_m2": 0.05}, "vtail_volume"),
        ({"htail_area_m2": 0.08}, "htail_volume"),
    ],
)
def test_stage_0_cut_leaves_later_constraints_at_the_sentinel(change, name):
    result = run(**change)
    assert result.cut_stage == "0"
    assert result.resolved is None and result.per_scenario == ()
    items = by_name(result)
    assert items[name].violation > 0
    for constraint in CONSTRAINTS:
        item = items[constraint.name]
        if constraint.stage != "0":
            assert item.value is None and item.violation == G_CLIP


@pytest.mark.parametrize(
    "change, name",
    [
        ({"payload_kg": 200.0}, "takeoff"),  # cannot take off at all
        ({"payload_kg": 2.0}, "payload"),
        ({"payload_kg": 18.0}, "mtow"),
        ({"root_chord_m": 0.001}, "mass_convergence"),
    ],
)
def test_stage_1_failures_stay_finite(change, name):
    result = run(**change)
    assert result.cut_stage == "1"
    assert by_name(result)[name].violation > 0
    assert all(math.isfinite(v) for v in violations(result))


def test_vector_has_one_entry_per_constraint_in_registry_order():
    for result in (run(), run(span_m=4.5), run(payload_kg=200.0)):
        assert [item.name for item in result.constraints] == NAMES
        assert len(violations(result)) == len(CONSTRAINTS)


def test_normalization_and_clipping():
    assert normalized(60.0, 50.0, "upper") == pytest.approx(0.2)
    assert normalized(40.0, 50.0, "upper") == pytest.approx(-0.2)
    assert normalized(0.05, 0.07, "lower") == pytest.approx(2 / 7)
    assert normalized(1e9, 50.0, "upper") == G_CLIP
    assert normalized(None, 50.0, "upper") == G_CLIP


def total_violation(result):
    return sum(max(v, 0.0) for v in violations(result))


def test_passing_a_stage_always_ranks_better_than_failing_it():
    later = sum(c.stage != "0" for c in CONSTRAINTS)
    barely_failing = run(span_m=4.0001)
    worst_that_passes = run(payload_kg=200.0, root_chord_m=0.001)
    assert barely_failing.cut_stage == "0" and worst_that_passes.cut_stage == "1"
    assert total_violation(worst_that_passes) <= G_CLIP * later
    assert total_violation(barely_failing) > G_CLIP * later


def test_typical_violations_are_of_order_one():
    rng = np.random.default_rng(0)
    seen = []
    for _ in range(300):
        result = run(
            span_m=rng.uniform(1.6, 4.5),
            root_chord_m=rng.uniform(0.3, 0.7),
            tip_chord_m=rng.uniform(0.2, 0.5),
            htail_area_m2=rng.uniform(0.08, 0.4),
            vtail_area_m2=rng.uniform(0.04, 0.2),
            tail_arm_m=rng.uniform(0.8, 1.8),
            payload_kg=rng.uniform(1.0, 18.0),
        )
        seen += [
            item.violation
            for item in result.constraints
            if item.value is not None and item.violation > 0
        ]
    assert len(seen) > 100
    assert 0.01 < np.median(seen) <= G_CLIP
    assert np.quantile(seen, 0.95) < G_CLIP


@pytest.mark.parametrize(
    "changes, size",
    [({}, 2), ({"payload_kg": 5.5}, 3)],
    ids=["payload output", "payload given"],
)
def test_objectives_are_finite_and_cut_candidates_get_the_worst(changes, size):
    good = run(**changes)
    values = objectives(design(**changes), good, SETUP)
    assert len(values) == size and all(math.isfinite(v) for v in values)
    assert values[0] < 0  # minimizes minus the flight points
    assert values[1] == good.resolved.empty_mass_kg
    cut = objectives(design(span_m=4.5, **changes), run(span_m=4.5, **changes), SETUP)
    assert cut == f_cut(design(**changes), SETUP)
    assert all(worst >= value for worst, value in zip(cut, values, strict=True))


def test_results_carry_versions_and_warnings():
    result = run()
    assert all(result.versions.model_dump().values())
    assert "uncalibrated" in result.warnings
    assert "provisional regulation" in result.warnings
    other = make_setup(REFERENCE, REGULATION.model_copy(update={"edition": 2028}))
    assert other.versions.regulation != SETUP.versions.regulation
    assert other.versions.aircraft_data == SETUP.versions.aircraft_data


def test_the_flown_tails_are_the_smallest_accepted():
    team = load_aircraft_data(DATA / "history" / "2026.toml")
    setup = make_setup(team, REGULATION)
    smaller = type(team.design).model_validate(
        {**team.design.model_dump(), "htail_area_m2": 0.26}
    )
    assert evaluate(team.design, SCENARIOS, "L0", setup=setup).cut_stage is None
    assert evaluate(smaller, SCENARIOS, "L0", setup=setup).cut_stage == "0"


def test_team_aircraft_reproduces_the_take_off_numbers():
    team = load_aircraft_data(DATA / "history" / "2026.toml")
    result = evaluate(team.design, SCENARIOS, "L0", setup=make_setup(team, REGULATION))
    # 34 C with a 5 % runway margin: about 12.27 kg (docs/models/takeoff.md case).
    assert result.resolved.mtow_kg == pytest.approx(12.27, abs=0.05)
    assert any("open items" in warning for warning in result.warnings)
