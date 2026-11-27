import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from core.schemas import Regulation

REGULATIONS = Path(__file__).parents[1] / "data" / "regulations"


def load(path):
    with path.open("rb") as file:
        return Regulation.model_validate(tomllib.load(file))


@pytest.mark.parametrize(
    "path", sorted(REGULATIONS.glob("*.toml")), ids=lambda p: p.stem
)
def test_regulation_file_validates_and_matches_its_name(path):
    regulation = load(path)
    assert regulation.edition == int(path.stem)
    assert regulation.scoring_ruleset == f"sae_regular_{path.stem}"


def test_target_edition_is_flagged_as_provisional():
    regulation = load(REGULATIONS / "2027.toml")
    assert regulation.status == "provisional"
    assert "scoring_params" in regulation.todo_confirmar


@pytest.mark.parametrize(
    "change",
    [
        {"todo_confirmar": ["scoring_parms"]},  # not a field
        {"status": "confirmed"},  # still has open items
    ],
)
def test_inconsistent_open_items_are_rejected(change):
    data = load(REGULATIONS / "2027.toml").model_dump()
    with pytest.raises(ValidationError, match="todo_confirmar"):
        Regulation.model_validate({**data, **change})


def test_target_edition_limits_come_from_the_2026_regulation():
    regulation = load(REGULATIONS / "2027.toml")
    assert "limits" in regulation.todo_confirmar
    assert regulation.limits.model_dump() == {
        "span_max_m": 4.0,
        "power_max_W": 600.0,
        "mtow_max_kg": 20.0,
        "payload_min_kg": 5.0,
        "takeoff_distance_max_m": 55.0,
        "obstacle_height_m": 0.9,
    }
