"""Level A cache: the aerodynamic base of one geometry, independent of mass, payload,
battery, motor, propeller and speed (stage 2a).

The VLM is inviscid, so only the section polars depend on the Reynolds number. The
base holds `analyze_speeds` results on a speed grid at reference air; a query maps
its speed, density and temperature to the equivalent reference speed.
"""

import hashlib
import json
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from core.aerodynamics import aero_model
from core.aerodynamics.aero_model import AeroResult, _viscosity_Pas
from core.geometry.parametric import geometry
from core.schemas import AircraftDesign

SPEEDS_MPS = (8.0, 12.0, 16.0)  # at reference air, spanning take-off and approach
REFERENCE_RHO_KGM3 = 1.225
REFERENCE_TEMP_K = 288.15
LIFT_OFF_SPEED_MPS = 12.0  # where the take-off reads CLmax; ASSUMPTIONS #38
NP_ERR_TOL = 0.06  # of the MAC, L1 against L0 neutral point; ASSUMPTIONS #37
_ROOT = Path(__file__).parents[2]
# Variables that set the aerodynamics; the vertical tail, payload and masses do not.
_AERO_FIELDS = (
    "topology",
    "lower_span_m",
    "lower_chord_m",
    "gap_m",
    "stagger_m",
    "decalage_rad",
    "span_m",
    "root_chord_m",
    "tip_chord_m",
    "rect_fraction",
    "wing_incidence_rad",
    "htail_area_m2",
    "htail_aspect_ratio",
    "tail_arm_m",
)


@dataclass(frozen=True)
class AeroBase:
    results: tuple[AeroResult, ...]  # one per speed of SPEEDS_MPS, no fuselage shift

    @property
    def cl_max(self) -> float:
        return self.cl_max_at(LIFT_OFF_SPEED_MPS, REFERENCE_RHO_KGM3, REFERENCE_TEMP_K)

    def cl_max_at(self, speed_mps: float, rho_kgm3: float, temp_K: float) -> float:
        equivalent = speed_mps * (rho_kgm3 / REFERENCE_RHO_KGM3)
        equivalent *= _viscosity_Pas(REFERENCE_TEMP_K) / _viscosity_Pas(temp_K)
        return float(
            np.interp(equivalent, SPEEDS_MPS, [r.cl_max for r in self.results])
        )

    def x_np_m(self, mac_m: float, fuselage_np_shift: float) -> float:
        return self.results[0].x_np_m - fuselage_np_shift * mac_m


def _key(design: AircraftDesign) -> str:
    code = b"".join(
        path.read_bytes().replace(b"\r\n", b"\n")
        for folder in ("aerodynamics", "geometry")
        for path in sorted((_ROOT / "core" / folder).glob("*.py"))
    ) + (_ROOT / "requirements.lock").read_bytes().replace(b"\r\n", b"\n")
    content = (
        {name: getattr(design, name) for name in _AERO_FIELDS},
        [aero_model.WING_AIRFOIL, aero_model.TAIL_AIRFOIL],
        [aero_model.N_CRIT, aero_model.MODEL_SIZE],
        [SPEEDS_MPS, REFERENCE_RHO_KGM3, REFERENCE_TEMP_K],
        hashlib.sha256(code).hexdigest(),
    )
    return hashlib.sha256(json.dumps(content).encode()).hexdigest()


def _compute(design: AircraftDesign) -> AeroBase:
    return AeroBase(
        tuple(
            aero_model.analyze_speeds(
                design,
                speeds_mps=SPEEDS_MPS,
                rho_kgm3=REFERENCE_RHO_KGM3,
                temp_K=REFERENCE_TEMP_K,
            )
        )
    )


def _decode(text: str) -> AeroBase:
    def result(item: dict) -> AeroResult:
        tuples = {k: tuple(v) for k, v in item.items() if isinstance(v, list)}
        return AeroResult(**(item | tuples))

    return AeroBase(tuple(result(item) for item in json.loads(text)))


class AeroCache:
    """Aero bases by key, in memory and, given a path, in SQLite (one writer)."""

    def __init__(self, path: Path | None = None):
        self._memory: dict[str, AeroBase] = {}
        self._db = None
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(path, autocommit=True)
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS aero_bases "
                "(key TEXT PRIMARY KEY, base TEXT NOT NULL)"
            )
        self.hits = self.misses = 0

    def __deepcopy__(self, memo):
        return self  # pymoo copies the problem; the cache is shared on purpose

    def base(self, design: AircraftDesign) -> AeroBase:
        key = _key(design)
        if key in self._memory:
            self.hits += 1
            return self._memory[key]
        row = (
            self._db.execute(
                "SELECT base FROM aero_bases WHERE key = ?", (key,)
            ).fetchone()
            if self._db
            else None
        )
        if row:
            self.hits += 1
            base = _decode(row[0])
        else:
            self.misses += 1
            base = _compute(design)
            if self._db:
                text = json.dumps([asdict(r) for r in base.results])
                self._db.execute(
                    "INSERT OR REPLACE INTO aero_bases VALUES (?, ?)", (key, text)
                )
        self._memory[key] = base
        return base


def neutral_point_error(
    design, base: AeroBase, x_np_l0_m: float, shift: float
) -> float:
    """L1 minus L0 neutral point, as a fraction of the MAC."""
    mac = geometry(design).mac_m
    return (base.x_np_m(mac, shift) - x_np_l0_m) / mac
