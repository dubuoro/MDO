"""evaluate with a catalog powertrain: thrust, energy constraint, outputs, refusals."""

import dataclasses
import math
from pathlib import Path

import pytest
from test_evaluate import NAMES, REFERENCE, REGULATION, SCENARIOS, by_name

from core.evaluate import evaluate, make_setup, propulsion_of
from core.optimization.constraints import G_SENTINEL
from core.propulsion.powertrain import operate
from core.robustness.monte_carlo import distances_m, loop_samples

DATA = Path(__file__).parents[1] / "data"
IDS = {
    "motor": "scorpion-sii-4035-250",
    "propeller": "apc-22x12e",
    "battery": "generic-6s",
}
SETUP = make_setup(
    REFERENCE,
    REGULATION,
    catalog_dir=DATA / "catalog",
    reference_path=DATA / "reference_dummy" / "aircraft.toml",
)


def design(**changes):
    return type(REFERENCE.design).model_validate(
        {**REFERENCE.design.model_dump(), **changes}
    )


def ev(setup=SETUP, scenarios=SCENARIOS, **changes):
    return evaluate(design(**changes), scenarios, "L0", setup=setup)


def out(scenario):
    return dict(scenario.outputs)


def with_battery(**changes):
    """A setup whose generic-6s pack is edited (the cache key of the design is unchanged)."""
    batteries = tuple(
        b.model_copy(update=changes) if b.id == "generic-6s" else b
        for b in SETUP.catalog.batteries
    )
    return dataclasses.replace(
        SETUP,
        catalog=SETUP.catalog.model_copy(update={"batteries": batteries}),
        prop_tables={},
    )


def test_no_ids_gives_a_trivially_satisfied_energy_entry():
    result = ev()
    assert NAMES[-1] == "energy" and "power" not in NAMES
    assert by_name(result)["energy"].violation <= 0


def test_catalog_thrust_replaces_the_measured_curve():
    measured, catalog = ev(), ev(**IDS)
    d_measured = out(measured.per_scenario[0])["takeoff_distance_m"]
    d_catalog = out(catalog.per_scenario[0])["takeoff_distance_m"]
    assert math.isfinite(d_catalog) and d_catalog != d_measured
    # The mass fills the runway, so a weaker thrust shows in the take-off mass.
    weaker = dataclasses.replace(SETUP, thrust_factor=0.9, prop_tables={})
    assert ev(weaker, **IDS).resolved.mtow_kg < catalog.resolved.mtow_kg


def test_lower_density_lowers_the_catalog_thrust_and_lengthens_the_takeoff():
    outputs = {s.scenario: out(s) for s in ev(**IDS).per_scenario}
    ordered = sorted(outputs.values(), key=lambda o: o["air_density_kgm3"])
    assert ordered[0]["takeoff_distance_m"] > ordered[-1]["takeoff_distance_m"]
    assert ordered[0]["peak_power_W"] < ordered[-1]["peak_power_W"]


def test_smaller_battery_lowers_the_energy_margin():
    big = by_name(ev(**IDS))["energy"].violation
    small = by_name(ev(with_battery(capacity_Ah=0.2), **IDS))["energy"].violation
    assert small > big and math.isfinite(small)


def test_tiny_pack_violates_energy_with_finite_numbers():
    result = ev(with_battery(capacity_Ah=0.2), **IDS)
    assert by_name(result)["energy"].violation > 0
    for scenario in result.per_scenario:
        assert all(math.isfinite(v) for v in out(scenario).values())


def test_weak_pack_gives_sentinels_not_exceptions():
    result = ev(with_battery(cells=1), **IDS)
    assert by_name(result)["energy"].violation == G_SENTINEL
    assert by_name(result)["takeoff"].violation == G_SENTINEL
    for scenario in result.per_scenario:
        assert all(math.isfinite(v) for v in out(scenario).values())


def test_peak_power_is_an_output_and_not_a_constraint():
    result = ev(**IDS)
    first = out(result.per_scenario[0])
    motor, table, battery = propulsion_of(design(**IDS), SETUP)
    static = operate(
        motor, table, battery, speed_mps=0.0, rho_kgm3=first["air_density_kgm3"]
    )
    assert first["peak_power_W"] == pytest.approx(static.power_W)
    assert "power" not in {c.name for c in result.constraints}


def test_robustness_paths_refuse_ids():
    with pytest.raises(ValueError, match="robustness"):
        distances_m(design(**IDS), 12.0, [("x", 1.1, 0.0)], SETUP, loop_samples())
    quantile = dataclasses.replace(SETUP, takeoff_quantile=0.9)
    with pytest.raises(ValueError, match="robustness"):
        ev(quantile, **IDS)


def test_design_is_not_mutated_with_ids():
    before = design(**IDS)
    snapshot = before.model_dump()
    evaluate(before, SCENARIOS, "L0", setup=SETUP)
    assert before.model_dump() == snapshot


def test_command_prints_both_runs(capsys):
    from core.evaluate import main

    assert main([]) == 0
    out_text = capsys.readouterr().out
    for word in ("measured thrust", "catalog powertrain", "energy", "peak power"):
        assert word in out_text


def test_command_fails_cleanly_on_a_missing_catalog(capsys):
    from core.evaluate import main

    assert main(["--catalog", "nowhere"]) == 1
    assert "error" in capsys.readouterr().err


def test_energy_entry_is_none_when_a_value_is_not_finite():
    from types import SimpleNamespace

    from core.evaluate import _energy

    bad = SimpleNamespace(margin=1.0, e_req_Wh=float("nan"), e_usable_Wh=10.0)
    assert _energy([bad]) == (None, 1.0)
