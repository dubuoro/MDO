"""Linear flight modes: verified against hand-built matrices and closed-form
approximations, not validated against AVL/XFLR5."""

import math

import numpy as np
import pytest

from core.aerodynamics.stability import lateral_modes, longitudinal_modes


def _block(re: float, im: float) -> np.ndarray:
    return np.array([[re, im], [-im, re]])  # eigenvalues re +- im j


def _blocks(*blocks: np.ndarray) -> np.ndarray:
    size = sum(b.shape[0] for b in blocks)
    out, i = np.zeros((size, size)), 0
    for b in blocks:
        out[i : i + b.shape[0], i : i + b.shape[0]] = b
        i += b.shape[0]
    return out


def test_longitudinal_modes_are_told_apart_by_magnitude():
    modes = longitudinal_modes(_blocks(_block(-0.05, 0.4), _block(-2.0, 5.0)))
    sp, ph = modes["short_period"], modes["phugoid"]
    assert sp.omega_n_radps == pytest.approx(math.sqrt(29), abs=1e-9)
    assert sp.zeta == pytest.approx(2 / math.sqrt(29), abs=1e-9)
    assert ph.omega_n_radps == pytest.approx(math.hypot(0.05, 0.4), abs=1e-9)
    assert ph.zeta == pytest.approx(0.05 / math.hypot(0.05, 0.4), abs=1e-9)


def test_lateral_modes_split_pair_roll_and_spiral():
    modes = lateral_modes(_blocks(_block(-1.0, 4.0), np.diag([-8.0, 0.02])))
    assert modes["dutch_roll"].zeta == pytest.approx(1 / math.sqrt(17), abs=1e-9)
    assert modes["roll"].omega_n_radps == pytest.approx(8.0)
    assert modes["roll"].zeta == 1.0
    assert modes["spiral"].time_to_double_s == pytest.approx(math.log(2) / 0.02)
    assert modes["spiral"].zeta == -1.0


def test_stable_spiral_never_doubles():
    modes = lateral_modes(_blocks(_block(-1.0, 4.0), np.diag([-8.0, -0.02])))
    assert modes["spiral"].time_to_double_s == math.inf


def test_all_real_longitudinal_roots_are_still_classified():
    modes = longitudinal_modes(np.diag([-9.0, -6.0, -0.2, -0.1]))
    assert modes["short_period"].omega_n_radps > modes["phugoid"].omega_n_radps
    assert all(math.isfinite(m.zeta) for m in modes.values())


def test_bad_matrix_is_rejected():
    with pytest.raises(ValueError):
        longitudinal_modes(np.zeros((3, 3)))
    with pytest.raises(ValueError):
        lateral_modes(np.full((4, 4), np.nan))


# --- derivatives from the VLM (needs the reference design) ---
from test_evaluate import REFERENCE

from core.aerodynamics.aero_model import analyze
from core.aerodynamics.stability import derivatives

DESIGN = REFERENCE.design
AIR = {"speed_mps": 13.0, "rho_kgm3": 1.16, "temp_K": 300.0}
X_NP = analyze(DESIGN, **AIR).x_np_m
ALPHA = math.radians(4.0)


def test_pitch_stiffness_changes_sign_across_the_neutral_point():
    assert derivatives(DESIGN, x_cg_m=X_NP - 0.05, alpha_rad=ALPHA)["Cma"] < 0
    assert derivatives(DESIGN, x_cg_m=X_NP + 0.05, alpha_rad=ALPHA)["Cma"] > 0


def test_lift_slope_matches_the_l1_model():
    d = derivatives(DESIGN, x_cg_m=X_NP - 0.05, alpha_rad=ALPHA)
    assert abs(d["CLa"] / analyze(DESIGN, **AIR).cl_alpha_per_rad - 1) < 0.10


def test_fin_gives_directional_stiffness():
    small = DESIGN.model_copy(update={"vtail_area_m2": DESIGN.vtail_area_m2 / 2})
    full = derivatives(DESIGN, x_cg_m=X_NP - 0.05, alpha_rad=ALPHA)["Cnb"]
    half = derivatives(small, x_cg_m=X_NP - 0.05, alpha_rad=ALPHA)["Cnb"]
    assert full > half and full > 0


def test_rate_derivatives_damp():
    d = derivatives(DESIGN, x_cg_m=X_NP - 0.05, alpha_rad=ALPHA)
    assert d["Clp"] < 0 and d["Cmq"] < 0 and d["Cnr"] < 0


# --- modes of the reference design ---
from core.aerodynamics.stability import Inertia, stability_modes
from core.geometry.parametric import geometry

SHAPE = geometry(DESIGN)
Q = 0.5 * AIR["rho_kgm3"] * AIR["speed_mps"] ** 2
MASS = 0.8 * Q * SHAPE.wing_area_m2 / 9.80665  # CL trim 0.8
RADIUS = 0.3 * DESIGN.span_m
INERTIA = Inertia(
    MASS * (0.25 * DESIGN.span_m) ** 2,
    MASS * RADIUS**2,
    MASS * (0.4 * DESIGN.span_m) ** 2,
)
STABLE_CG = X_NP - 0.1 * SHAPE.mac_m


def _modes(
    design=DESIGN, *, x_cg_m=STABLE_CG, inertia=INERTIA, mass_kg=MASS, speed_mps=13.0
):
    return stability_modes(
        design,
        mass_kg=mass_kg,
        inertia=inertia,
        speed_mps=speed_mps,
        rho_kgm3=AIR["rho_kgm3"],
        temp_K=AIR["temp_K"],
        x_cg_m=x_cg_m,
    )


def test_short_period_matches_the_closed_form_approximation():
    modes = _modes()
    d = derivatives(DESIGN, x_cg_m=STABLE_CG, alpha_rad=modes.alpha_trim_rad)
    u = AIR["speed_mps"]
    k = Q * SHAPE.wing_area_m2
    m, c = MASS, SHAPE.mac_m
    zw = -(d["CLa"] + d["CD"]) * k / (m * u)
    mw = d["Cma"] * k * c / (INERTIA.iyy_kgm2 * u)
    mq = d["Cmq"] * k * c**2 / (2 * INERTIA.iyy_kgm2 * u)
    omega = math.sqrt(zw * mq - mw * u)  # Zq and Mwdot neglected
    assert modes.longitudinal["short_period"].omega_n_radps == pytest.approx(
        omega, rel=0.15
    )
    assert modes.longitudinal["short_period"].zeta > 0


def test_all_modes_are_stable_with_a_forward_cg():
    modes = _modes()
    assert modes.cl_trim == pytest.approx(0.8)
    for mode in (*modes.longitudinal.values(), *modes.lateral.values()):
        assert math.isfinite(mode.omega_n_radps) and math.isfinite(mode.zeta)
    assert modes.longitudinal["short_period"].eigenvalue.real < 0
    assert modes.lateral["dutch_roll"].eigenvalue.real < 0
    assert modes.lateral["roll"].eigenvalue.real < 0


def test_cg_behind_the_neutral_point_is_unstable_in_pitch():
    modes = _modes(x_cg_m=X_NP + 0.05)
    assert max(m.eigenvalue.real for m in modes.longitudinal.values()) > 0


def test_more_pitch_inertia_lowers_the_short_period_frequency():
    heavy = Inertia(INERTIA.ixx_kgm2, 2 * INERTIA.iyy_kgm2, INERTIA.izz_kgm2)
    assert (
        _modes(inertia=heavy).longitudinal["short_period"].omega_n_radps
        < _modes().longitudinal["short_period"].omega_n_radps
    )


def test_smaller_fin_lowers_the_dutch_roll_frequency():
    small = DESIGN.model_copy(update={"vtail_area_m2": DESIGN.vtail_area_m2 / 2})
    assert (
        _modes(small).lateral["dutch_roll"].omega_n_radps
        < _modes().lateral["dutch_roll"].omega_n_radps
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"speed_mps": 0.0},
        {"mass_kg": -1.0},
        {"inertia": Inertia(1.0, 1.0, 1.0, ixz_kgm2=2.0)},
        {"inertia": Inertia(0.0, 1.0, 1.0)},
    ],
)
def test_bad_inputs_raise_value_error(kwargs):
    with pytest.raises(ValueError):
        _modes(**kwargs)


def test_trim_beyond_the_polar_raises_aero_failure():
    from core.aerodynamics.aero_model import AeroFailure

    with pytest.raises(AeroFailure):
        _modes(mass_kg=10 * MASS)


def test_command_prints_the_five_modes(capsys):
    from core.aerodynamics.stability import main

    assert main([]) == 0
    out = capsys.readouterr().out
    for name in ("short_period", "phugoid", "dutch_roll", "roll", "spiral"):
        assert name in out


def test_command_rejects_zero_speed(capsys):
    from core.aerodynamics.stability import main

    assert main(["--speed-mps", "0"]) == 1
    assert "error" in capsys.readouterr().err


def test_a_tiny_fin_still_returns_every_mode():
    tiny = DESIGN.model_copy(update={"vtail_area_m2": 0.001})
    modes = _modes(tiny)
    assert set(modes.lateral) == {"dutch_roll", "roll", "spiral"}
    assert all(math.isfinite(m.zeta) for m in modes.lateral.values())


def test_fuselage_shift_softens_pitch_stiffness():
    shifted = stability_modes(
        DESIGN,
        mass_kg=MASS,
        inertia=INERTIA,
        speed_mps=13.0,
        rho_kgm3=AIR["rho_kgm3"],
        temp_K=AIR["temp_K"],
        x_cg_m=STABLE_CG,
        fuselage_np_shift=0.05,
    )
    assert (
        shifted.longitudinal["short_period"].omega_n_radps
        < _modes().longitudinal["short_period"].omega_n_radps
    )


def test_two_complex_pairs_report_the_slower_pair_as_roll_and_spiral():
    modes = lateral_modes(_blocks(_block(-1.0, 4.0), _block(-0.1, 0.5)))
    assert modes["dutch_roll"].omega_n_radps == pytest.approx(math.hypot(1.0, 4.0))
    assert modes["roll"].eigenvalue == modes["spiral"].eigenvalue


# --- deferred review items ---
from core.aerodynamics.stability import (
    _lateral_matrix,
    _longitudinal_matrix,
)


def test_neutral_real_root_has_zero_damping():
    modes = lateral_modes(_blocks(_block(-1.0, 4.0), np.diag([-8.0, 0.0])))
    assert modes["spiral"].zeta == 0.0


def test_longitudinal_pair_plus_two_reals_reports_the_least_stable_real_root():
    # fast pair, one unstable and one stable real root: the unstable one must show
    modes = longitudinal_modes(_blocks(_block(-2.0, 5.0), np.diag([3.0, -0.1])))
    assert modes["short_period"].eigenvalue.imag > 0
    assert modes["phugoid"].eigenvalue.real == pytest.approx(3.0)


@pytest.mark.parametrize("field", ["mass_kg", "speed_mps", "rho_kgm3", "x_cg_m"])
def test_nan_input_is_a_value_error(field):
    with pytest.raises(ValueError, match="finite"):
        stability_modes(
            DESIGN,
            **{
                "mass_kg": MASS,
                "inertia": INERTIA,
                "speed_mps": 13.0,
                "rho_kgm3": 1.16,
                "temp_K": 300.0,
                "x_cg_m": STABLE_CG,
                field: float("nan"),
            },
        )


def test_phugoid_follows_lanchester_when_pitch_is_stiff():
    # Stiff pitch with a short Mq/Mw arm and no drag: omega_ph -> sqrt(2) g / U
    d = {"CL": 0.8, "CDa": 0.0, "CLa": 5.0, "CLq": 0.0, "Cma": -5.0, "Cmq": -2.0}
    u = 13.0
    matrix = _longitudinal_matrix(d, cd=0.0, k=90.0, m=8.0, c=0.4, iyy=0.05, u=u)
    phugoid = longitudinal_modes(matrix)["phugoid"]
    assert phugoid.omega_n_radps == pytest.approx(math.sqrt(2) * 9.80665 / u, rel=0.1)


def test_product_of_inertia_couples_roll_and_yaw_accelerations():
    d = dict.fromkeys(("CYb", "CYp", "CYr", "Clb", "Clr", "Cnb", "Cnp", "Cnr"), 0.0)
    d["Clp"] = -0.4
    k, b, u = 90.0, 3.0, 13.0
    inertia = Inertia(2.0, 3.0, 4.0, ixz_kgm2=0.5)
    matrix = _lateral_matrix(d, k=k, m=8.0, b=b, inertia=inertia, u=u)
    lp = -0.4 * k * b**2 / (2 * u)
    det = 2.0 * 4.0 - 0.5**2
    assert matrix[1, 1] == pytest.approx(lp * 4.0 / det)  # roll acceleration per p
    assert matrix[2, 1] == pytest.approx(lp * 0.5 / det)  # yaw acceleration per p
