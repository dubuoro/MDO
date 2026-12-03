"""Stable data contract: frozen, SI, finite values only.

Collections are tuples, so they stay read-only through pickling with no extra hook.
"""

import math
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
)

FidelityLevel = Literal["L0", "L1", "L2", "L3"]
Stage = Literal["0", "1", "2a", "2b", "3", "4", "5"]
Name = Annotated[str, Field(min_length=1)]
Vec3 = tuple[float, float, float]


def unique(names: list[str]) -> None:
    if len(names) != len(set(names)):
        raise ValueError(f"names must be unique: {names}")


def _to_pairs(value):
    # Sorted, so that equal mappings give equal (and equally hashed) models.
    return tuple(sorted(value.items())) if isinstance(value, dict) else value


def convert_units(data, conversions):
    """For "before" validators: rename (source, target, convert) keys of a mapping."""
    if not isinstance(data, dict):
        return data
    data = dict(data)
    for source, target, convert in conversions:
        # If both are given, the unconverted key is left over and rejected as extra.
        if source in data and target not in data:
            value = data.pop(source)
            if not isinstance(value, int | float):
                raise ValueError(f"{source} must be a number")
            data[target] = convert(value)
    return data


def check_todo_names(model) -> None:
    unknown = set(model.todo_confirm) - set(type(model).model_fields)
    if unknown:
        raise ValueError(f"todo_confirm names unknown fields: {sorted(unknown)}")


def _unique_pairs(pairs):
    unique([name for name, _ in pairs])
    return pairs


NAMED = (BeforeValidator(_to_pairs), AfterValidator(_unique_pairs))


class Model(BaseModel):
    # revalidate_instances: model_validate() must re-check the output of model_copy(update=...).
    model_config = ConfigDict(
        frozen=True, extra="forbid", allow_inf_nan=False, revalidate_instances="always"
    )


class AircraftDesign(Model):
    """High-wing monoplane or biplane with a conventional tail.

    A biplane adds a rectangular lower wing below the upper one: `gap_m` vertical,
    `stagger_m` > 0 when the upper wing is ahead, `decalage_rad` upper minus lower
    incidence. Aerodynamics only (M2): `evaluate` refuses biplanes."""

    topology: Literal["mono_high", "biplane"]
    span_m: float = Field(gt=0)
    root_chord_m: float = Field(gt=0)
    tip_chord_m: float = Field(gt=0)
    # Fraction of the semi-span with constant root chord; linear taper outboard.
    rect_fraction: float = Field(ge=0, le=1)
    wing_incidence_rad: float
    htail_area_m2: float = Field(gt=0)
    htail_aspect_ratio: float = Field(gt=0)  # fixed in M1
    vtail_area_m2: float = Field(gt=0)
    tail_arm_m: float = Field(gt=0)  # wing to tail aerodynamic centres
    # Design variable in objective mode A; None while the payload is an output.
    payload_kg: float | None = Field(default=None, ge=0)
    lower_span_m: float | None = Field(default=None, gt=0)
    lower_chord_m: float | None = Field(default=None, gt=0)
    gap_m: float | None = Field(default=None, gt=0)
    stagger_m: float | None = None
    decalage_rad: float | None = None
    # Catalog powertrain ids, all or none (M3): the thrust, the mass and the energy
    # check then come from the catalog instead of the aircraft data.
    motor: Name | None = None
    propeller: Name | None = None
    battery: Name | None = None

    @model_validator(mode="before")
    @classmethod
    def _convert_boundary_units(cls, data):
        return convert_units(
            data,
            (
                ("wing_incidence_deg", "wing_incidence_rad", math.radians),
                ("decalage_deg", "decalage_rad", math.radians),
            ),
        )

    @model_validator(mode="after")
    def _lower_wing_matches_topology(self):
        lower = (
            self.lower_span_m,
            self.lower_chord_m,
            self.gap_m,
            self.stagger_m,
            self.decalage_rad,
        )
        if self.topology == "biplane" and any(v is None for v in lower):
            raise ValueError("a biplane needs all five lower-wing fields")
        if self.topology == "mono_high" and any(v is not None for v in lower):
            raise ValueError("a monoplane takes no lower-wing fields")
        return self

    @model_validator(mode="after")
    def _powertrain_all_or_none(self):
        ids = (self.motor, self.propeller, self.battery)
        if any(v is not None for v in ids) and any(v is None for v in ids):
            raise ValueError("a catalog powertrain needs motor, propeller and battery")
        return self


class Scenario(Model):
    name: Name
    temp_K: float = Field(gt=0)
    rel_humidity: float = Field(ge=0, le=1)
    altitude_m: float = Field(le=11000)  # troposphere, see docs/models/atmosphere.md
    # Wind components at the reference height; headwind negative means tailwind.
    headwind_mps: float = 0.0
    crosswind_mps: float = 0.0  # positive from the left

    @model_validator(mode="before")
    @classmethod
    def _convert_boundary_units(cls, data):
        return convert_units(
            data,
            (
                ("temp_degC", "temp_K", lambda value: value + 273.15),
                ("rel_humidity_pct", "rel_humidity", lambda value: value / 100),
            ),
        )


class ScenarioSet(Model):
    scenarios: tuple[Scenario, ...] = Field(min_length=2)

    @model_validator(mode="after")
    def _unique_scenario_names(self):
        unique([scenario.name for scenario in self.scenarios])
        return self


class LoadCase(Model):
    name: Name
    payload_kg: float = Field(ge=0)
    x_payload_m: float


class Limits(Model):
    """Regulation limits used both by the constraints and by the scoring ruleset."""

    span_max_m: float = Field(gt=0)
    power_max_W: float = Field(gt=0)
    mtow_max_kg: float = Field(gt=0)
    payload_min_kg: float = Field(ge=0)
    takeoff_distance_max_m: float = Field(gt=0)
    obstacle_height_m: float = Field(ge=0)


class Regulation(Model):
    edition: int
    status: Literal["provisional", "confirmed"]
    scoring_ruleset: Name
    limits: Limits
    # Constants, ceilings and steps; their meaning belongs to the ruleset.
    scoring_params: Annotated[tuple[tuple[str, float | tuple[float, ...]], ...], *NAMED]
    # Fields still awaiting a source; empty is required to call a regulation confirmed.
    todo_confirm: tuple[Name, ...] = ()

    @model_validator(mode="after")
    def _check_open_items(self):
        check_todo_names(self)
        if self.status == "confirmed" and self.todo_confirm:
            raise ValueError("a confirmed regulation cannot have todo_confirm items")
        return self


class MassProperties(Model):
    load_case: Name
    cg_m: Vec3
    inertia_kgm2: tuple[Vec3, Vec3, Vec3] | None = None


class ResolvedDesign(Model):
    x_bat_m: float | None = None  # None until component positions exist (M4)
    payload_kg: float = Field(ge=0)
    mtow_kg: float = Field(gt=0)
    empty_mass_kg: float = Field(gt=0)
    cref_m: float = Field(gt=0)
    clmax: float | None = Field(default=None, gt=0)  # L1 only; None at L0
    mass_properties: tuple[MassProperties, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_load_cases(self):
        unique([item.load_case for item in self.mass_properties])
        return self


class ConstraintResult(Model):
    name: Name
    # None when not computed (stage not reached) or not finite: sentinel violation.
    value: float | None = None
    limit: float | None = None
    violation: float


class Versions(Model):
    code: Name
    libraries: Name
    catalog: Name
    regulation: Name
    scoring_ruleset: Name
    k_factors: Name
    aircraft_data: Name


class ScenarioResult(Model):
    scenario: Name
    outputs: Annotated[tuple[tuple[str, float], ...], *NAMED]


class EvalResult(Model):
    fidelity_level: FidelityLevel
    versions: Versions
    constraints: tuple[ConstraintResult, ...]
    cut_stage: Stage | None = None
    warnings: tuple[str, ...] = ()
    resolved: ResolvedDesign | None = None
    per_scenario: tuple[ScenarioResult, ...] = ()
