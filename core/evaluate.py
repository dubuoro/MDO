"""The evaluation cascade for one candidate: evaluate(design, scenarios, fidelity).

L0 runs stage 0 (cheap geometric checks) and stage 1 (mass and simplified take-off),
with cuts between stages only.
"""

import argparse
import hashlib
import math
import sys
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path

from core.aerodynamics.aero_database import (
    NP_ERR_TOL,
    AeroCache,
    neutral_point_error,
)
from core.aerodynamics.aero_model import AeroFailure
from core.aerodynamics.np_estimate import (
    cg_for_static_margin_m,
    neutral_point,
    static_margin,
)
from core.aircraft_data import AircraftData, load_aircraft_data
from core.catalog import (
    Battery,
    Catalog,
    Motor,
    ReferenceAircraft,
    load_catalog,
    load_reference,
)
from core.environment.atmosphere import (
    air_density_kgm3,
    isa_pressure_Pa,
    wind_speed_mps,
)
from core.geometry.parametric import Geometry, geometry
from core.optimization.constraints import constraint_results
from core.performance.mission_lite import mission_lite
from core.performance.takeoff import simulate_takeoff
from core.propulsion.powertrain import thrust_polynomial
from core.propulsion.prop_data import PropTable, load_prop_table
from core.schemas import (
    AircraftDesign,
    EvalResult,
    FidelityLevel,
    MassProperties,
    Regulation,
    ResolvedDesign,
    Scenario,
    ScenarioResult,
    ScenarioSet,
    Versions,
)
from core.scoring import ScoringRuleset, load_ruleset
from core.structures.landing_gear import prop_clearance_m, tip_back_rad, turnover_rad
from core.structures.mass_balance import battery_x_m, cg_x_m
from core.structures.weight_sizing import MassModel, calibrate

_ROOT = Path(__file__).parents[1]
_BISECTIONS = 20  # take-off mass to about 0.01 g


@dataclass(frozen=True)
class Setup:
    """Everything an evaluation needs besides the design and the scenarios."""

    data: AircraftData
    regulation: Regulation
    mass_model: MassModel
    ruleset: ScoringRuleset
    versions: Versions
    # Provisional choices: ASSUMPTIONS #8 and #30.
    takeoff_margin: float = 0.05  # fraction of the runway kept free
    thrust_factor: float = 1.0
    target_static_margin: float = 0.09
    sm_envelope: tuple[float, float] = (0.03, 0.20)  # all load cases, TODO_CONFIRM
    # Gear, TODO_CONFIRM (ASSUMPTIONS #8, #57): rad, rad, m.
    tip_back_range_rad: tuple[float, float] = (math.radians(12), math.radians(16))
    turnover_max_rad: float = math.radians(55)
    prop_clearance_min_m: float = 0.05
    min_vtail_volume: float = 0.07
    min_htail_volume: float = 0.647  # the tail flown in 2026
    # Quantile of the take-off distance under uncertainty (D033): when set, it
    # sizes the mass and is checked against the regulation limit, with no margin.
    takeoff_quantile: float | None = None
    # Level A cache of the L1 aerodynamic bases; not an option of the result.
    aero_cache: AeroCache = field(default_factory=AeroCache, compare=False)
    # Catalog powertrain (M3): identified by `versions.catalog`, not options.
    catalog: Catalog | None = field(default=None, compare=False)
    catalog_dir: Path | None = field(default=None, compare=False)
    reference: ReferenceAircraft | None = field(default=None, compare=False)
    prop_tables: dict = field(default_factory=dict, compare=False)  # lazy, by id


def propulsion_of(
    design: AircraftDesign, setup: Setup
) -> tuple[Motor, PropTable, Battery]:
    """The catalog motor, propeller table and battery a design names."""
    if setup.catalog is None or setup.catalog_dir is None:
        raise ValueError("the setup has no catalog: pass catalog_dir to make_setup")

    def find(group, wanted):
        for item in group:
            if item.id == wanted:
                return item
        raise ValueError(f"unknown catalog id {wanted!r}")

    motor = find(setup.catalog.motors, design.motor)
    propeller = find(setup.catalog.propellers, design.propeller)
    battery = find(setup.catalog.batteries, design.battery)
    if propeller.id not in setup.prop_tables:
        setup.prop_tables[propeller.id] = load_prop_table(setup.catalog_dir, propeller)
    return motor, setup.prop_tables[propeller.id], battery


def _digest(*parts: bytes) -> str:
    # Line endings differ between checkouts and must not change the version.
    content = b"".join(part.replace(b"\r\n", b"\n") for part in parts)
    return hashlib.sha256(content).hexdigest()[:16]


def make_setup(
    data: AircraftData,
    regulation: Regulation,
    *,
    catalog_dir: Path | None = None,
    reference_path: Path | None = None,
    **options,
) -> Setup:
    code = sorted((_ROOT / "core").rglob("*.py"))
    catalog = load_catalog(catalog_dir) if catalog_dir else None
    if catalog_dir and not reference_path:
        raise ValueError(
            "reference_path is required with catalog_dir: the empty mass moves "
            "from the reference powertrain"
        )
    reference = load_reference(reference_path, catalog) if reference_path else None
    mass_model = calibrate(data)
    if catalog:
        files = sorted(
            (path for path in catalog_dir.rglob("*") if path.is_file()),
            key=lambda path: path.as_posix(),
        )
        # The reference ids set the mass shift, so they are part of the version.
        catalog_version = _digest(
            *(path.read_bytes() for path in files), reference_path.read_bytes()
        )
        mass_kg = {f"motor:{m.id}": m.mass_kg for m in catalog.motors} | {
            f"battery:{b.id}": b.mass_kg for b in catalog.batteries
        }
        mass_model = replace(
            mass_model,
            propulsion_kg=mass_kg,
            reference_propulsion_kg=(
                sum(
                    mass_kg[f"{kind}:{getattr(reference, kind)}"]
                    for kind in ("motor", "battery")
                )
                if reference
                else 0.0
            ),
        )
    else:
        catalog_version = "unused at L0"
    versions = Versions(
        code=_digest(*(path.read_bytes() for path in code)),
        libraries=_digest((_ROOT / "requirements.lock").read_bytes()),
        catalog=catalog_version,
        regulation=_digest(regulation.model_dump_json().encode()),
        scoring_ruleset=regulation.scoring_ruleset,
        k_factors="none",
        aircraft_data=_digest(data.model_dump_json().encode()),
    )
    return Setup(
        data=data,
        regulation=regulation,
        mass_model=mass_model,
        ruleset=load_ruleset(regulation),
        versions=versions,
        catalog=catalog,
        catalog_dir=catalog_dir,
        reference=reference,
        **options,
    )


def _warnings(setup: Setup) -> list[str]:
    warnings = list(setup.mass_model.warnings)
    if setup.regulation.status == "provisional":
        warnings.append("provisional regulation")
    open_blocks = [
        name
        for name in type(setup.data).model_fields
        if getattr(getattr(setup.data, name), "todo_confirm", ())
    ]
    if open_blocks:
        warnings.append(f"aircraft data has open items: {', '.join(open_blocks)}")
    return warnings


def _stage_0(design: AircraftDesign, shape: Geometry, setup: Setup) -> dict:
    return {
        "span": (design.span_m, setup.regulation.limits.span_max_m),
        "vtail_volume": (shape.vtail_volume, setup.min_vtail_volume),
        "htail_volume": (shape.htail_volume, setup.min_htail_volume),
    }


def runway_m(setup: Setup) -> float:
    """Distance available for take-off, after the margin."""
    return setup.regulation.limits.takeoff_distance_max_m * (1 - setup.takeoff_margin)


def conditions_of(scenarios: Iterable[Scenario], setup: Setup) -> list[tuple]:
    """(name, air density, headwind at wing height) of each scenario."""
    height_m = setup.data.ground.wing_height_m
    return [
        (
            s.name,
            float(
                air_density_kgm3(
                    s.temp_K, s.rel_humidity, isa_pressure_Pa(s.altitude_m)
                )
            ),
            float(wind_speed_mps(s.headwind_mps, height_m)),
        )
        for s in scenarios
    ]


def _thrust_override(design, density, setup):
    """The catalog powertrain's thrust quadratic at this density, or None."""
    if design.motor is None:
        return None
    motor, table, battery = propulsion_of(design, setup)
    key = (
        "thrust",
        motor.model_dump_json(),
        design.propeller,
        battery.model_dump_json(),
        round(density, 6),
    )
    if key not in setup.prop_tables:
        setup.prop_tables[key] = thrust_polynomial(
            motor, table, battery, rho_kgm3=density
        )
    return setup.prop_tables[key]


def takeoffs(design, mtow_kg, conditions, setup, clmax=None):
    return [
        simulate_takeoff(
            design,
            setup.data,
            mass_kg=mtow_kg,
            rho_kgm3=density,
            headwind_mps=headwind,
            thrust_factor=setup.thrust_factor,
            obstacle_height_m=setup.regulation.limits.obstacle_height_m,
            clmax=clmax,
            thrust_override=_thrust_override(design, density, setup),
        )
        for _, density, headwind in conditions
    ]


def _largest_mass_kg(distance_at, low_kg: float, high_kg: float, limit_m: float):
    """Largest take-off mass within the distance limit; low_kg if none is."""
    if distance_at(high_kg) <= limit_m:
        return high_kg
    for _ in range(_BISECTIONS):
        middle = (low_kg + high_kg) / 2
        if distance_at(middle) <= limit_m:
            low_kg = middle
        else:
            high_kg = middle
    return low_kg


def largest_takeoff_mass_kg(
    design,
    lightest_kg,
    conditions,
    setup,
    *,
    distance_of=None,
    limit_m=None,
    clmax=None,
) -> float:
    """Largest mass that fits the runway in every condition, up to the mass limit;
    lightest_kg if even that does not fit or already exceeds the limit.
    `distance_of(mass_kg)` and `limit_m` replace the nominal distance and runway."""
    limit_kg = setup.regulation.limits.mtow_max_kg
    if lightest_kg >= limit_kg:
        return lightest_kg
    return _largest_mass_kg(
        distance_of
        or (
            lambda mass: max(
                t.distance_m for t in takeoffs(design, mass, conditions, setup, clmax)
            )
        ),
        lightest_kg,
        limit_kg,
        limit_m or runway_m(setup),
    )


def _missions(design, mtow_kg, conditions, runs, clmax, setup):
    """Mission energy per scenario; None without a catalog powertrain, and None for a
    scenario the powertrain cannot fly (weak pack, no climb)."""
    if design.motor is None:
        return None
    motor, table, battery = propulsion_of(design, setup)
    missions = []
    for (_, density, _), takeoff in zip(conditions, runs, strict=True):
        try:
            missions.append(
                mission_lite(
                    design,
                    setup.data,
                    motor,
                    table,
                    battery,
                    mass_kg=mtow_kg,
                    rho_kgm3=density,
                    takeoff=takeoff,
                    clmax=setup.data.wing_lift.clmax if clmax is None else clmax,
                )
            )
        except ValueError:
            missions.append(None)
    return missions


def _energy(missions):
    """(e_req, e_usable) of the scenario with the worst margin: (0, 1), met, without a
    catalog powertrain; value None when a scenario cannot be flown."""
    if missions is None:
        return (0.0, 1.0)
    if any(m is None for m in missions):
        return (None, 1.0)
    worst = max(missions, key=lambda m: m.margin)
    if not (math.isfinite(worst.e_req_Wh) and math.isfinite(worst.e_usable_Wh)):
        return (None, 1.0)
    return (worst.e_req_Wh, worst.e_usable_Wh)


_BALANCE_NAMES = (
    "battery_fit",
    "cg_envelope",
    "tip_back",
    "turnover",
    "prop_clearance",
)


def _balance(design, shape, mtow_kg, empty_kg, payload_kg, x_np_m, setup):
    """(x_bat_m, mass properties per load case, raw constraints); D044.

    Without a layout or a reference aircraft the CG is imposed at the target static
    margin with the payload on it (D027) and both constraints are met.
    """
    layout, reference = setup.data.layout, setup.reference
    if layout is None or reference is None:
        x_cg_m = cg_for_static_margin_m(x_np_m, setup.target_static_margin, shape.mac_m)
        return (
            None,
            (MassProperties(load_case="full", cg_m=(x_cg_m, 0.0, 0.0)),),
            {name: (1.0, 1.0) for name in _BALANCE_NAMES},
        )
    parts = setup.mass_model.components_kg(design, mtow_kg)
    battery_kg = _battery_kg(design, setup)
    x_ac_m = design.root_chord_m / 4  # the L0 neutral point's wing reference
    fixed = [
        (parts["wing_spar"] + parts["wing_ribs"], x_ac_m),
        (parts["tail_boom"], x_ac_m + design.tail_arm_m / 2),
        (parts["tails"], x_ac_m + design.tail_arm_m),
        (parts["landing_gear"], layout.gear_x_m),
        (parts["equipment"] - battery_kg, layout.equipment_x_m),
        (parts["other"], layout.other_x_m),
    ]
    # The full case carries the design payload; the others are capped at it.
    cases = [
        (c.name, payload_kg if c.name == "full" else min(c.payload_kg, payload_kg), c)
        for c in reference.load_cases
    ]
    full = next((c for name, _, c in cases if name == "full"), None)
    if full is None:
        raise ValueError("the reference aircraft needs a 'full' load case")
    target_m = cg_for_static_margin_m(x_np_m, setup.target_static_margin, shape.mac_m)
    x_bat_m, shortfall_m = battery_x_m(
        [*fixed, (payload_kg, full.x_payload_m)],
        battery_kg,
        target_m,
        layout.battery_x_min_m,
        layout.battery_x_max_m,
    )
    properties, worst_m, tip_backs, turnovers = [], 0.0, [], []
    for name, case_payload_kg, case in cases:
        cg_m = cg_x_m(
            [*fixed, (battery_kg, x_bat_m), (case_payload_kg, case.x_payload_m)]
        )
        margin = static_margin(x_np_m, cg_m, shape.mac_m)
        lo, hi = setup.sm_envelope
        worst_m = max(worst_m, lo - margin, margin - hi)
        properties.append(MassProperties(load_case=name, cg_m=(cg_m, 0.0, 0.0)))
        tip_backs.append(tip_back_rad(layout.gear_x_m, cg_m, layout.cg_height_m))
        turnovers.append(
            turnover_rad(
                layout.nose_gear_x_m,
                layout.gear_x_m,
                cg_m,
                layout.gear_track_m,
                layout.cg_height_m,
            )
        )
    lo, hi = setup.tip_back_range_rad
    out_of_range = max(max(lo - t, t - hi, 0.0) for t in tip_backs) / (hi - lo)
    clearance_m = setup.prop_clearance_min_m  # no catalog propeller: not checked
    if design.propeller is not None:
        diameter_m = next(
            p.diameter_m for p in setup.catalog.propellers if p.id == design.propeller
        )
        clearance_m = prop_clearance_m(layout.prop_axis_height_m, diameter_m)
    length_m = layout.battery_x_max_m - layout.battery_x_min_m
    return (
        x_bat_m,
        tuple(properties),
        {
            "battery_fit": (1 + shortfall_m / length_m, 1.0),
            "cg_envelope": (1 + worst_m, 1.0),
            "tip_back": (1 + out_of_range, 1.0),
            "turnover": (max(turnovers), setup.turnover_max_rad),
            "prop_clearance": (clearance_m, setup.prop_clearance_min_m),
        },
    )


def _battery_kg(design, setup):
    if design.motor is not None:
        return propulsion_of(design, setup)[2].mass_kg
    items = [i for i in setup.data.equipment.items if i.name == "propulsion battery"]
    if not items:
        raise ValueError("the aircraft data equipment has no 'propulsion battery'")
    return sum(i.count * i.mass_kg for i in items)


def _stage_1(design, shape, scenarios, setup, base=None):
    """Returns (raw constraint values, resolved design, per-scenario results)."""
    model, limits = setup.mass_model, setup.regulation.limits
    # Empty mass is linear in take-off mass; a slope of 1 or more never closes.
    slope = model.empty_mass_kg(design, 1.0) - model.empty_mass_kg(design, 0.0)
    raw = {"mass_convergence": (slope, 1.0), "aero_solver": (0.0, 0.5)}
    if slope >= 1:
        return raw, None, []
    if base is False:  # the L1 solver failed on this geometry
        return raw | {"aero_solver": (1.0, 0.5)}, None, []

    conditions = conditions_of(scenarios.scenarios, setup)
    clmax = base.cl_max if base else None  # None: CLmax of the aircraft data (L0)
    options = {}
    if setup.takeoff_quantile is not None:
        # Local import: monte_carlo imports this module.
        from core.robustness.monte_carlo import distances_m, loop_samples, quantile_m

        options = {
            "distance_of": lambda mass: quantile_m(
                distances_m(
                    design, mass, conditions, setup, loop_samples(), clmax=clmax
                ),
                setup.takeoff_quantile,
            ),
            "limit_m": limits.takeoff_distance_max_m,
        }
    if design.payload_kg is None:  # mode B: solved on the take-off mass (D006)
        unloaded_kg = model.empty_mass_for_payload_kg(design, 0.0)
        mtow_kg = largest_takeoff_mass_kg(
            design, unloaded_kg, conditions, setup, clmax=clmax, **options
        )
        empty_kg = model.empty_mass_kg(design, mtow_kg)
        payload_kg = max(mtow_kg - empty_kg, 0.0)
    else:
        payload_kg = design.payload_kg
        empty_kg = model.empty_mass_for_payload_kg(design, payload_kg)
        mtow_kg = empty_kg + payload_kg

    runs = takeoffs(design, mtow_kg, conditions, setup, clmax)
    if options:
        critical_m, runway = options["distance_of"](mtow_kg), options["limit_m"]
    else:
        critical_m, runway = max(t.distance_m for t in runs), runway_m(setup)
    raw |= {
        "mtow": (mtow_kg, limits.mtow_max_kg),
        "payload": (payload_kg, limits.payload_min_kg),
        "takeoff": (
            critical_m if math.isfinite(critical_m) else None,
            runway,
        ),
    }
    missions = _missions(design, mtow_kg, conditions, runs, clmax, setup)
    raw["energy"] = _energy(missions)

    x_np_m = (
        base.x_np_m(shape.mac_m, setup.data.stability.fuselage_np_shift)
        if base
        else neutral_point(design, setup.data.stability).x_m
    )
    x_bat_m, mass_properties, balance = _balance(
        design, shape, mtow_kg, empty_kg, payload_kg, x_np_m, setup
    )
    raw |= balance
    resolved = ResolvedDesign(
        x_bat_m=x_bat_m,
        payload_kg=payload_kg,
        mtow_kg=mtow_kg,
        empty_mass_kg=empty_kg,
        cref_m=shape.mac_m,
        clmax=clmax,
        mass_properties=mass_properties,
    )
    per_scenario = []
    for (name, density, headwind), takeoff, mission in zip(
        conditions, runs, missions or [None] * len(runs), strict=True
    ):
        outputs = {
            "air_density_kgm3": density,
            "headwind_at_wing_mps": headwind,
            "takeoff_distance_m": takeoff.distance_m,
            "ground_roll_m": takeoff.ground_roll_m,
            "lift_off_speed_mps": takeoff.lift_off_speed_mps,
        }
        if mission:
            outputs |= {
                "peak_power_W": mission.peak_power_W,
                "peak_current_A": mission.peak_current_A,
                "c_rate": mission.c_rate,
                "e_req_Wh": mission.e_req_Wh,
                "e_usable_Wh": mission.e_usable_Wh,
            }
        per_scenario.append(
            ScenarioResult(
                scenario=name,
                # Results hold finite numbers only.
                outputs={k: v for k, v in outputs.items() if math.isfinite(v)},
            )
        )
    return raw, resolved, per_scenario


def _aero_base(design, setup):
    """The aero base, or False when the solver fails on this geometry."""
    try:
        return setup.aero_cache.base(design)
    except AeroFailure:
        return False


def _np_warning(design, base, setup) -> list[str]:
    shift = setup.data.stability.fuselage_np_shift
    x_l0_m = neutral_point(design, setup.data.stability).x_m
    error = neutral_point_error(design, base, x_l0_m, shift)
    if abs(error) > NP_ERR_TOL:
        return [f"L1 and L0 neutral points differ by {error:+.3f} MAC: recalibrate L0"]
    return []


def evaluate(
    design: AircraftDesign,
    scenarios: ScenarioSet,
    fidelity: FidelityLevel,
    *,
    setup: Setup,
) -> EvalResult:
    if design.topology == "biplane":
        raise NotImplementedError("biplane: aerodynamics only, see M4/M5")
    if fidelity not in ("L0", "L1"):
        raise NotImplementedError(f"fidelity {fidelity} arrives after M2")
    shape = geometry(design)
    raw = _stage_0(design, shape, setup)
    results = constraint_results(raw)
    stage_0_failed = any(item.violation > 0 for item in results if item.name in raw)
    resolved, per_scenario = None, []
    warnings = _warnings(setup)
    if not stage_0_failed:
        base = _aero_base(design, setup) if fidelity == "L1" else None
        stage_raw, resolved, per_scenario = _stage_1(
            design, shape, scenarios, setup, base
        )
        if base and resolved:
            warnings += _np_warning(design, base, setup)
        results = constraint_results(raw | stage_raw)
    cut_stage = None
    if stage_0_failed:
        cut_stage = "0"
    elif any(item.violation > 0 for item in results):
        cut_stage = "1"
    return EvalResult(
        fidelity_level=fidelity,
        versions=setup.versions,
        constraints=results,
        cut_stage=cut_stage,
        warnings=warnings,
        resolved=resolved,
        per_scenario=per_scenario,
    )


def _report(label: str, result: EvalResult) -> None:
    constraints = {item.name: item for item in result.constraints}
    first = dict(result.per_scenario[0].outputs) if result.per_scenario else {}
    resolved = result.resolved
    print(f"{label}:")
    if resolved:
        print(
            f"  mtow {resolved.mtow_kg:.2f} kg, payload {resolved.payload_kg:.2f} kg, "
            f"empty {resolved.empty_mass_kg:.2f} kg, "
            f"take-off {first.get('takeoff_distance_m', math.nan):.1f} m"
        )
    print(f"  energy margin {constraints['energy'].violation:+.2f} (<= 0 passes)")
    if "peak_power_W" in first:
        print(
            f"  peak power {first['peak_power_W']:.0f} W, "
            f"{first['peak_current_A']:.1f} A, {first['c_rate']:.1f} C "
            f"(score penalty above the provisional limit, not a constraint)"
        )


def main(argv: list[str] | None = None) -> int:
    """The reference aircraft with the measured thrust and with its catalog powertrain."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--catalog", type=Path, default=_ROOT / "data" / "catalog")
    args = parser.parse_args(argv)
    reference_dir = _ROOT / "data" / "reference_dummy"
    try:
        with (_ROOT / "data" / "regulations" / "2027.toml").open("rb") as file:
            regulation = Regulation.model_validate(tomllib.load(file))
        data = load_aircraft_data(reference_dir / "model.toml")
        setup = make_setup(
            data,
            regulation,
            catalog_dir=args.catalog,
            reference_path=reference_dir / "aircraft.toml",
        )
        scenarios = setup.reference.scenarios
        _report("measured thrust", evaluate(data.design, scenarios, "L0", setup=setup))
        ids = {
            "motor": setup.reference.motor,
            "propeller": setup.reference.propeller,
            "battery": setup.reference.battery,
        }
        chosen = AircraftDesign.model_validate({**data.design.model_dump(), **ids})
        _report("catalog powertrain", evaluate(chosen, scenarios, "L0", setup=setup))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
