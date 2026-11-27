"""The component catalog and the reference aircraft: smoke data, never validation."""

import shutil
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from core.catalog import Battery, Motor, Servo, load_catalog, load_reference

DATA = Path(__file__).parents[1] / "data"
CATALOG = load_catalog(DATA / "catalog")
SOURCE = {"kind": "team", "document": "list", "accessed": date(2026, 11, 26)}


def motor_data(**changes):
    data = {
        "id": "m",
        "brand": "b",
        "model": "x",
        "source": SOURCE,
        "kv_rpm_per_V": 250,
        "resistance_ohm": 0.037,
        "no_load_current_A": 0.69,
        "no_load_voltage_V": 10,
        "max_current_A": 65,
        "peak_current_A": 80,
        "peak_duration_s": 10,
        "max_power_W": 2700,
        "peak_power_W": 3000,
        "mass_g": 450,
        "max_cells": 12,
    }
    return {**data, **changes}


def test_catalog_holds_the_team_components():
    assert {motor.id for motor in CATALOG.motors} == {
        "tmotor-mn7005-kv230",
        "scorpion-sii-4035-250",
    }
    assert len(CATALOG.propellers) == 8
    assert sorted(battery.cells for battery in CATALOG.batteries) == [2, 4, 6]
    assert len(CATALOG.servos) == 9


def test_boundary_units_become_si():
    motor = Motor.model_validate(motor_data())
    assert motor.kv_radps_per_V == pytest.approx(26.17993878)
    assert motor.mass_kg == pytest.approx(0.450)
    prop = next(p for p in CATALOG.propellers if p.id == "apc-22x12e")
    assert (prop.diameter_m, prop.pitch_m) == pytest.approx((0.5588, 0.3048))
    servo = Servo.model_validate(
        {
            "id": "s",
            "brand": "b",
            "model": "x",
            "source": SOURCE,
            "mass_g": 55,
            "ratings": [
                {"voltage_V": 6, "stall_torque_kgf_cm": 10, "speed_s_per_60deg": 0.1}
            ],
        }
    )
    assert servo.ratings[0].stall_torque_Nm == pytest.approx(0.980665)
    assert servo.ratings[0].speed_radps == pytest.approx(10.47197551)
    battery = CATALOG.batteries[0]
    assert 0.1 < battery.capacity_Ah < 20


def test_every_item_is_either_sourced_or_synthetic():
    for group in (
        CATALOG.motors,
        CATALOG.propellers,
        CATALOG.batteries,
        CATALOG.servos,
    ):
        for item in group:
            assert (item.source is None) == item.synthetic, item.id
    assert all(battery.synthetic for battery in CATALOG.batteries)


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"source": None}, "source"),
        ({"synthetic": True}, "source"),
        ({"max_current_A": None}, "max_current_A"),
        ({"todo_confirmar": ["max_curent_A"]}, "todo_confirmar"),
        ({"resistance_ohm": -1}, "resistance_ohm"),
    ],
)
def test_untraceable_or_unflagged_values_are_rejected(changes, message):
    data = {k: v for k, v in motor_data(**changes).items() if v is not None}
    with pytest.raises(ValidationError, match=message):
        Motor.model_validate(data)


def test_a_flagged_missing_value_is_accepted():
    data = motor_data(todo_confirmar=["max_current_A"])
    del data["max_current_A"]
    assert Motor.model_validate(data).max_current_A is None


def test_batteries_follow_the_2026_rules():
    # R[7.5.1.1] and R[7.5.2.1-3] of the 2026 regulation.
    for battery in CATALOG.batteries:
        assert isinstance(battery, Battery)
        if battery.role == "propulsion":
            assert 4 <= battery.cells <= 6, battery.id
            assert battery.capacity_Ah >= 1.5 and battery.c_rating >= 20, battery.id
        else:
            assert battery.capacity_Ah >= 0.3, battery.id


def test_apc_propellers_point_to_the_unmodified_manufacturer_files():
    # load_catalog verifies existence and checksum.
    for prop in CATALOG.propellers:
        if prop.brand == "APC":
            assert prop.performance_file is not None
        else:
            assert "performance_file" in prop.todo_confirmar


def test_changed_performance_file_is_rejected(tmp_path):
    shutil.copytree(DATA / "catalog", tmp_path, dirs_exist_ok=True)
    target = tmp_path / "apc" / "PER3_22x12E.dat"
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError, match="PER3_22x12E"):
        load_catalog(tmp_path)


def test_duplicate_ids_are_rejected(tmp_path):
    shutil.copytree(DATA / "catalog", tmp_path, dirs_exist_ok=True)
    path = tmp_path / "motors.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text + "\n" + text, encoding="utf-8")
    with pytest.raises(ValidationError, match="unique"):
        load_catalog(tmp_path)


def test_reference_aircraft_loads_against_the_catalog():
    reference = load_reference(DATA / "reference_dummy" / "aircraft.toml", CATALOG)
    assert reference.synthetic
    assert reference.design.topology == "mono_high"
    assert [s.altitude_m for s in reference.scenarios.scenarios] == [600.0, 600.0]
    assert [case.name for case in reference.load_cases] == ["full", "partial", "empty"]


def test_reference_aircraft_with_unknown_component_is_rejected(tmp_path):
    path = tmp_path / "aircraft.toml"
    text = (DATA / "reference_dummy" / "aircraft.toml").read_text(encoding="utf-8")
    path.write_text(text.replace("scorpion-sii-4035-250", "nope"), encoding="utf-8")
    with pytest.raises(ValueError, match="nope"):
        load_reference(path, CATALOG)
