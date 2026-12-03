"""L0 empty mass: component buildup scaled from one reference aircraft.

Equations, assumptions and limits: docs/models/mass.md.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from core.aircraft_data import AircraftData
from core.geometry.parametric import geometry
from core.schemas import AircraftDesign


def _spar_scale(design: AircraftDesign, mtow_kg: float) -> float:
    # Bending sized thin-wall spar whose depth follows the root chord: mass ~ W b^2 / c.
    return mtow_kg * design.span_m**2 / design.root_chord_m


@dataclass(frozen=True)
class MassModel:
    spar_coefficient: float  # kg per unit of _spar_scale
    ribs_kg_per_m2: float
    boom_kg_per_m: float
    tails_kg_per_m2: float
    gear_per_mtow: float
    equipment_kg: float
    other_kg: float  # fuselage, covering and everything the data does not list
    # One aircraft cannot calibrate the model (spec: fewer than three).
    warnings: tuple[str, ...] = ("uncalibrated",)
    # Catalog masses by "motor:<id>" and "battery:<id>" (M3; propellers have no mass
    # in the catalog and stay in the calibrated baseline). A design
    # with a catalog powertrain moves the equipment mass by the difference from the
    # reference ids, so the reference choice reproduces the calibrated mass.
    propulsion_kg: Mapping[str, float] = field(default_factory=dict)
    reference_propulsion_kg: float = 0.0

    def _propulsion_shift_kg(self, design: AircraftDesign) -> float:
        if design.motor is None:
            return 0.0
        keys = (f"motor:{design.motor}", f"battery:{design.battery}")
        missing = [key for key in keys if key not in self.propulsion_kg]
        if missing:
            raise ValueError(f"the catalog has no mass for {', '.join(missing)}")
        return (
            sum(self.propulsion_kg[key] for key in keys) - self.reference_propulsion_kg
        )

    def components_kg(self, design: AircraftDesign, mtow_kg: float) -> dict:
        tail_area_m2 = design.htail_area_m2 + design.vtail_area_m2
        return {
            "wing_spar": self.spar_coefficient * _spar_scale(design, mtow_kg),
            "wing_ribs": self.ribs_kg_per_m2 * geometry(design).wing_area_m2,
            "tail_boom": self.boom_kg_per_m * design.tail_arm_m,
            "tails": self.tails_kg_per_m2 * tail_area_m2,
            "landing_gear": self.gear_per_mtow * mtow_kg,
            "equipment": self.equipment_kg + self._propulsion_shift_kg(design),
            "other": self.other_kg,
        }

    def empty_mass_kg(self, design: AircraftDesign, mtow_kg: float) -> float:
        return sum(self.components_kg(design, mtow_kg).values())

    def empty_mass_for_payload_kg(
        self, design: AircraftDesign, payload_kg: float
    ) -> float:
        """Solves empty = f(empty + payload); inf when the structure cannot close."""
        # f is linear in take-off mass, so no iteration is needed.
        fixed = self.empty_mass_kg(design, 0.0)
        per_mtow = self.empty_mass_kg(design, 1.0) - fixed
        if per_mtow >= 1:
            return math.inf
        return (fixed + per_mtow * payload_kg) / (1 - per_mtow)


def calibrate(data: AircraftData) -> MassModel:
    design, parts, point = data.design, data.structure, data.design_point
    equipment_kg = sum(item.count * item.mass_kg for item in data.equipment.items)
    listed_kg = equipment_kg + (
        parts.wing_spar_kg
        + parts.wing_ribs_kg
        + parts.tail_boom_kg
        + parts.tails_kg
        + parts.landing_gear_kg
    )
    other_kg = point.empty_mass_kg - listed_kg
    if other_kg < 0:
        raise ValueError(
            f"listed parts ({listed_kg:.3f} kg) exceed the empty mass "
            f"({point.empty_mass_kg:.3f} kg)"
        )
    return MassModel(
        spar_coefficient=parts.wing_spar_kg / _spar_scale(design, point.mtow_kg),
        ribs_kg_per_m2=parts.wing_ribs_kg / geometry(design).wing_area_m2,
        boom_kg_per_m=parts.tail_boom_kg / design.tail_arm_m,
        tails_kg_per_m2=parts.tails_kg / (design.htail_area_m2 + design.vtail_area_m2),
        gear_per_mtow=parts.landing_gear_kg / point.mtow_kg,
        equipment_kg=equipment_kg,
        other_kg=other_kg,
    )
