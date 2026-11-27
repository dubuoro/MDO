"""Aircraft model parameters: a synthetic set and the 2026 team aircraft."""

import math
import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from core.aircraft_data import AircraftData, load_aircraft_data

DATA = Path(__file__).parents[1] / "data"
REFERENCE = DATA / "reference_dummy" / "model.toml"
TEAM = DATA / "history" / "2026.toml"
BLOCKS = (
    "design_origin",
    "thrust",
    "friction",
    "ground",
    "wing_lift",
    "drag",
    "stability",
    "structure",
    "equipment",
    "design_point",
)


def raw(path):
    with path.open("rb") as file:
        return tomllib.load(file)


def test_reference_model_is_entirely_synthetic():
    data = load_aircraft_data(REFERENCE)
    for name in BLOCKS:
        block = getattr(data, name)
        assert block.nature == "synthetic" and block.source is None, name
    assert data.telemetry is None and data.loaded_mass is None


def test_team_aircraft_is_sourced_and_matches_the_reports():
    data = load_aircraft_data(TEAM)
    for name in (*BLOCKS, "telemetry", "loaded_mass"):
        block = getattr(data, name)
        assert block.nature != "synthetic" and block.source.kind == "team", name
    assert data.design.span_m == 2.2
    assert data.design.rect_fraction * data.design.span_m / 2 == pytest.approx(0.385)
    assert data.design.wing_incidence_rad == pytest.approx(math.radians(0.5))
    thrust = data.thrust
    assert (thrust.c0_N, thrust.c1_N_per_mps, thrust.c2_N_per_mps2) == (
        41.079,
        -0.688,
        -0.0271,
    )
    structure = data.structure
    assert (
        structure.wing_spar_kg
        + structure.wing_ribs_kg
        + structure.tail_boom_kg
        + structure.tails_kg
        + structure.landing_gear_kg
    ) == pytest.approx(1.914)
    items = data.equipment.items
    assert sum(item.count * item.mass_kg for item in items) == pytest.approx(1.278)
    assert data.loaded_mass.nature == "estimated"
    point = data.design_point
    assert (point.empty_mass_kg, point.mtow_kg) == (3.761, 13.24)
    assert set(point.todo_confirmar) == {"empty_mass_kg", "mtow_kg"}


def test_team_open_items_stay_flagged():
    data = load_aircraft_data(TEAM)
    assert "reference_density_kgm3" in data.thrust.todo_confirmar
    assert "cd0" in data.drag.todo_confirmar
    assert "items" in data.equipment.todo_confirmar
    assert data.telemetry.mass_kg is None
    assert "mass_kg" in data.telemetry.todo_confirmar


@pytest.mark.parametrize(
    "block, change, message",
    [
        ("drag", {"nature": "measured"}, "source"),
        ("drag", {"cd0": -0.1}, "cd0"),
        ("drag", {"todo_confirmar": ["cd_zero"]}, "todo_confirmar"),
        (
            "thrust",
            {"reference_density_kgm3": None, "todo_confirmar": []},
            "reference_density_kgm3",
        ),
    ],
)
def test_untraceable_blocks_are_rejected(block, change, message):
    data = raw(REFERENCE)
    data[block] = {k: v for k, v in {**data[block], **change}.items() if v is not None}
    with pytest.raises(ValidationError, match=message):
        AircraftData.model_validate(data)
