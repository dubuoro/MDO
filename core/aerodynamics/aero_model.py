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
_SPAN_PANELS, _CHORD_PANELS = 6, 8  # per wing section, same for the tail
_ALPHAS_DEG = (-2.0, 0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0)
_SUTHERLAND = (1.716e-5, 273.15, 110.4)


@dataclass(frozen=True)
class AeroResult:
    cl_alpha_per_rad: float
    alpha_zero_lift_rad: float
    cl_max: float  # first wing section to reach its 2D clmax (section stall)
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
    """(y, chord) of the wing sections: root, end of the rectangular part, tip."""
    root, tip, semi = design.root_chord_m, design.tip_chord_m, design.span_m / 2
    stations = [(0.0, root)]
    if 0 < design.rect_fraction < 1:
        stations.append((design.rect_fraction * semi, root))
    stations.append((semi, root if design.rect_fraction == 1 else tip))
    return stations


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
    tail = asb.Wing(
        name="htail",
        symmetric=True,
        xsecs=[
            asb.WingXSec(xyz_le=[x_tail, y, 0.0], chord=tail_chord, airfoil=tail_foil)
            for y in (0.0, tail_span / 2)
        ],
    )
    return asb.Airplane(
        wings=[wing, tail],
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


def analyze(
    design: AircraftDesign,
    *,
    speed_mps: float,
    rho_kgm3: float,
    temp_K: float,
    fuselage_np_shift: float = 0.0,
) -> AeroResult:
    shape = geometry(design)
    mac, area = shape.mac_m, shape.wing_area_m2
    mu = _viscosity_Pas(temp_K)
    x_ref = design.root_chord_m / 4  # wing aerodynamic centre
    airplane, tail_start = _airplane(design, mac, area, x_ref)
    wing_y, wing_chord = zip(*_wing_stations(design), strict=True)
    tail_chord = design.htail_area_m2 / math.sqrt(
        design.htail_aspect_ratio * design.htail_area_m2
    )

    polars: dict[tuple, tuple] = {}

    def polar(foil: str, chord_m: float):
        key = (foil, round(rho_kgm3 * speed_mps * chord_m / mu, -2))
        if key not in polars:
            polars[key] = _section_polar(foil, key[1])
        return polars[key]

    rows = []  # per alpha: CL, Cm, induced CD, profile CD, wing strips (y, cl)
    for alpha_deg in _ALPHAS_DEG:
        op = asb.OperatingPoint(velocity=speed_mps, alpha=alpha_deg)
        vlm = asb.VortexLatticeMethod(
            airplane,
            op,
            spanwise_resolution=_SPAN_PANELS,
            chordwise_resolution=_CHORD_PANELS,
        )
        result = vlm.run()
        wing_mask = vlm.vortex_centers[:, 0] < tail_start
        profile, wing_cl = 0.0, None
        for mask, foil in ((wing_mask, WING_AIRFOIL), (~wing_mask, TAIL_AIRFOIL)):
            y, lift, strip_area = _strips(vlm, op, mask)
            cl_strip = lift / strip_area
            for t, local_cl, local_area in zip(y, cl_strip, strip_area, strict=True):
                chord = (
                    np.interp(abs(t), wing_y, wing_chord)
                    if foil == WING_AIRFOIL
                    else tail_chord
                )
                _, polar_cl, polar_cd = polar(foil, chord)
                profile += local_area * np.interp(local_cl, polar_cl, polar_cd) / area
            if foil == WING_AIRFOIL:
                wing_cl = (y, cl_strip)
        rows.append((result["CL"], result["Cm"], result["CD"], profile, wing_cl))

    alphas = np.radians(_ALPHAS_DEG)
    cl, cm, cdi, cdp = (np.array([r[k] for r in rows]) for k in range(4))
    cl_slope, cl_zero = np.polyfit(alphas, cl, 1)
    cm_slope = np.polyfit(alphas, cm, 1)[0]
    # Neutral point: where the moment about the reference does not change with alpha.
    x_np = x_ref - cm_slope / cl_slope * mac - fuselage_np_shift * mac

    # Section stall: the VLM is linear, so each strip's cl is linear in alpha.
    y, cl_lo = rows[0][4]
    cl_hi = rows[-1][4][1]
    slope = (cl_hi - cl_lo) / (alphas[-1] - alphas[0])
    clmax = np.array(
        [polar(WING_AIRFOIL, np.interp(abs(t), wing_y, wing_chord))[1][-1] for t in y]
    )
    reach = alphas[0] + (clmax - cl_lo) / slope  # alpha at which each strip stalls
    stalled = int(np.argmin(np.where(slope > 0, reach, np.inf)))
    alpha_stall = float(reach[stalled])
    mid = _ALPHAS_DEG.index(6.0)
    return AeroResult(
        cl_alpha_per_rad=float(cl_slope),
        alpha_zero_lift_rad=float(-cl_zero / cl_slope),
        cl_max=float(cl_zero + cl_slope * alpha_stall),
        alpha_stall_rad=alpha_stall,
        stall_y_m=float(y[stalled]),
        x_np_m=float(x_np),
        alpha_rad=tuple(alphas.tolist()),
        cl=tuple(cl.tolist()),
        cd=tuple((cdi + cdp).tolist()),
        cm=tuple(cm.tolist()),
        oswald_efficiency=float(
            cl[mid] ** 2 / (math.pi * shape.aspect_ratio * cdi[mid])
        ),
        min_tip_reynolds=float(rho_kgm3 * speed_mps * design.tip_chord_m / mu),
    )
