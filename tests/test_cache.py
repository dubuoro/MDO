"""Design quantization and the level B cache."""

import inspect

import numpy as np
import pytest
from test_evaluate import REFERENCE, REGULATION, SCENARIOS, SETUP, design

from core.evaluate import evaluate, make_setup
from core.optimization import constraints
from core.optimization.cache import EvaluationCache, cache_key
from core.optimization.design_space import quantize, variables
from core.optimization.problem import optimize
from core.schemas import ScenarioSet

# A feasible design, one cut at stage 0 and one that cannot take off.
CASES = [{}, {"span_m": 4.5}, {"payload_kg": 200.0}]


@pytest.mark.parametrize("mode", ["A", "B"])
def test_quantization_is_idempotent_and_stays_in_the_bounds(mode):
    _, low, high = map(np.array, zip(*variables(SETUP, mode), strict=True))
    x = np.random.default_rng(0).uniform(low, high, size=(500, len(low)))
    x = np.vstack([x, low, high])
    once = quantize(x, SETUP, mode)
    assert np.array_equal(quantize(once, SETUP, mode), once)
    assert np.all(once >= low) and np.all(once <= high)
    np.testing.assert_allclose(once[-2], low)
    np.testing.assert_allclose(once[-1], high)
    # Nearby genomes become one point, and the grid is fine.
    assert np.array_equal(quantize(once[0] + 1e-9, SETUP, mode), once[0])
    assert np.all(np.abs(once - x) <= 0.006)


def test_search_evaluates_only_quantized_designs_without_duplicates():
    front = optimize(SETUP, SCENARIOS, mode="B", seed=1, pop_size=24, generations=8)
    for point in front:
        for name, step in (("span_m", 0.005), ("tail_arm_m", 0.005)):
            steps = getattr(point.design, name) / step
            assert steps == pytest.approx(round(steps), abs=1e-6)
    assert len({point.design for point in front}) == len(front)


@pytest.mark.parametrize("changes", CASES)
def test_cached_result_equals_the_fresh_one(tmp_path, changes):
    candidate = design(**changes)
    fresh = evaluate(candidate, SCENARIOS, "L0", setup=SETUP)
    with EvaluationCache(tmp_path / "cache.sqlite") as cache:
        first = cache.evaluate(candidate, SCENARIOS, "L0", setup=SETUP)
        assert (cache.hits, cache.misses) == (0, 1)
    with EvaluationCache(tmp_path / "cache.sqlite") as cache:  # survives reopening
        second = cache.evaluate(candidate, SCENARIOS, "L0", setup=SETUP)
        assert (cache.hits, cache.misses) == (1, 0)
    assert first == second == fresh


def test_violations_are_normalized_when_read(tmp_path, monkeypatch):
    candidate = design(span_m=4.5)
    with EvaluationCache(tmp_path / "cache.sqlite") as cache:
        cache.evaluate(candidate, SCENARIOS, "L0", setup=SETUP)
        monkeypatch.setattr(constraints, "G_SENTINEL", 3.0)
        result = cache.evaluate(candidate, SCENARIOS, "L0", setup=SETUP)
        assert cache.hits == 1
    by_name = {item.name: item for item in result.constraints}
    assert by_name["takeoff"].violation == 3.0


def test_every_input_of_an_evaluation_changes_the_key():
    windy = ScenarioSet(
        scenarios=[
            s.model_copy(update={"headwind_mps": 3.0}) for s in SCENARIOS.scenarios
        ]
    )
    heavier = REFERENCE.model_copy(
        update={"drag": REFERENCE.drag.model_copy(update={"cd0": 0.07})}
    )
    changed = [
        (design(span_m=2.1), SCENARIOS, "L0", SETUP),
        (design(), windy, "L0", SETUP),
        (design(), SCENARIOS, "L1", SETUP),
        (design(), SCENARIOS, "L0", make_setup(heavier, REGULATION)),
        (
            design(),
            SCENARIOS,
            "L0",
            make_setup(REFERENCE, REGULATION.model_copy(update={"edition": 2028})),
        ),
    ]
    for option in (
        "takeoff_margin",
        "thrust_factor",
        "target_static_margin",
        "min_vtail_volume",
        "min_htail_volume",
    ):
        setup = make_setup(REFERENCE, REGULATION, **{option: 0.5})
        changed.append((design(), SCENARIOS, "L0", setup))
    base = cache_key(design(), SCENARIOS, "L0", SETUP)
    assert base == cache_key(design(), SCENARIOS, "L0", SETUP)
    keys = [cache_key(*arguments) for arguments in changed]
    assert len({base, *keys}) == len(keys) + 1


def test_a_new_evaluate_argument_must_join_the_key():
    # D003: adding gating (or anything else) to evaluate() has to update cache_key().
    assert list(inspect.signature(evaluate).parameters) == [
        "design",
        "scenarios",
        "fidelity",
        "setup",
    ]


def test_search_is_the_same_with_a_cold_or_warm_cache(tmp_path):
    options = {"mode": "B", "seed": 2, "pop_size": 24, "generations": 8}
    plain = optimize(SETUP, SCENARIOS, **options)
    with EvaluationCache(tmp_path / "cache.sqlite") as cache:
        cold = optimize(SETUP, SCENARIOS, cache=cache, **options)
        misses = cache.misses
        warm = optimize(SETUP, SCENARIOS, cache=cache, **options)
        assert cache.misses == misses > 0
    assert plain == cold == warm
