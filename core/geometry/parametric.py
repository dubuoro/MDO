"""Derived geometry of the high-wing monoplane or biplane. Equations: docs/models/mass.md."""

from dataclasses import dataclass

from core.schemas import AircraftDesign


@dataclass(frozen=True)
class Geometry:
    wing_area_m2: float
    mac_m: float  # also the reference chord c_ref of a monoplane
    aspect_ratio: float
    htail_volume: float
    vtail_volume: float


def geometry(design: AircraftDesign) -> Geometry:
    semi_m = design.span_m / 2
    rect_m = design.rect_fraction * semi_m
    taper_m = semi_m - rect_m
    root, tip = design.root_chord_m, design.tip_chord_m
    area = 2 * (root * rect_m + (root + tip) / 2 * taper_m)
    chord_squared = root**2 * rect_m + (root**2 + root * tip + tip**2) / 3 * taper_m
    mac = 2 * chord_squared / area
    if design.topology == "biplane":  # c_ref: area-weighted MAC of both wings
        lower_area = design.lower_span_m * design.lower_chord_m
        mac = (area * mac + lower_area * design.lower_chord_m) / (area + lower_area)
        area += lower_area
    arm = design.tail_arm_m
    return Geometry(
        wing_area_m2=area,
        mac_m=mac,
        aspect_ratio=design.span_m**2 / area,
        htail_volume=design.htail_area_m2 * arm / (area * mac),
        vtail_volume=design.vtail_area_m2 * arm / (area * design.span_m),
    )
