"""Powertrain: torque balance on a battery, verified by residuals and trends, not
validated (APC data is computed, there is no bench test)."""

import itertools
import math
from pathlib import Path

import pytest

from core.catalog import load_catalog
from core.propulsion.powertrain import (
    VOC_CELL_EMPTY_V,
    VOC_CELL_FULL_V,
    operate,
)
from core.propulsion.prop_data import coefficients, load_prop_table

DATA = Path(__file__).parents[1] / "data"
CATALOG = load_catalog(DATA / "catalog")
MOTOR = next(m for m in CATALOG.motors if m.id == "tmotor-mn7005-kv230")
PROP = next(p for p in CATALOG.propellers if p.id == "apc-22x12e")
SIX_S = next(b for b in CATALOG.batteries if b.id == "generic-6s")
FOUR_S = next(b for b in CATALOG.batteries if b.id == "generic-4s")
TABLE = load_prop_table(DATA / "catalog", PROP)
AIR = {"rho_kgm3": 1.1081}


def run(speed_mps=0.0, battery=SIX_S, **kwargs):
    return operate(MOTOR, TABLE, battery, speed_mps=speed_mps, **{**AIR, **kwargs})


def voc(battery, soc=1.0):
    return battery.cells * (
        VOC_CELL_EMPTY_V + (VOC_CELL_FULL_V - VOC_CELL_EMPTY_V) * soc
    )


def test_torque_balance_residual_is_zero():
    for speed in (0.0, 8.0, 15.0):
        point = run(speed)
        ke = 1 / MOTOR.kv_radps_per_V
        motor_torque = ke * (point.current_A - MOTOR.no_load_current_A)
        n = point.rpm / 60
        _, cp, _ = coefficients(TABLE, point.rpm, speed / (n * TABLE.diameter_m))
        prop_torque = cp * AIR["rho_kgm3"] * n**2 * TABLE.diameter_m**5 / (2 * math.pi)
        assert motor_torque == pytest.approx(prop_torque, rel=1e-6)


def test_current_matches_the_circuit():
    point = run(5.0)
    ke = 1 / MOTOR.kv_radps_per_V
    omega = point.rpm * 2 * math.pi / 60
    expected = (voc(SIX_S) - ke * omega) / (
        MOTOR.resistance_ohm + SIX_S.internal_resistance_ohm
    )
    assert point.current_A == pytest.approx(expected, rel=1e-9)
    terminals = (
        voc(SIX_S) - point.current_A * SIX_S.internal_resistance_ohm
    ) * point.current_A
    assert point.power_W == pytest.approx(terminals)
    assert 0 < point.shaft_power_W < point.power_W


def test_thrust_falls_with_airspeed():
    thrust = [run(v).thrust_N for v in (0.0, 5.0, 10.0, 15.0)]
    assert thrust[0] > 0 and all(a > b for a, b in itertools.pairwise(thrust))


def test_thrust_rises_with_pack_voltage():
    assert run(battery=FOUR_S).thrust_N < run(battery=SIX_S).thrust_N
    assert run(soc=0.5).thrust_N < run(soc=1.0).thrust_N


def test_thrust_scales_with_density():
    low, high = run(rho_kgm3=0.9).thrust_N, run(rho_kgm3=1.2).thrust_N
    assert 1.1 < high / low < 1.4  # density ratio 1.33, rpm sags a little


def test_weak_pack_gives_zero_not_nan():
    weak = SIX_S.model_copy(update={"cells": 1, "internal_resistance_ohm": 10.0})
    point = run(battery=weak)
    assert (point.thrust_N, point.rpm, point.current_A, point.power_W) == (0, 0, 0, 0)


def test_windmilling_is_finite_and_flagged():
    point = run(60.0)
    assert math.isfinite(point.thrust_N) and point.extrapolated


def test_static_anchor():
    base, anchored = run(0.0), run(0.0, k_static=1.1)
    assert run(0.0, k_static=1.0) == base
    assert anchored.thrust_N / base.thrust_N == pytest.approx(1.1, abs=0.03)
    assert run(15.0, k_static=1.1).thrust_N == pytest.approx(
        run(15.0).thrust_N, rel=0.01
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rho_kgm3": 0.0},
        {"rho_kgm3": float("nan")},
        {"speed_mps": -1.0},
        {"soc": 1.5},
        {"soc": -0.1},
        {"k_static": 0.0},
    ],
)
def test_bad_inputs_raise(kwargs):
    with pytest.raises(ValueError):
        run(**kwargs)


# --- quadratic export and the 2026 comparison ---
import numpy as np

from core.propulsion.powertrain import main, thrust_polynomial


def test_polynomial_follows_the_solver():
    poly = thrust_polynomial(MOTOR, TABLE, SIX_S, **AIR)
    speeds = np.linspace(0.0, 20.0, 21)
    fit = poly.c0_N + poly.c1_N_per_mps * speeds + poly.c2_N_per_mps2 * speeds**2
    exact = np.array([run(v).thrust_N for v in speeds])
    assert np.max(abs(fit - exact)) < 0.05 * exact[0]
    assert poly.reference_density_kgm3 == AIR["rho_kgm3"]


def test_command_prints_the_comparison(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "measured" in out
    assert (
        sum(
            line.split()[0] in {"0", "5", "10", "15", "20"}
            for line in out.splitlines()
            if line.split()
        )
        >= 5
    )


def test_command_rejects_a_bad_soc(capsys):
    assert main(["--soc", "2"]) == 1
    assert "error" in capsys.readouterr().err


def test_propeller_driving_the_motor_returns_the_no_load_speed():
    from core.propulsion.prop_data import PropTable

    j = np.array([0.0, 2.0])
    drive = PropTable(  # negative Cp: the propeller delivers power
        diameter_m=0.5,
        rpm=np.array([1000.0, 20000.0]),
        j=(j, j),
        ct=(np.zeros(2), np.zeros(2)),
        cp=(np.full(2, -0.5), np.full(2, -0.5)),
    )
    point = operate(MOTOR, drive, SIX_S, speed_mps=10.0, **AIR)
    ke = 1 / MOTOR.kv_radps_per_V
    assert point.rpm == pytest.approx(voc(SIX_S) / ke * 60 / (2 * math.pi))
    assert point.current_A == pytest.approx(0.0, abs=1e-9)


# --- throttle (ideal ESC) ---
from core.propulsion.powertrain import (
    open_circuit_voltage_V,
    throttle_for_thrust,
)


def test_full_throttle_is_unchanged():
    # Captured before the throttle was added (M3 slice 2).
    for speed, thrust, rpm, amps, watts in (
        (
            0.0,
            63.57742934613391,
            4878.635379916538,
            44.81507670168356,
            1093.1888930864257,
        ),
        (
            10.0,
            50.08953865115037,
            4823.266370102523,
            47.51996237896813,
            1156.8564091090234,
        ),
    ):
        point = run(speed)
        assert point.thrust_N == pytest.approx(thrust, rel=1e-12)
        assert point.rpm == pytest.approx(rpm, rel=1e-12)
        assert point.current_A == pytest.approx(amps, rel=1e-12)
        assert point.power_W == pytest.approx(watts, rel=1e-12)


def test_default_throttle_equals_explicit_one():
    assert run(8.0) == run(8.0, throttle=1.0)


def test_thrust_and_current_rise_with_throttle():
    points = [run(8.0, throttle=d) for d in (0.2, 0.4, 0.6, 0.8, 1.0)]
    for a, b in itertools.pairwise(points):
        assert b.thrust_N > a.thrust_N and b.current_A > a.current_A


def test_zero_throttle_is_all_zeros():
    point = run(8.0, throttle=0.0)
    assert (point.thrust_N, point.rpm, point.current_A, point.power_W) == (0, 0, 0, 0)


def test_throttle_for_thrust_round_trips():
    target = run(8.0, throttle=0.55).thrust_N
    found = throttle_for_thrust(
        MOTOR, TABLE, SIX_S, thrust_N=target, speed_mps=8.0, **AIR
    )
    assert found == pytest.approx(0.55, abs=1e-6)


def test_throttle_for_zero_thrust_is_zero():
    assert (
        throttle_for_thrust(MOTOR, TABLE, SIX_S, thrust_N=0.0, speed_mps=8.0, **AIR)
        == 0.0
    )


@pytest.mark.parametrize("thrust", [-1.0, 1e3])
def test_throttle_for_unreachable_thrust_raises(thrust):
    with pytest.raises(ValueError):
        throttle_for_thrust(MOTOR, TABLE, SIX_S, thrust_N=thrust, speed_mps=8.0, **AIR)


@pytest.mark.parametrize("throttle", [-0.1, 1.1, float("nan")])
def test_bad_throttle_raises(throttle):
    with pytest.raises(ValueError):
        run(8.0, throttle=throttle)


def test_open_circuit_voltage_matches_the_line():
    assert open_circuit_voltage_V(SIX_S, 0.5) == pytest.approx(6 * (3.5 + 0.7 * 0.5))


def test_throttle_for_small_thrust_takes_the_crossing_nearest_full_throttle():
    target = 5.0
    found = throttle_for_thrust(
        MOTOR, TABLE, SIX_S, thrust_N=target, speed_mps=20.0, **AIR
    )
    assert run(20.0, throttle=found).thrust_N == pytest.approx(target, abs=1e-6)
    assert all(run(20.0, throttle=d).thrust_N > target for d in (found + 0.02, 1.0))
