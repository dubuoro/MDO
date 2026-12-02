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
from test_evaluate import REFERENCE  # noqa: E402

from core.aerodynamics.aero_model import analyze  # noqa: E402
from core.aerodynamics.stability import derivatives  # noqa: E402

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
