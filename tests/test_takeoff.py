"""Take-off model: analytical cases, the 2026 team method and physical trends."""

import math
from pathlib import Path

import pytest

from core.aircraft_data import load_aircraft_data
from core.environment.atmosphere import air_density_kgm3, isa_pressure_Pa
from core.performance.takeoff import simulate_takeoff, takeoff_kernel

DATA = Path(__file__).parents[1] / "data"
REFERENCE = load_aircraft_data(DATA / "reference_dummy" / "model.toml")
TEAM = load_aircraft_data(DATA / "history" / "2026.toml")
G = 9.81

# Frictionless, liftless aircraft with constant thrust: a = T/m.
SIMPLE = {
    "mass_kg": 10.0,
    "rho_kgm3": 1.2,
    "wing_area_m2": 1.0,
    "cl_max": 2.0,
    "cl_ground": 0.0,
    "cd_ground": 0.0,
    "cl_transition": 1.5,
    "cd_transition": 0.0,
    "thrust_c0_N": 40.0,
    "thrust_c1": 0.0,
    "thrust_c2": 0.0,
    "thrust_scale": 1.0,
    "friction": 0.0,
    "headwind_mps": 0.0,
    "obstacle_m": 0.9,
}
LIFT_OFF_MPS = 1.1 * math.sqrt(2 * 10 * G / (1.2 * 1.0 * 2.0))


def kernel(**changes):
    names = ("total", "roll", "time", "v_lof", "gamma")
    return dict(zip(names, takeoff_kernel(**{**SIMPLE, **changes}), strict=True))


@pytest.mark.parametrize("headwind", [0.0, 2.0, -2.0])
def test_constant_acceleration(headwind):
    result = kernel(headwind_mps=headwind)
    gained = LIFT_OFF_MPS - headwind
    assert result["v_lof"] == pytest.approx(LIFT_OFF_MPS)
    assert result["time"] == pytest.approx(gained / 4.0, rel=1e-6)
    assert result["roll"] == pytest.approx(gained**2 / 8.0, rel=1e-6)


def test_quadratic_drag():
    cd = 0.5
    drag_per_speed_squared = 0.5 * 1.2 * 1.0 * cd
    expected = (10.0 / (2 * drag_per_speed_squared)) * math.log(
        40.0 / (40.0 - drag_per_speed_squared * LIFT_OFF_MPS**2)
    )
    assert kernel(cd_ground=cd)["roll"] == pytest.approx(expected, rel=1e-4)


def test_low_obstacle_is_cleared_on_the_transition_arc():
    result = kernel(obstacle_m=0.1)
    speed = 1.15 / 1.1 * LIFT_OFF_MPS
    radius = speed**2 / (G * 0.19)
    arc = math.sqrt(radius**2 - (radius - 0.1) ** 2)
    rotation = LIFT_OFF_MPS * 1.0
    assert result["total"] == pytest.approx(result["roll"] + rotation + arc)


@pytest.mark.parametrize(
    "change",
    [{"thrust_c0_N": 0.0}, {"friction": 0.5}, {"cd_transition": 1.0}],
    ids=["no thrust", "friction above thrust", "no climb"],
)
def test_a_take_off_that_cannot_happen_is_infinite(change):
    assert kernel(**change)["total"] == math.inf


def test_reproduces_the_2026_team_method():
    """Performance report, pp. 17-20. It omits both drag coefficients: the ground one
    (0.1150) was fitted to its ground roll and the transition one (0.3205) to its
    climb angle. Its transition radius (65.21 m, formula gives 67.3 m) explains the
    0.06 m left in the total."""
    result = kernel(
        mass_kg=13.24,
        rho_kgm3=1.1081,
        wing_area_m2=1.1,
        cl_max=2.2446,
        cl_ground=0.8667,
        cd_ground=0.1150,
        cl_transition=1.85,
        cd_transition=0.3205,
        thrust_c0_N=41.079,
        thrust_c1=-0.688,
        thrust_c2=-0.0271,
        friction=0.014,
    )
    assert result["v_lof"] == pytest.approx(10.72, abs=0.01)
    assert result["roll"] == pytest.approx(26.74, abs=0.05)
    assert result["time"] == pytest.approx(4.54, abs=0.01)
    assert math.degrees(result["gamma"]) == pytest.approx(3.30, abs=0.02)
    assert result["total"] == pytest.approx(54.94, abs=0.1)


def run(data=REFERENCE, mass_kg=12.0, rho_kgm3=1.1, design=None, **options):
    return simulate_takeoff(
        design or data.design,
        data,
        mass_kg=mass_kg,
        rho_kgm3=rho_kgm3,
        obstacle_height_m=0.9,
        **options,
    )


def hot_density():
    return float(air_density_kgm3(307.15, 0.75, isa_pressure_Pa(600.0)))


@pytest.mark.parametrize(
    "worse",
    [
        {"mass_kg": 13.0},
        {"rho_kgm3": 1.0},
        {"headwind_mps": -1.0},
        {"thrust_factor": 0.9},
        {"friction": 0.05},
    ],
    ids=["heavier", "thinner air", "tailwind", "less thrust", "more friction"],
)
def test_distance_grows_when_conditions_worsen(worse):
    assert run(**worse).distance_m > run().distance_m


def test_distance_shrinks_with_headwind_and_grows_with_temperature():
    assert run(headwind_mps=2.0).distance_m < run().distance_m
    cold = float(air_density_kgm3(291.15, 0.5, isa_pressure_Pa(600.0)))
    assert run(rho_kgm3=hot_density()).distance_m > run(rho_kgm3=cold).distance_m


def test_wing_incidence_changes_the_ground_roll():
    steeper = type(REFERENCE.design).model_validate(
        {**REFERENCE.design.model_dump(), "wing_incidence_rad": math.radians(3)}
    )
    assert run(design=steeper).ground_roll_m != pytest.approx(run().ground_roll_m)


def test_team_aircraft_with_the_project_polar():
    """Same method, but drag from the project's polar and CLmax from the tunnel."""
    result = run(TEAM, mass_kg=13.24, rho_kgm3=1.1081)
    assert result.distance_m == pytest.approx(54.94, rel=0.06)


def test_thrust_curve_without_reference_density_is_refused():
    thrust = TEAM.thrust.model_copy(
        update={
            "reference_density_kgm3": None,
            "todo_confirmar": ("reference_density_kgm3",),
        }
    )
    with pytest.raises(ValueError, match="reference density"):
        run(TEAM.model_copy(update={"thrust": thrust}), mass_kg=13.24)
