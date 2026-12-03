"""Optional catalog powertrain ids on the design."""

import pytest
from test_evaluate import REFERENCE, SCENARIOS, SETUP

from core.aerodynamics.aero_database import _key
from core.optimization.cache import cache_key

IDS = {
    "motor": "tmotor-mn7005-kv230",
    "propeller": "apc-22x12e",
    "battery": "generic-6s",
}


def design(**changes):
    return type(REFERENCE.design).model_validate(
        {**REFERENCE.design.model_dump(), **changes}
    )


def test_powertrain_ids_all_or_none():
    assert design().motor is None
    assert design(**IDS).battery == "generic-6s"
    for keep in ("motor", "propeller", "battery"):
        with pytest.raises(ValueError, match="needs motor, propeller and battery"):
            design(**{keep: IDS[keep]})
    with pytest.raises(ValueError):
        design(motor=IDS["motor"], propeller=IDS["propeller"])


def test_ids_change_the_evaluation_cache_key():
    a, b = design(**IDS), design(**IDS | {"battery": "other-6s"})
    assert cache_key(a, SCENARIOS, "L0", SETUP) != cache_key(b, SCENARIOS, "L0", SETUP)


def test_ids_do_not_change_the_aero_key():
    assert _key(design(**IDS)) == _key(design())
