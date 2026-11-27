"""Component catalog and reference aircraft, read from TOML.

Every item is traceable: it cites a source or is marked synthetic, and each missing or
unconfirmed value is listed in `todo_confirmar`.
"""

import hashlib
import math
import tomllib
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from core.schemas import (
    LoadCase,
    Model,
    Name,
    ScenarioSet,
    check_todo_names,
    convert_units,
    unique,
)

_KGF_CM_TO_NM = 0.0980665
_INCH_TO_M = 0.0254
_SIXTY_DEG_RAD = math.pi / 3
_GRAMS = ("mass_g", "mass_kg", lambda value: value / 1000)


class Source(Model):
    kind: Literal["manufacturer", "distributor", "retailer", "team"]
    document: Name
    url: str | None = None
    accessed: date


def check_traceable(model, synthetic: bool) -> None:
    """A source or synthetic data, never both; every missing value is flagged."""
    label = getattr(model, "id", type(model).__name__)
    if (model.source is None) != synthetic:
        raise ValueError(f"{label}: give a source or mark the data synthetic, not both")
    check_todo_names(model)
    unflagged = [
        name
        for name in type(model).model_fields
        if name != "source"
        and getattr(model, name) is None
        and name not in model.todo_confirmar
    ]
    if unflagged:
        raise ValueError(f"{label}: missing values not in todo_confirmar: {unflagged}")


class Item(Model):
    id: Name
    brand: Name
    model: Name
    source: Source | None = None
    synthetic: bool = False
    todo_confirmar: tuple[Name, ...] = ()

    @model_validator(mode="after")
    def _traceable(self):
        check_traceable(self, self.synthetic)
        return self


class Motor(Item):
    kv_radps_per_V: float = Field(gt=0)
    resistance_ohm: float = Field(gt=0)
    no_load_current_A: float = Field(ge=0)
    no_load_voltage_V: float = Field(gt=0)
    # Continuous limits; peak limits hold for peak_duration_s.
    max_current_A: float | None = Field(default=None, gt=0)
    max_power_W: float | None = Field(default=None, gt=0)
    peak_current_A: float | None = Field(default=None, gt=0)
    peak_power_W: float | None = Field(default=None, gt=0)
    peak_duration_s: float | None = Field(default=None, gt=0)
    mass_kg: float = Field(gt=0)
    max_cells: int | None = Field(default=None, gt=0)

    @model_validator(mode="before")
    @classmethod
    def _convert(cls, data):
        return convert_units(
            data,
            (
                (
                    "kv_rpm_per_V",
                    "kv_radps_per_V",
                    lambda value: value * math.pi / 30,
                ),
                _GRAMS,
            ),
        )


class Propeller(Item):
    diameter_m: float = Field(gt=0)
    pitch_m: float = Field(gt=0)
    # Relative to the catalog folder.
    performance_file: str | None = None
    performance_sha256: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _convert(cls, data):
        return convert_units(
            data,
            (
                ("diameter_in", "diameter_m", lambda value: value * _INCH_TO_M),
                ("pitch_in", "pitch_m", lambda value: value * _INCH_TO_M),
            ),
        )


class Battery(Item):
    role: Literal["propulsion", "control"]
    cells: int = Field(gt=0)
    capacity_Ah: float = Field(gt=0)
    c_rating: float = Field(gt=0)
    internal_resistance_ohm: float = Field(gt=0)
    mass_kg: float = Field(gt=0)

    @model_validator(mode="before")
    @classmethod
    def _convert(cls, data):
        return convert_units(
            data,
            (("capacity_mAh", "capacity_Ah", lambda value: value / 1000), _GRAMS),
        )


class ServoRating(Model):
    voltage_V: float = Field(gt=0)
    stall_torque_Nm: float = Field(gt=0)
    speed_radps: float = Field(gt=0)

    @model_validator(mode="before")
    @classmethod
    def _convert(cls, data):
        return convert_units(
            data,
            (
                (
                    "stall_torque_kgf_cm",
                    "stall_torque_Nm",
                    lambda value: value * _KGF_CM_TO_NM,
                ),
                (
                    "speed_s_per_60deg",
                    "speed_radps",
                    lambda value: _SIXTY_DEG_RAD / value,
                ),
            ),
        )


class Servo(Item):
    mass_kg: float = Field(gt=0)
    ratings: tuple[ServoRating, ...] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _convert(cls, data):
        return convert_units(data, (_GRAMS,))


class Catalog(Model):
    motors: tuple[Motor, ...]
    propellers: tuple[Propeller, ...]
    batteries: tuple[Battery, ...]
    servos: tuple[Servo, ...]

    @model_validator(mode="after")
    def _unique_ids(self):
        unique(
            [
                item.id
                for group in (
                    self.motors,
                    self.propellers,
                    self.batteries,
                    self.servos,
                )
                for item in group
            ]
        )
        return self


class ReferenceAircraft(Model):
    """Generic aircraft for smoke and regression tests, never validation."""

    synthetic: Literal[True]
    motor: Name
    propeller: Name
    battery: Name
    control_battery: Name
    servo: Name
    scenarios: ScenarioSet
    load_cases: tuple[LoadCase, ...] = Field(min_length=1)


def _read_toml(path: Path) -> dict:
    with path.open("rb") as file:
        return tomllib.load(file)


def load_catalog(folder: Path) -> Catalog:
    data = {}
    for name in Catalog.model_fields:
        data.update(_read_toml(folder / f"{name}.toml"))
    catalog = Catalog.model_validate(data)
    for prop in catalog.propellers:
        if prop.performance_file is None:
            continue
        content = (folder / prop.performance_file).read_bytes()
        if hashlib.sha256(content).hexdigest() != prop.performance_sha256:
            raise ValueError(f"checksum mismatch: {prop.performance_file}")
    return catalog


def load_reference(path: Path, catalog: Catalog) -> ReferenceAircraft:
    reference = ReferenceAircraft.model_validate(_read_toml(path))
    for wanted, group in (
        (reference.motor, catalog.motors),
        (reference.propeller, catalog.propellers),
        (reference.battery, catalog.batteries),
        (reference.control_battery, catalog.batteries),
        (reference.servo, catalog.servos),
    ):
        if wanted not in {item.id for item in group}:
            raise ValueError(f"{path.name}: {wanted!r} is not in the catalog")
    return reference
