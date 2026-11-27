"""Acceptance tests of the L0 geometry (hand calculations) and mass buildup."""

import math
from pathlib import Path

import pytest

from core.aircraft_data import load_aircraft_data
from core.geometry.parametric import geometry
from core.structures.weight_sizing import calibrate

DATA = Path(__file__).parents[1] / "data"
REFERENCE = load_aircraft_data(DATA / "reference_dummy" / "model.toml")
TEAM = load_aircraft_data(DATA / "history" / "2026.toml")
MODEL = calibrate(REFERENCE)


def design(**changes):
    return type(REFERENCE.design).model_validate(
        {**REFERENCE.design.model_dump(), **changes}
    )


def test_rectangular_wing():
    shape = geometry(design(span_m=2.0, root_chord_m=0.4, tip_chord_m=0.4))
    assert shape.wing_area_m2 == pytest.approx(0.8)
    assert shape.mac_m == pytest.approx(0.4)
    assert shape.aspect_ratio == pytest.approx(5.0)


def test_rectangular_then_tapered_wing():
    # b = 2, chords 0.50/0.35, rectangular to 40 % of the semi-span.
    shape = geometry(REFERENCE.design)
    assert shape.wing_area_m2 == pytest.approx(0.91)  # 2 (0.5*0.4 + 0.425*0.6)
    assert shape.mac_m == pytest.approx(0.419 / 0.91)
    assert shape.aspect_ratio == pytest.approx(4.0 / 0.91)
    assert shape.htail_volume == pytest.approx(0.24 * 1.2 / 0.419)
    assert shape.vtail_volume == pytest.approx(0.12 * 1.2 / (0.91 * 2.0))


def test_team_aircraft_geometry_against_its_reports():
    shape = geometry(TEAM.design)
    assert shape.wing_area_m2 == pytest.approx(1.1221, abs=1e-4)  # reports: 1.1
    assert shape.vtail_volume == pytest.approx(0.075, abs=5e-4)  # reports: 0.075
    assert shape.htail_volume == pytest.approx(0.649, abs=5e-3)  # reports: 0.647


@pytest.mark.parametrize("data", [REFERENCE, TEAM], ids=["reference", "team"])
def test_reproduces_the_aircraft_it_was_calibrated_on(data):
    model = calibrate(data)
    parts = model.components_kg(data.design, data.design_point.mtow_kg)
    structure = data.structure
    assert parts["wing_spar"] == pytest.approx(structure.wing_spar_kg)
    assert parts["wing_ribs"] == pytest.approx(structure.wing_ribs_kg)
    assert parts["tail_boom"] == pytest.approx(structure.tail_boom_kg)
    assert parts["tails"] == pytest.approx(structure.tails_kg)
    assert parts["landing_gear"] == pytest.approx(structure.landing_gear_kg)
    assert sum(parts.values()) == pytest.approx(data.design_point.empty_mass_kg)
    assert model.empty_mass_kg(data.design, data.design_point.mtow_kg) == (
        pytest.approx(data.design_point.empty_mass_kg)
    )


def test_unlisted_mass_closes_the_reference_empty_mass():
    assert calibrate(REFERENCE).other_kg == pytest.approx(3.6 - 1.65 - 1.57)
    assert calibrate(TEAM).other_kg == pytest.approx(3.761 - 1.914 - 1.278)


def test_spar_scales_with_load_span_squared_and_inverse_chord():
    base = MODEL.components_kg(design(), 12.0)["wing_spar"]
    assert MODEL.components_kg(design(), 18.0)["wing_spar"] == pytest.approx(1.5 * base)
    longer = MODEL.components_kg(design(span_m=2.4), 12.0)["wing_spar"]
    assert longer == pytest.approx(1.44 * base)
    deeper = MODEL.components_kg(design(root_chord_m=1.0), 12.0)["wing_spar"]
    assert deeper == pytest.approx(0.5 * base)


@pytest.mark.parametrize(
    "change",
    [
        {"span_m": 2.2},
        {"root_chord_m": 0.55, "tip_chord_m": 0.40},
        {"htail_area_m2": 0.25},
        {"vtail_area_m2": 0.14},
        {"tail_arm_m": 1.4},
    ],
)
def test_mass_grows_with_size(change):
    mtow_kg = 12.0
    assert MODEL.empty_mass_kg(design(**change), mtow_kg) > MODEL.empty_mass_kg(
        design(), mtow_kg
    )


def test_mass_grows_with_take_off_mass():
    assert MODEL.empty_mass_kg(design(), 13.0) > MODEL.empty_mass_kg(design(), 12.0)


def test_empty_mass_for_a_payload_is_consistent():
    empty_kg = MODEL.empty_mass_for_payload_kg(design(span_m=3.0), 8.0)
    assert MODEL.empty_mass_kg(design(span_m=3.0), empty_kg + 8.0) == pytest.approx(
        empty_kg
    )


def test_mass_that_cannot_converge_is_infinite():
    assert MODEL.empty_mass_for_payload_kg(design(span_m=100.0), 8.0) == math.inf


def test_a_single_aircraft_leaves_the_model_uncalibrated():
    assert "uncalibrated" in MODEL.warnings


def test_listed_parts_heavier_than_the_empty_mass_are_rejected():
    point = REFERENCE.design_point.model_copy(update={"empty_mass_kg": 3.0})
    data = REFERENCE.model_copy(update={"design_point": point})
    with pytest.raises(ValueError, match="empty mass"):
        calibrate(data)
