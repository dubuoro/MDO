import pickle

import pytest
from pydantic import ValidationError

from core.schemas import (
    AircraftDesign,
    ConstraintResult,
    EvalResult,
    LoadCase,
    MassProperties,
    Regulation,
    ResolvedDesign,
    Scenario,
    ScenarioResult,
    ScenarioSet,
    Versions,
)


def hot():
    return Scenario(
        name="hot_humid", temp_K=307.15, rel_humidity=0.75, altitude_m=600.0
    )


def cold():
    return Scenario(
        name="cold_dense", temp_K=291.15, rel_humidity=0.5, altitude_m=600.0
    )


def design(**changes):
    return AircraftDesign.model_validate(
        {
            "topology": "mono_high",
            "span_m": 2.0,
            "root_chord_m": 0.5,
            "tip_chord_m": 0.35,
            "rect_fraction": 0.4,
            "wing_incidence_rad": 0.0,
            "htail_area_m2": 0.2,
            "htail_aspect_ratio": 3.5,
            "vtail_area_m2": 0.1,
            "tail_arm_m": 1.2,
            **changes,
        }
    )


LIMITS = {
    "span_max_m": 4.0,
    "power_max_W": 600.0,
    "mtow_max_kg": 20.0,
    "payload_min_kg": 5.0,
    "takeoff_distance_max_m": 55.0,
    "obstacle_height_m": 0.9,
}


def regulation():
    return Regulation(
        limits=LIMITS,
        edition=2027,
        status="provisional",
        scoring_ruleset="synthetic",
        scoring_params={"b": [1.0, 2.0], "a": 3.0},
    )


def eval_result():
    return EvalResult(
        fidelity_level="L0",
        versions=Versions(
            code="c",
            libraries="l",
            catalog="cat",
            regulation="r",
            scoring_ruleset="s",
            k_factors="k",
            aircraft_data="d",
        ),
        constraints=[
            ConstraintResult(name="takeoff", value=55.0, limit=50.0, violation=0.1)
        ],
        cut_stage=None,
        warnings=["uncalibrated"],
        resolved=ResolvedDesign(
            x_bat_m=0.2,
            payload_kg=10.0,
            mtow_kg=13.0,
            empty_mass_kg=3.0,
            cref_m=0.35,
            mass_properties=[
                MassProperties(
                    load_case="full",
                    cg_m=[0.4, 0.0, 0.0],
                    inertia_kgm2=[[1, 0, 0], [0, 2, 0], [0, 0, 3]],
                )
            ],
        ),
        per_scenario=[
            ScenarioResult(scenario="hot_humid", outputs={"takeoff_m": 55.0})
        ],
    )


def all_models():
    return [
        design(),
        ScenarioSet(scenarios=[hot(), cold()]),
        LoadCase(name="full", payload_kg=10.0, x_payload_m=0.4),
        regulation(),
        eval_result(),
    ]


@pytest.mark.parametrize("model", all_models(), ids=lambda m: type(m).__name__)
def test_fields_cannot_be_assigned_and_survive_pickle(model):
    restored = pickle.loads(pickle.dumps(model))
    assert restored == model
    assert hash(restored) == hash(model)
    field = next(iter(type(model).model_fields))
    for instance in (model, restored):
        with pytest.raises(ValidationError, match="frozen"):
            setattr(instance, field, getattr(instance, field))


def test_collections_become_tuples_at_every_depth():
    result = pickle.loads(pickle.dumps(eval_result()))
    properties = result.resolved.mass_properties
    for collection in (
        result.constraints,
        result.warnings,
        result.per_scenario,
        result.per_scenario[0].outputs,
        properties,
        properties[0].cg_m,
        properties[0].inertia_kgm2[0],
        regulation().scoring_params,
        dict(regulation().scoring_params)["b"],
    ):
        assert isinstance(collection, tuple)


def test_inertia_is_optional():
    assert MassProperties(load_case="full", cg_m=[0, 0, 0]).inertia_kgm2 is None


def test_named_values_do_not_depend_on_input_order():
    reordered = Regulation.model_validate(
        {**regulation().model_dump(), "scoring_params": {"a": 3.0, "b": [1.0, 2.0]}}
    )
    assert reordered == regulation()
    assert (
        Regulation.model_validate_json(regulation().model_dump_json()) == regulation()
    )


def test_repeated_names_are_rejected():
    with pytest.raises(ValidationError, match="unique"):
        ScenarioResult(scenario="hot_humid", outputs=[("a", 1.0), ("a", 2.0)])
    with pytest.raises(ValidationError, match="unique"):
        ScenarioSet(scenarios=[hot(), hot()])


def test_scenario_set_needs_two_operating_points():
    with pytest.raises(ValidationError):
        ScenarioSet(scenarios=[hot()])


def test_celsius_and_percent_are_converted_at_the_boundary():
    data = {"name": "a", "temp_degC": 34, "rel_humidity_pct": 75, "altitude_m": 600}
    original = dict(data)
    scenario = Scenario.model_validate(data)
    assert scenario.temp_K == pytest.approx(307.15)
    assert scenario.rel_humidity == pytest.approx(0.75)
    assert data == original


@pytest.mark.parametrize(
    "change",
    [
        {"temp_degC": 34},  # given together with temp_K
        {"rel_humidity_pct": 75},  # given together with rel_humidity
        {"temp_K": None, "temp_degC": "hot"},
        {"temp_K": -1.0},
        {"rel_humidity": 75.0},
        {"altitude_m": float("nan")},
        {"headwind_mps": float("inf")},
        {"unknown": 1},
    ],
)
def test_invalid_scenario_input_is_rejected(change):
    data = {**hot().model_dump(), **change}
    if data["temp_K"] is None:
        del data["temp_K"]
    with pytest.raises(ValidationError):
        Scenario.model_validate(data)


def test_model_copy_is_caught_by_model_validate():
    unchecked = hot().model_copy(update={"rel_humidity": 75.0})
    with pytest.raises(ValidationError):
        Scenario.model_validate(unchecked)
    with pytest.raises(ValidationError):
        ScenarioSet(scenarios=[unchecked, cold()])


def test_regulation_status_is_restricted():
    with pytest.raises(ValidationError):
        Regulation.model_validate({**regulation().model_dump(), "status": "final"})


def test_design_angles_are_converted_at_the_boundary():
    data = design().model_dump()
    del data["wing_incidence_rad"]
    converted = AircraftDesign.model_validate({**data, "wing_incidence_deg": 2.0})
    assert converted.wing_incidence_rad == pytest.approx(0.034906585)
    assert converted.payload_kg is None


@pytest.mark.parametrize(
    "change",
    [
        {"topology": "biplane"},  # variables arrive with its geometry (M2)
        {"span_m": 0.0},
        {"rect_fraction": 1.2},
        {"payload_kg": -1.0},
    ],
)
def test_invalid_design_is_rejected(change):
    with pytest.raises(ValidationError):
        design(**change)


def test_battery_position_is_optional_until_it_can_be_placed():
    data = eval_result().resolved.model_dump()
    del data["x_bat_m"]
    assert ResolvedDesign.model_validate(data).x_bat_m is None
