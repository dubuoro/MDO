"""The NSGA-II search: design space, reproducibility and the optimize command."""

import csv
import json

import numpy as np
import pytest
from test_evaluate import DATA, REFERENCE, SCENARIOS, SETUP

from core.evaluate import evaluate
from core.optimization.design_space import design_from, objectives, variables
from core.optimization.problem import optimize
from core.robustness.ballast_table import grid
from main import main


def search(seed=1, mode="B", generations=8):
    return optimize(
        SETUP, SCENARIOS, mode=mode, seed=seed, pop_size=24, generations=generations
    )


@pytest.mark.parametrize("mode, extra", [("A", {"payload_kg"}), ("B", set())])
def test_genome_bounds_decode_to_designs_of_the_mode(mode, extra):
    names, low, high = zip(*variables(SETUP, mode), strict=True)
    assert extra <= set(names) and ("payload_kg" in names) == (mode == "A")
    assert all(a < b for a, b in zip(low, high, strict=True))
    assert high[names.index("span_m")] == SETUP.regulation.limits.span_max_m
    for x in (low, high):
        design = design_from(np.array(x), SETUP, mode)
        assert design.tip_chord_m <= design.root_chord_m
        assert (design.payload_kg is None) == (mode == "B")
        assert design.wing_incidence_rad == REFERENCE.design.wing_incidence_rad
        assert design.htail_aspect_ratio == REFERENCE.design.htail_aspect_ratio


@pytest.mark.parametrize("mode, size", [("A", 3), ("B", 2)])
def test_front_is_feasible_non_dominated_and_matches_evaluate(mode, size):
    front = search(mode=mode, generations=15)
    assert front
    for point in front:
        assert len(point.objectives) == size
        result = evaluate(point.design, SCENARIOS, "L0", setup=SETUP)
        assert result == point.result and result.cut_stage is None
        assert point.objectives == objectives(point.design, result, SETUP)
    values = np.array([point.objectives for point in front])
    for row in values:
        dominating = np.all(values <= row, axis=1) & np.any(values < row, axis=1)
        assert not dominating.any()


def test_same_seed_reproduces_the_front_and_another_seed_differs():
    assert search(seed=3) == search(seed=3)
    assert search(seed=3) != search(seed=4)


def test_command_writes_the_front_with_its_provenance(tmp_path, capsys):
    arguments = ["optimize", "--topology", "mono_high", "--seed", "7"]
    arguments += ["--pop", "24", "--generations", "8", "--out", str(tmp_path)]
    arguments += ["--cache", str(tmp_path / "cache.sqlite")]
    assert main(arguments) == 0
    first = (tmp_path / "pareto.csv").read_bytes()
    capsys.readouterr()
    assert main(arguments) == 0  # a rerun comes from the cache
    assert "0 evaluations" in capsys.readouterr().out
    assert (tmp_path / "pareto.csv").read_bytes() == first
    run = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    assert run["seed"] == 7 and run["mode"] == "B" and run["fidelity"] == "L0"
    assert run["regulation_status"] == "provisional"
    assert all(run["versions"].values())
    assert "uncalibrated" in run["warnings"]
    with (tmp_path / "pareto.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == run["front_size"] > 0
    assert {"span_m", "payload_kg", "empty_mass_kg", "flight_points"} <= set(rows[0])
    assert "provisional" in (tmp_path / "pareto.html").read_text(encoding="utf-8")
    with (tmp_path / "ballast.csv").open(newline="", encoding="utf-8") as file:
        ballast = list(csv.DictReader(file))
    assert len(ballast) == len(rows) * len(grid())
    assert {row["design"] for row in ballast} == {row["design"] for row in rows}


def test_command_fails_without_a_feasible_design(tmp_path, capsys):
    model = (DATA / "reference_dummy" / "model.toml").read_text(encoding="utf-8")
    powerless = tmp_path / "model.toml"
    powerless.write_text(model.replace("c0_N = 40.0", "c0_N = 0.1"), encoding="utf-8")
    out = tmp_path / "out"
    arguments = ["optimize", "--topology", "mono_high", "--data", str(powerless)]
    arguments += ["--pop", "8", "--generations", "2", "--out", str(out)]
    arguments += ["--cache", str(tmp_path / "cache.sqlite")]
    assert main(arguments) == 1
    assert "no feasible design" in capsys.readouterr().out
    assert not out.exists()
