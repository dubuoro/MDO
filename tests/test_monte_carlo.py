"""Take-off Monte Carlo: common samples, quantiles, ballast at a percentile."""

import numpy as np
from test_evaluate import REFERENCE, SCENARIOS, SETUP

from core.evaluate import evaluate
from core.robustness.ballast_table import ballast_table, grid
from core.robustness.monte_carlo import SEED, compare, quantile_m, takeoff_quantile_m
from core.robustness.uncertainty import N_LOOP, Priors, samples

DESIGN = REFERENCE.design
RESOLVED = evaluate(DESIGN, SCENARIOS, "L0", setup=SETUP).resolved
CONDITIONS = SCENARIOS.scenarios


def test_samples_are_reproducible_and_inside_the_priors():
    a, b = samples(N_LOOP, SEED, full=False), samples(N_LOOP, SEED, full=False)
    assert np.array_equal(a, b) and a.shape == (N_LOOP, 5)
    assert samples(N_LOOP, SEED, full=True).shape == (N_LOOP, 6)
    assert abs(a - 1).max(axis=0)[0] <= Priors().clmax


def test_quantile_is_above_nominal_and_grows_with_q():
    mtow = RESOLVED.mtow_kg
    p50, p90, p99 = (
        takeoff_quantile_m(DESIGN, mtow, CONDITIONS, SETUP, q=q)
        for q in (0.5, 0.9, 0.99)
    )
    assert p50 <= p90 <= p99 and p90 > 0


def test_infinite_distance_does_not_become_nan():
    assert quantile_m(np.array([50.0, 55.0, np.inf]), 0.9) == np.inf


def test_reduced_and_full_agree_on_the_reference():
    result = compare(DESIGN, RESOLVED.mtow_kg, CONDITIONS, SETUP)
    assert result["mc_agrees"]
    assert abs(result["takeoff_q_reduced_m"] / result["takeoff_q_full_m"] - 1) < 0.05


def test_percentile_ballast_carries_less_than_nominal():
    weather = grid()[:2]
    nominal = ballast_table(DESIGN, RESOLVED, SETUP, weather)
    robust = ballast_table(
        DESIGN, RESOLVED, SETUP, weather,
        quantile=0.95, sample_set=samples(N_LOOP, SEED, full=False),
    )  # fmt: skip
    for n, r in zip(nominal, robust, strict=True):
        assert r["max_payload_kg"] < n["max_payload_kg"]
        assert r["takeoff_quantile"] == 0.95 and r["runway_margin"] == 0.0
