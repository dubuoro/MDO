"""mission_lite: verified by independent recomputation and trends, not validated."""

import math

import pytest
from test_evaluate import REFERENCE
from test_powertrain import MOTOR, SIX_S, TABLE

from core.aerodynamics.polar import drag_coefficient
from core.geometry.parametric import geometry
from core.performance.mission_lite import (
    K_CRUISE,
    LANDING_TIME_S,
    RESERVE_FRACTION,
    mission_lite,
)
from core.performance.takeoff import simulate_takeoff
from core.propulsion.powertrain import (
    open_circuit_voltage_V,
    operate,
    throttle_for_thrust,
)

DATA = REFERENCE
DESIGN = REFERENCE.design
MASS = 12.0
RHO = 1.1081
CLMAX = DATA.wing_lift.clmax
TAKEOFF = simulate_takeoff(
    DESIGN, DATA, mass_kg=MASS, rho_kgm3=RHO, obstacle_height_m=0.9
)


def run(*, data=DATA, battery=SIX_S, **kwargs):
    base = {
        "mass_kg": MASS,
        "rho_kgm3": RHO,
        "takeoff": TAKEOFF,
        "clmax": CLMAX,
    }
    return mission_lite(DESIGN, data, MOTOR, TABLE, battery, **{**base, **kwargs})


def cruise_point(data=DATA):
    shape = geometry(DESIGN)
    weight = MASS * 9.80665
    speed = K_CRUISE * math.sqrt(2 * weight / (RHO * shape.wing_area_m2 * CLMAX))
    q = 0.5 * RHO * speed**2
    cl = weight / (q * shape.wing_area_m2)
    drag = (
        q * shape.wing_area_m2 * drag_coefficient(cl, data.drag.cd0, shape.aspect_ratio)
    )
    d = throttle_for_thrust(
        MOTOR, TABLE, SIX_S, thrust_N=drag, speed_mps=speed, rho_kgm3=RHO
    )
    power = operate(
        MOTOR, TABLE, SIX_S, speed_mps=speed, rho_kgm3=RHO, throttle=d
    ).power_W
    return d, power


def test_cruise_energy_matches_an_independent_recomputation():
    mission = run()
    throttle, power = cruise_point()
    assert mission.cruise_throttle == pytest.approx(throttle, rel=1e-9)
    assert mission.energy_J["cruise"] == pytest.approx(
        power * mission.cruise_time_s, rel=1e-6
    )


def test_phases_sum_to_the_total():
    mission = run()
    assert set(mission.energy_J) == {"takeoff", "climb", "cruise", "landing"}
    assert mission.energy_J["landing"] == 0.0
    expected = sum(mission.energy_J.values()) / 3600 * (1 + RESERVE_FRACTION)
    assert mission.e_req_Wh == pytest.approx(expected)


def test_lower_drag_lowers_the_cruise_energy():
    clean = DATA.model_copy(
        update={"drag": DATA.drag.model_copy(update={"cd0": DATA.drag.cd0 / 2})}
    )
    assert run(data=clean).energy_J["cruise"] < run().energy_J["cruise"]


def test_longer_mission_raises_the_cruise_energy_in_proportion():
    long, short = run(mission_time_s=70.0), run(mission_time_s=40.0)
    ratio = long.energy_J["cruise"] / short.energy_J["cruise"]
    assert ratio == pytest.approx(long.cruise_time_s / short.cruise_time_s, rel=1e-9)


def test_short_mission_clamps_the_cruise_time():
    mission = run(mission_time_s=20.0)
    assert mission.cruise_time_s == 0 and mission.energy_J["cruise"] == 0
    assert mission.e_req_Wh > 0 and math.isfinite(mission.margin)


def test_shrinking_the_battery_flips_the_margin():
    small = SIX_S.model_copy(update={"capacity_Ah": 0.2})
    assert run(battery=small).margin > 0 > run().margin


def test_peak_power_equals_the_static_operating_point():
    static = operate(MOTOR, TABLE, SIX_S, speed_mps=0.0, rho_kgm3=RHO)
    mission = run()
    assert mission.peak_power_W == pytest.approx(static.power_W)
    assert mission.peak_current_A == pytest.approx(static.current_A)
    assert mission.c_rate == pytest.approx(static.current_A / SIX_S.capacity_Ah)


def test_reference_energy_is_a_few_watt_hours():
    assert 1 < run().e_req_Wh < 30


def test_unflyable_cruise_raises():
    with pytest.raises(ValueError):
        run(mass_kg=60.0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mass_kg": float("nan")},
        {"mission_time_s": 0.0},
        {"k_cruise": 1.0},
        {"reserve_fraction": -0.1},
        {"usable_fraction": 1.5},
        {"altitude_m": -5.0},
        {"clmax": 0.0},
    ],
)
def test_bad_inputs_raise(kwargs):
    with pytest.raises(ValueError):
        run(**kwargs)


def test_landing_time_default_is_the_documented_one():
    assert LANDING_TIME_S == 15.0


def test_command_prints_the_four_phases_and_the_margin(capsys):
    from core.performance.mission_lite import main

    assert main([]) == 0
    out = capsys.readouterr().out
    for word in ("takeoff", "climb", "cruise", "landing", "margin", "peak power"):
        assert word in out


def test_command_rejects_a_bad_mission_time(capsys):
    from core.performance.mission_lite import main

    assert main(["--mission-time-s", "0"]) == 1
    assert "error" in capsys.readouterr().err


def test_usable_energy_scales_with_the_usable_fraction():
    mean_voltage = (
        open_circuit_voltage_V(SIX_S, 1.0) + open_circuit_voltage_V(SIX_S, 0.2)
    ) / 2
    assert run().e_usable_Wh == pytest.approx(SIX_S.capacity_Ah * 0.8 * mean_voltage)
    assert run(usable_fraction=0.4).e_usable_Wh < 0.6 * run().e_usable_Wh


def test_zero_reserve_is_allowed():
    plain = run(reserve_fraction=0.0)
    assert plain.e_req_Wh == pytest.approx(sum(plain.energy_J.values()) / 3600)


def test_bad_takeoff_result_raises():
    from dataclasses import replace

    with pytest.raises(ValueError):
        run(takeoff=replace(TAKEOFF, lift_off_speed_mps=0.0))
    with pytest.raises(ValueError):
        run(takeoff=replace(TAKEOFF, ground_time_s=float("nan")))
