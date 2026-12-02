"""Biplane in the L1 model: verified against limits and theorems, not validated."""

import math

import pytest
from pydantic import ValidationError
from test_evaluate import REFERENCE, SCENARIOS, SETUP

from core.evaluate import evaluate
from core.geometry.parametric import geometry
from core.schemas import AircraftDesign

MONO = REFERENCE.design
LOWER = {
    "lower_span_m": 1.6,
    "lower_chord_m": 0.35,
    "gap_m": 0.30,
    "stagger_m": 0.0,
    "decalage_rad": 0.0,
}


def biplane(**changes) -> AircraftDesign:
    return AircraftDesign.model_validate(
        {**MONO.model_dump(), "topology": "biplane", **LOWER, **changes}
    )


@pytest.mark.parametrize("missing", list(LOWER))
def test_biplane_needs_every_lower_wing_field(missing):
    data = {**MONO.model_dump(), "topology": "biplane", **LOWER, missing: None}
    with pytest.raises(ValidationError):
        AircraftDesign.model_validate(data)


def test_monoplane_rejects_lower_wing_fields():
    with pytest.raises(ValidationError):
        AircraftDesign.model_validate({**MONO.model_dump(), "gap_m": 0.3})


@pytest.mark.parametrize(
    "changes", [{"gap_m": 0.0}, {"lower_span_m": -1.0}, {"lower_chord_m": 0.0}]
)
def test_gap_span_and_chord_must_be_positive(changes):
    with pytest.raises(ValidationError):
        biplane(**changes)


def test_decalage_degrees_convert():
    data = {k: v for k, v in biplane().model_dump().items() if k != "decalage_rad"}
    design = AircraftDesign.model_validate({**data, "decalage_deg": 2.0})
    assert design.decalage_rad == pytest.approx(math.radians(2.0))


def test_biplane_geometry_sums_both_wings():
    upper, both = geometry(MONO), geometry(biplane())
    lower_area = LOWER["lower_span_m"] * LOWER["lower_chord_m"]
    assert both.wing_area_m2 == pytest.approx(upper.wing_area_m2 + lower_area)
    expected_mac = (upper.wing_area_m2 * upper.mac_m + lower_area * 0.35) / (
        upper.wing_area_m2 + lower_area
    )
    assert both.mac_m == pytest.approx(expected_mac)
    assert both.aspect_ratio == pytest.approx(MONO.span_m**2 / both.wing_area_m2)


def test_monoplane_geometry_is_unchanged():
    shape = geometry(MONO)
    assert shape.wing_area_m2 == pytest.approx(0.91, rel=1e-12)
    assert shape.mac_m == pytest.approx(0.46043956043956047, rel=1e-12)
    assert shape.aspect_ratio == pytest.approx(4.395604395604395, rel=1e-12)
    assert shape.htail_volume == pytest.approx(0.6873508353221955, rel=1e-12)
    assert shape.vtail_volume == pytest.approx(0.07912087912087912, rel=1e-12)


@pytest.mark.parametrize("fidelity", ["L0", "L1"])
def test_evaluate_refuses_a_biplane(fidelity):
    with pytest.raises(NotImplementedError, match="biplane"):
        evaluate(biplane(), SCENARIOS, fidelity, setup=SETUP)
