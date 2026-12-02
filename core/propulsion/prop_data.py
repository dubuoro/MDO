"""APC propeller performance tables: Ct(J, rpm) and Cp(J, rpm).

The files are computed by the manufacturer, not measured (ASSUMPTIONS #24).
Equations and limits: docs/models/powertrain.md.
"""

import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from core.catalog import Propeller

_BLOCK = re.compile(r"PROP RPM =\s*([0-9.]+)")


@dataclass(frozen=True)
class PropTable:
    diameter_m: float
    rpm: np.ndarray  # ascending, one block per entry
    j: tuple[np.ndarray, ...]  # advance ratio of each block, ascending from 0
    ct: tuple[np.ndarray, ...]
    cp: tuple[np.ndarray, ...]


def load_prop_table(folder: Path, propeller: Propeller) -> PropTable:
    """Parse the propeller's APC file after checking it against the catalog hash."""
    if propeller.performance_file is None:
        raise ValueError(f"no performance file for {propeller.id}")
    content = (folder / propeller.performance_file).read_bytes()
    if hashlib.sha256(content).hexdigest() != propeller.performance_sha256:
        raise ValueError(f"checksum mismatch: {propeller.performance_file}")
    blocks: list[tuple[float, list[tuple[float, float, float]]]] = []
    for line in content.decode("latin-1").splitlines():
        header = _BLOCK.search(line)
        if header:
            blocks.append((float(header.group(1)), []))
            continue
        tokens = line.split()
        if not blocks or len(tokens) < 5:
            continue
        try:
            j, ct, cp = float(tokens[1]), float(tokens[3]), float(tokens[4])
        except ValueError:  # column-header line
            continue
        if all(math.isfinite(v) for v in (j, ct, cp)):
            blocks[-1][1].append((j, ct, cp))
    blocks = [(rpm, rows) for rpm, rows in sorted(blocks) if len(rows) > 1]
    if not blocks:
        raise ValueError(f"no performance data in {propeller.performance_file}")
    columns = [np.array(rows).T for _, rows in blocks]
    if not all(np.all(np.diff(c[0]) > 0) for c in columns):
        raise ValueError("advance ratio must ascend within every block")
    return PropTable(
        diameter_m=propeller.diameter_m,
        rpm=np.array([rpm for rpm, _ in blocks]),
        j=tuple(c[0] for c in columns),
        ct=tuple(c[1] for c in columns),
        cp=tuple(c[2] for c in columns),
    )


def coefficients(table: PropTable, rpm: float, j: float) -> tuple[float, float, bool]:
    """(Ct, Cp, extrapolated): linear in J inside each bracketing rpm block, then
    linear in rpm; values outside the table are clamped to its edge."""
    clamped_rpm = min(max(rpm, table.rpm[0]), table.rpm[-1])
    upper = int(np.clip(np.searchsorted(table.rpm, clamped_rpm), 1, len(table.rpm) - 1))
    lower = upper - 1
    if len(table.rpm) == 1:
        lower = upper = 0
    extrapolated = clamped_rpm != rpm
    values = []
    for block in (lower, upper):
        grid = table.j[block]
        extrapolated |= not grid[0] <= j <= grid[-1]
        values.append(
            (np.interp(j, grid, table.ct[block]), np.interp(j, grid, table.cp[block]))
        )
    span = table.rpm[upper] - table.rpm[lower]
    weight = 0.0 if span == 0 else (clamped_rpm - table.rpm[lower]) / span
    ct = (1 - weight) * values[0][0] + weight * values[1][0]
    cp = (1 - weight) * values[0][1] + weight * values[1][1]
    return float(ct), float(cp), bool(extrapolated)
