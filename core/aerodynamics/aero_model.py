"""L1 aerodynamics of the monoplane: VLM for the lift distribution and moments,
NeuralFoil section polars for viscous drag and section stall.

x is measured from the wing root leading edge, positive aft, as at L0.
Equations, assumptions and limits: docs/models/aerodynamics_l1.md.
"""

import math
from dataclasses import dataclass

import aerosandbox as asb
import numpy as np

from core.geometry.parametric import geometry
from core.schemas import AircraftDesign

# Provisional airfoils: the wing's was named by the engineer on 2026-12-02 ("start
# with the Selig 1223"), the tail's is a symmetric default. TODO_CONFIRM (ASSUMPTIONS #36).
WING_AIRFOIL = "s1223"
TAIL_AIRFOIL = "naca0012"
N_CRIT = 7  # covered wing, spec range 5-7
MODEL_SIZE = "medium"
_SWEEP_DEG = np.arange(-8.0, 26.1, 1.0)  # section polar sweep
_MIN_SECTION = 0.1
_SPAN_PANELS, _CHORD_PANELS = 6, 8  # per wing section, same for the tail
_ALPHAS_DEG = (-2.0, 2.0, 6.0, 10.0, 14.0)
_VLM_SPEED_MPS = 13.0  # inviscid: the lift distribution does not depend on it
_SUTHERLAND = (1.716e-5, 273.15, 110.4)


class AeroFailure(Exception):
    """The VLM returned a non-physical result (ill-conditioned geometry)."""


@dataclass(frozen=True)
class AeroResult:
    cl_alpha_per_rad: float
    alpha_zero_lift_rad: float
    cl_max: float  # wing alone, at the first section to reach its 2D clmax
    alpha_stall_rad: float
    stall_y_m: float  # spanwise station of that section
    x_np_m: float  # neutral point, fuselage shift applied
    # Polar over `alpha_rad`: lift, total drag (induced + section profile), moment
    # about the wing aerodynamic centre. Profile drag of wing and tail only.
    alpha_rad: tuple[float, ...]
    cl: tuple[float, ...]
    cd: tuple[float, ...]
    cm: tuple[float, ...]
    oswald_efficiency: float  # from the induced drag of the VLM at mid lift
    min_tip_reynolds: float  # wing tip chord


def _viscosity_Pas(temp_K: float) -> float:
    mu0, t0, s = _SUTHERLAND
    return mu0 * (temp_K / t0) ** 1.5 * (t0 + s) / (temp_K + s)


def _wing_stations(design: AircraftDesign) -> list[tuple[float, float]]:
    """(y, chord) of the wing sections: root, end of the rectangular part, tip.

    A section shorter than _MIN_SECTION of the semi-span makes the VLM panels so thin
    that the system is ill-conditioned, so the break is moved to that limit."""
    root, tip, semi = design.root_chord_m, design.tip_chord_m, design.span_m / 2
    if design.rect_fraction == 1:
        return [(0.0, root), (semi, root)]
    fraction = min(max(design.rect_fraction, _MIN_SECTION), 1 - _MIN_SECTION)
    if design.rect_fraction == 0:
        return [(0.0, root), (semi, tip)]
    y_break = fraction * semi
    taper = (y_break - design.rect_fraction * semi) / (
        semi - design.rect_fraction * semi
    )
    chord = root + (tip - root) * max(taper, 0.0)  # on the true planform
    return [(0.0, root), (y_break, chord), (semi, tip)]


def _airplane(design: AircraftDesign, mac_m: float, area_m2: float, x_ref_m: float):
    wing_foil, tail_foil = asb.Airfoil(WING_AIRFOIL), asb.Airfoil(TAIL_AIRFOIL)
    root = design.root_chord_m
    twist = math.degrees(design.wing_incidence_rad)
    stations = _wing_stations(design)
    # Straight quarter-chord line, as at L0.
    sections = [
        asb.WingXSec(
            xyz_le=[(root - chord) / 4, y, 0.0],
            chord=chord,
            twist=twist,
            airfoil=wing_foil,
        )
        for y, chord in stations
    ]
    wing = asb.Wing(name="wing", symmetric=True, xsecs=sections)
    tail_span = math.sqrt(design.htail_aspect_ratio * design.htail_area_m2)
    tail_chord = design.htail_area_m2 / tail_span
    x_tail = root / 4 + design.tail_arm_m - tail_chord / 4
    wings = [wing]
    if design.topology == "biplane":
        chord = design.lower_chord_m
        # Quarter chords are `stagger_m` apart, the upper wing's ahead when positive.
        x_le = root / 4 + design.stagger_m - chord / 4
        if x_le + chord >= x_tail:
            raise AeroFailure("the lower wing reaches the horizontal tail")
        lower_twist = math.degrees(design.wing_incidence_rad - design.decalage_rad)
        wings.append(
            asb.Wing(
                name="lower",
                symmetric=True,
                xsecs=[
                    asb.WingXSec(
                        xyz_le=[x_le, y, -design.gap_m],
                        chord=chord,
                        twist=lower_twist,
                        airfoil=wing_foil,
                    )
                    for y in (0.0, design.lower_span_m / 2)
                ],
            )
        )
    tail = asb.Wing(
        name="htail",
        symmetric=True,
        xsecs=[
            asb.WingXSec(xyz_le=[x_tail, y, 0.0], chord=tail_chord, airfoil=tail_foil)
            for y in (0.0, tail_span / 2)
        ],
    )
    return asb.Airplane(
        wings=[*wings, tail],
        xyz_ref=[x_ref_m, 0.0, 0.0],
        c_ref=mac_m,
        s_ref=area_m2,
        b_ref=design.span_m,
    ), x_tail - 1e-9


def _section_polar(airfoil: str, reynolds: float) -> tuple[np.ndarray, ...]:
    """(alpha, cl, cd) up to the lift maximum of the section."""
    out = asb.Airfoil(airfoil).get_aero_from_neuralfoil(
        alpha=_SWEEP_DEG,
        Re=reynolds,
        mach=0.0,
        n_crit=N_CRIT,
        model_size=MODEL_SIZE,
    )
    top = int(np.argmax(out["CL"]))
    return _SWEEP_DEG[: top + 1], out["CL"][: top + 1], out["CD"][: top + 1]


def _strips(vlm, op, mask: np.ndarray):
    """Per spanwise strip of the selected panels: (y, lift / q, area)."""
    lift_dir = -np.array(op.convert_axes(0, 0, 1, from_axes="wind", to_axes="geometry"))
    force = vlm.forces_geometry[mask] @ lift_dir / op.dynamic_pressure()
    y = np.round(vlm.vortex_centers[mask, 1], 6)
    area = vlm.areas[mask]
    stations = np.unique(y)
    return (
        stations,
        np.array([force[y == t].sum() for t in stations]),
        np.array([area[y == t].sum() for t in stations]),
    )


def _panel_masks(design, vlm, tail_start) -> list[np.ndarray]:
    """Panel masks of the upper wing, the lower wing (biplane only) and the tail.

    The VLM meshes the wings in `airplane.wings` order, both sides of each segment, so
    ownership is by index; labelling by height fails at small gaps or large twist."""
    on_wing = vlm.vortex_centers[:, 0] < tail_start
    if design.topology != "biplane":
        return [on_wing, ~on_wing]
    per_segment = 2 * _SPAN_PANELS * _CHORD_PANELS
    n_upper = (len(_wing_stations(design)) - 1) * per_segment
    index = np.arange(len(on_wing))
    upper = index < n_upper
    lower = (index >= n_upper) & (index < n_upper + per_segment)
    if not np.array_equal(upper | lower, on_wing):
        raise AeroFailure("panel ownership does not match the VLM mesh")
    return [upper, lower, ~on_wing]


def _inviscid(design, airplane, tail_start):
    """VLM at every alpha: (CL, Cm, induced CD, strips), strips being the upper wing,
    the lower wing (biplane only) and the tail, each strip as (y, cl, area). Independent of speed and density."""
    rows = []
    for alpha_deg in _ALPHAS_DEG:
        op = asb.OperatingPoint(velocity=_VLM_SPEED_MPS, alpha=alpha_deg)
        vlm = asb.VortexLatticeMethod(
            airplane,
            op,
            spanwise_resolution=_SPAN_PANELS,
            chordwise_resolution=_CHORD_PANELS,
        )
        result = vlm.run()
        masks = _panel_masks(design, vlm, tail_start)
        strips = []
        for mask in masks:
            y, lift, area = _strips(vlm, op, mask)
            strips.append((y, lift / area, area))
        rows.append((result["CL"], result["Cm"], result["CD"], strips))
    return rows


def analyze(design: AircraftDesign, **conditions) -> AeroResult:
    return analyze_speeds(
        design, speeds_mps=(conditions.pop("speed_mps"),), **conditions
    )[0]


def analyze_speeds(
    design: AircraftDesign,
    *,
    speeds_mps: tuple[float, ...],
    rho_kgm3: float,
    temp_K: float,
    fuselage_np_shift: float = 0.0,
) -> list[AeroResult]:
    """One result per speed; the VLM runs once and only the section polars repeat."""
    shape = geometry(design)
    mac, area = shape.mac_m, shape.wing_area_m2
    mu = _viscosity_Pas(temp_K)
    x_ref = design.root_chord_m / 4  # wing aerodynamic centre
    airplane, tail_start = _airplane(design, mac, area, x_ref)
    wing_y, wing_chord = zip(*_wing_stations(design), strict=True)
    tail_chord = design.htail_area_m2 / math.sqrt(
        design.htail_aspect_ratio * design.htail_area_m2
    )
    rows = _inviscid(design, airplane, tail_start)
    tip_chord_m = min(design.tip_chord_m, design.lower_chord_m or math.inf)
    biplane = design.topology == "biplane"
    foils = [WING_AIRFOIL, *([WING_AIRFOIL] if biplane else []), TAIL_AIRFOIL]
    chords = [
        lambda t: np.interp(abs(t), wing_y, wing_chord),
        *([lambda t: design.lower_chord_m] if biplane else []),
        lambda t: tail_chord,
    ]
    n_wings = len(foils) - 1  # lifting wings; the tail is last
    alphas = np.radians(_ALPHAS_DEG)
    cl, cm, cdi = (np.array([r[k] for r in rows]) for k in range(3))
    cl_slope, cl_zero = np.polyfit(alphas, cl, 1)
    cm_slope = np.polyfit(alphas, cm, 1)[0]
    if not 0 < cl_slope < 4 * np.pi:  # a finite wing is below the 2 pi of a section
        raise AeroFailure(f"lift slope {cl_slope:.3g} per rad")
    # Neutral point: where the moment about the reference does not change with alpha.
    x_np = x_ref - cm_slope / cl_slope * mac - fuselage_np_shift * mac
    mid = int(np.argmin(abs(np.array(_ALPHAS_DEG) - 6.0)))
    oswald = float(cl[mid] ** 2 / (math.pi * shape.aspect_ratio * cdi[mid]))

    results = []
    for speed in speeds_mps:
        polars: dict[tuple, tuple] = {}

        def polar(foil: str, chord_m: float, speed=speed, polars=polars):
            key = (foil, round(rho_kgm3 * speed * chord_m / mu, -2))
            if key not in polars:
                polars[key] = _section_polar(foil, key[1])
            return polars[key]

        profile = np.zeros(len(rows))
        for k, row in enumerate(rows):
            for (y, strip_cl, strip_area), foil, chord_at in zip(
                row[3], foils, chords, strict=True
            ):
                for t, local_cl, local_area in zip(
                    y, strip_cl, strip_area, strict=True
                ):
                    _, polar_cl, polar_cd = polar(foil, chord_at(t))
                    profile[k] += (
                        local_area * np.interp(local_cl, polar_cl, polar_cd) / area
                    )

        # Section stall: the VLM is linear, so each strip's cl is linear in alpha.
        y = np.concatenate([rows[0][3][j][0] for j in range(n_wings)])
        cl_lo = np.concatenate([rows[0][3][j][1] for j in range(n_wings)])
        cl_hi = np.concatenate([rows[-1][3][j][1] for j in range(n_wings)])
        slope = (cl_hi - cl_lo) / (alphas[-1] - alphas[0])
        clmax = np.array(
            [
                polar(foils[j], chords[j](t))[1][-1]
                for j in range(n_wings)
                for t in rows[0][3][j][0]
            ]
        )
        reach = alphas[0] + (clmax - cl_lo) / slope  # alpha at which each strip stalls
        stalled = int(np.argmin(np.where(slope > 0, reach, np.inf)))
        alpha_stall = float(reach[stalled])
        # CLmax of the wings alone: the untrimmed tail would inflate it.
        wing_cl = np.array(
            [sum(float(w[1] @ w[2]) for w in row[3][:n_wings]) / area for row in rows]
        )
        wing_slope, wing_zero = np.polyfit(alphas, wing_cl, 1)
        results.append(
            AeroResult(
                cl_alpha_per_rad=float(cl_slope),
                alpha_zero_lift_rad=float(-cl_zero / cl_slope),
                cl_max=float(wing_zero + wing_slope * alpha_stall),
                alpha_stall_rad=alpha_stall,
                stall_y_m=float(y[stalled]),
                x_np_m=float(x_np),
                alpha_rad=tuple(alphas.tolist()),
                cl=tuple(cl.tolist()),
                cd=tuple((cdi + profile).tolist()),
                cm=tuple(cm.tolist()),
                oswald_efficiency=oswald,
                min_tip_reynolds=float(rho_kgm3 * speed * tip_chord_m / mu),
            )
        )
    return results
