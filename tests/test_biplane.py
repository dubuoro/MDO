"""Biplane in the L1 model: verified against limits and theorems, not validated."""

import math

import pytest
from pydantic import ValidationError
from test_evaluate import REFERENCE, SCENARIOS, SETUP

from core.evaluate import evaluate
from core.geometry.parametric import geometry
from core.schemas import AircraftDesign

MONO = REFERENCE.design
LOWER = {
    "lower_span_m": 1.6,
    "lower_chord_m": 0.35,
    "gap_m": 0.30,
    "stagger_m": 0.0,
    "decalage_rad": 0.0,
}


def biplane(**changes) -> AircraftDesign:
    return AircraftDesign.model_validate(
        {**MONO.model_dump(), "topology": "biplane", **LOWER, **changes}
    )


@pytest.mark.parametrize("missing", list(LOWER))
def test_biplane_needs_every_lower_wing_field(missing):
    data = {**MONO.model_dump(), "topology": "biplane", **LOWER, missing: None}
    with pytest.raises(ValidationError):
        AircraftDesign.model_validate(data)


def test_monoplane_rejects_lower_wing_fields():
    with pytest.raises(ValidationError):
        AircraftDesign.model_validate({**MONO.model_dump(), "gap_m": 0.3})


@pytest.mark.parametrize(
    "changes", [{"gap_m": 0.0}, {"lower_span_m": -1.0}, {"lower_chord_m": 0.0}]
)
def test_gap_span_and_chord_must_be_positive(changes):
    with pytest.raises(ValidationError):
        biplane(**changes)


def test_decalage_degrees_convert():
    data = {k: v for k, v in biplane().model_dump().items() if k != "decalage_rad"}
    design = AircraftDesign.model_validate({**data, "decalage_deg": 2.0})
    assert design.decalage_rad == pytest.approx(math.radians(2.0))


def test_biplane_geometry_sums_both_wings():
    upper, both = geometry(MONO), geometry(biplane())
    lower_area = LOWER["lower_span_m"] * LOWER["lower_chord_m"]
    assert both.wing_area_m2 == pytest.approx(upper.wing_area_m2 + lower_area)
    expected_mac = (upper.wing_area_m2 * upper.mac_m + lower_area * 0.35) / (
        upper.wing_area_m2 + lower_area
    )
    assert both.mac_m == pytest.approx(expected_mac)
    assert both.aspect_ratio == pytest.approx(MONO.span_m**2 / both.wing_area_m2)


def test_monoplane_geometry_is_unchanged():
    shape = geometry(MONO)
    assert shape.wing_area_m2 == pytest.approx(0.91, rel=1e-12)
    assert shape.mac_m == pytest.approx(0.46043956043956047, rel=1e-12)
    assert shape.aspect_ratio == pytest.approx(4.395604395604395, rel=1e-12)
    assert shape.htail_volume == pytest.approx(0.6873508353221955, rel=1e-12)
    assert shape.vtail_volume == pytest.approx(0.07912087912087912, rel=1e-12)


@pytest.mark.parametrize("fidelity", ["L0", "L1"])
def test_evaluate_refuses_a_biplane(fidelity):
    with pytest.raises(NotImplementedError, match="biplane"):
        evaluate(biplane(), SCENARIOS, fidelity, setup=SETUP)


# --- L1 aerodynamics of the biplane ---
import numpy as np

from core.aerodynamics import aero_database
from core.aerodynamics.aero_model import AeroFailure, analyze

AIR = {"speed_mps": 13.0, "rho_kgm3": 1.16, "temp_K": 300.0}


def alone(span_m: float, chord_m: float) -> AircraftDesign:
    """A rectangular monoplane of the given wing with the reference tail."""
    return AircraftDesign.model_validate(
        {
            **MONO.model_dump(),
            "span_m": span_m,
            "root_chord_m": chord_m,
            "tip_chord_m": chord_m,
            "rect_fraction": 1.0,
        }
    )


def test_biplane_analyze_is_finite_and_adds_lift_over_the_upper_wing():
    result = analyze(biplane(), **AIR)
    for value in (
        result.cl_alpha_per_rad,
        result.alpha_zero_lift_rad,
        result.cl_max,
        result.x_np_m,
        result.oswald_efficiency,
        result.min_tip_reynolds,
    ):
        assert math.isfinite(value)
    upper = analyze(MONO, **AIR)
    assert result.cl_alpha_per_rad * geometry(biplane()).wing_area_m2 > (
        upper.cl_alpha_per_rad * geometry(MONO).wing_area_m2
    )
    assert result.min_tip_reynolds == pytest.approx(
        AIR["rho_kgm3"]
        * AIR["speed_mps"]
        * min(MONO.tip_chord_m, LOWER["lower_chord_m"])
        / 1.85e-5,
        rel=0.05,
    )


def test_far_lower_wing_decouples():
    # A small tail keeps its (shared) lift out of the sum: total ~ upper + lower.
    def lift_slope(design) -> float:
        small = design.model_copy(update={"htail_area_m2": 0.01})
        return analyze(small, **AIR).cl_alpha_per_rad * geometry(small).wing_area_m2

    far = biplane(gap_m=10 * MONO.span_m)
    lower = alone(LOWER["lower_span_m"], LOWER["lower_chord_m"])
    assert lift_slope(far) == pytest.approx(
        lift_slope(MONO) + lift_slope(lower), rel=0.05
    )


def test_munks_stagger_theorem():
    # M. Munk, NACA Report 151 (1923): induced drag at a given lift does not change
    # when a wing slides along the flight direction.
    e0 = analyze(biplane(stagger_m=0.0), **AIR).oswald_efficiency
    e1 = analyze(biplane(stagger_m=0.15), **AIR).oswald_efficiency
    assert e1 == pytest.approx(e0, rel=0.05)


def test_stall_angle_falls_as_decalage_grows():
    # The upper wing root is the limiter here: more incidence on it stalls it earlier,
    # and a more loaded lower wing unloads it by interference. Measured: 0.405, 0.396,
    # 0.387 rad at decalage -0.05, 0, +0.05.
    stall = [
        analyze(biplane(decalage_rad=d), **AIR).alpha_stall_rad
        for d in (-0.05, 0.0, 0.05)
    ]
    assert stall[0] > stall[1] > stall[2]


def test_wider_lower_wing_and_high_incidence_stay_finite():
    result = analyze(biplane(lower_span_m=1.2 * MONO.span_m, decalage_rad=-0.1), **AIR)
    assert all(
        np.isfinite(v) for v in (result.cl_max, result.x_np_m, result.cl_alpha_per_rad)
    )


def test_lower_wing_behind_the_tail_raises_aero_failure():
    with pytest.raises(AeroFailure):
        analyze(biplane(stagger_m=MONO.tail_arm_m + 0.5), **AIR)


def test_cache_key_changes_with_the_gap():
    assert aero_database._key(biplane(gap_m=0.3)) != aero_database._key(
        biplane(gap_m=0.4)
    )


def test_stability_derivatives_work_on_a_biplane():
    from core.aerodynamics.stability import derivatives

    d = derivatives(
        biplane(), x_cg_m=analyze(biplane(), **AIR).x_np_m - 0.05, alpha_rad=0.05
    )
    assert all(math.isfinite(v) for v in d.values()) and d["Cma"] < 0


@pytest.mark.parametrize(
    "changes", [{"gap_m": 0.30}, {"gap_m": 0.03}, {"gap_m": 0.05, "decalage_rad": 0.17}]
)
def test_lower_wing_panels_are_told_apart_at_any_gap(changes):
    # 6 x 8 panels per segment and side: the lower wing has one segment, the upper two
    import aerosandbox as asb

    from core.aerodynamics import aero_model

    design = biplane(**changes)
    shape = geometry(design)
    airplane, tail_start = aero_model._airplane(
        design, shape.mac_m, shape.wing_area_m2, design.root_chord_m / 4
    )
    vlm = asb.VortexLatticeMethod(
        airplane,
        asb.OperatingPoint(velocity=13.0, alpha=4.0),
        spanwise_resolution=aero_model._SPAN_PANELS,
        chordwise_resolution=aero_model._CHORD_PANELS,
    )
    vlm.run()  # builds the mesh
    upper, lower, tail = aero_model._panel_masks(design, vlm, tail_start)
    assert (upper.sum(), lower.sum()) == (192, 96)
    assert vlm.vortex_centers[lower, 2].mean() < vlm.vortex_centers[upper, 2].mean()
    assert tail.sum() == len(tail) - 288


def test_analytical_neutral_point_refuses_a_biplane():
    from core.aerodynamics.np_estimate import neutral_point

    with pytest.raises(NotImplementedError):
        neutral_point(biplane(), SETUP.data.stability)


def test_positive_stagger_puts_the_lower_quarter_chord_aft():
    from core.aerodynamics.aero_model import _airplane

    def lower_quarter_chord_x(stagger_m: float) -> float:
        design = biplane(stagger_m=stagger_m)
        shape = geometry(design)
        airplane, _ = _airplane(design, shape.mac_m, shape.wing_area_m2, 0.0)
        section = airplane.wings[1].xsecs[0]
        return section.xyz_le[0] + section.chord / 4

    assert lower_quarter_chord_x(0.2) - lower_quarter_chord_x(0.0) == pytest.approx(0.2)
    assert lower_quarter_chord_x(0.0) == pytest.approx(MONO.root_chord_m / 4)


def test_munks_theorem_holds_over_a_wide_stagger_range():
    e = [
        analyze(biplane(stagger_m=s), **AIR).oswald_efficiency for s in (-0.5, 0.0, 0.5)
    ]
    assert max(e) / min(e) - 1 < 0.05
