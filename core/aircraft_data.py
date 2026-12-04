"""Geometry and model parameters of one aircraft, with the provenance of each group.

Two sets share this format: a synthetic one (data/reference_dummy/model.toml) and team
aircraft (data/history/). Only "measured" groups can support validation.
"""

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from core.catalog import Source, check_traceable
from core.schemas import AircraftDesign, Model, Name


class Block(Model):
    """Values that share one origin."""

    nature: Literal["measured", "computed", "estimated", "synthetic"]
    source: Source | None = None
    todo_confirm: tuple[Name, ...] = ()

    @model_validator(mode="after")
    def _traceable(self):
        check_traceable(self, self.nature == "synthetic")
        return self


class Thrust(Block):
    """Static and dynamic thrust of one powertrain: T = c0 + c1 V + c2 V^2."""

    c0_N: float = Field(gt=0)
    c1_N_per_mps: float
    c2_N_per_mps2: float
    # Air density at which the coefficients hold.
    reference_density_kgm3: float | None = Field(default=None, gt=0)


class Friction(Block):
    """Runway rolling friction coefficient."""

    dry: float = Field(gt=0)
    wet: float = Field(gt=0)


class GroundAttitude(Block):
    """The aircraft rolling, at the incidence of `design`."""

    cl_ground: float
    wing_height_m: float = Field(gt=0)


class WingLift(Block):
    clmax: float = Field(gt=0)  # of the three-dimensional wing


class Drag(Block):
    cd0: float = Field(gt=0)  # whole aircraft, on the wing area


class Stability(Block):
    tail_efficiency: float = Field(gt=0, le=1)  # dynamic pressure ratio at the tail
    # Forward shift of the neutral point by the fuselage, as a fraction of the MAC.
    fuselage_np_shift: float = Field(ge=0)


class Structure(Block):
    """Component masses of the aircraft described by `design`."""

    wing_spar_kg: float = Field(gt=0)
    wing_ribs_kg: float = Field(gt=0)
    tail_boom_kg: float = Field(gt=0)
    tails_kg: float = Field(gt=0)
    landing_gear_kg: float = Field(gt=0)  # legs and wheels


class EquipmentItem(Model):
    name: Name
    count: int = Field(gt=0)
    mass_kg: float = Field(gt=0)  # each


class Equipment(Block):
    items: tuple[EquipmentItem, ...] = Field(min_length=1)


class Layout(Block):
    """Longitudinal positions (m, from the wing root leading edge, aft positive)."""

    gear_x_m: float  # main wheels
    nose_gear_x_m: float
    gear_track_m: float = Field(gt=0)  # between the main wheels
    cg_height_m: float = Field(gt=0)  # above the ground, level, all load cases
    prop_axis_height_m: float = Field(gt=0)
    equipment_x_m: float  # motor, controller, servos and electronics, lumped
    other_x_m: float  # fuselage and everything unlisted, lumped
    battery_x_min_m: float
    battery_x_max_m: float

    @model_validator(mode="after")
    def _window(self):
        if self.battery_x_min_m >= self.battery_x_max_m:
            raise ValueError("battery_x_min_m must be below battery_x_max_m")
        return self


class DesignPoint(Block):
    """Masses the structure of `design` corresponds to."""

    empty_mass_kg: float = Field(gt=0)
    mtow_kg: float = Field(gt=0)


class Telemetry(Block):
    """One recorded flight; the fields describe its take-off and landing."""

    takeoff_distance_m: float = Field(gt=0)
    takeoff_roll_time_s: float = Field(gt=0)
    takeoff_mean_accel_mps2: float = Field(gt=0)
    landing_distance_m: float = Field(gt=0)
    mass_kg: float | None = Field(default=None, gt=0)


class LoadedMass(Block):
    mass_kg: float = Field(gt=0)  # empty mass plus payload


class AircraftData(Model):
    design: AircraftDesign
    design_origin: Block
    thrust: Thrust
    friction: Friction
    ground: GroundAttitude
    wing_lift: WingLift
    drag: Drag
    stability: Stability
    structure: Structure
    equipment: Equipment
    design_point: DesignPoint
    layout: Layout | None = None  # None: the CG is imposed (D027)
    telemetry: Telemetry | None = None
    loaded_mass: LoadedMass | None = None


def load_aircraft_data(path: Path) -> AircraftData:
    with path.open("rb") as file:
        return AircraftData.model_validate(tomllib.load(file))
