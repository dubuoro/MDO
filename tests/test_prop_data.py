"""APC propeller tables: parsing and interpolation, verified against the files."""

import re
import shutil
from pathlib import Path

import numpy as np
import pytest

from core.catalog import load_catalog
from core.propulsion.prop_data import coefficients, load_prop_table

DATA = Path(__file__).parents[1] / "data"
CATALOG = load_catalog(DATA / "catalog")
PROP = next(p for p in CATALOG.propellers if p.id == "apc-22x12e")
TABLE = load_prop_table(DATA / "catalog", PROP)


def test_table_has_the_blocks_and_rows_of_the_file():
    text = (DATA / "catalog" / PROP.performance_file).read_text(encoding="latin-1")
    assert len(TABLE.rpm) == len(re.findall(r"PROP RPM =", text))
    assert TABLE.rpm[0] == 1000
    assert (TABLE.j[0][0], TABLE.ct[0][0], TABLE.cp[0][0]) == (0.0, 0.0869, 0.0320)
    assert TABLE.diameter_m == pytest.approx(PROP.diameter_m)
    assert all(np.all(np.diff(j) > 0) for j in TABLE.j)


def test_coefficients_reproduce_a_node():
    ct, cp, extrapolated = coefficients(TABLE, TABLE.rpm[2], TABLE.j[2][4])
    assert (ct, cp, extrapolated) == (TABLE.ct[2][4], TABLE.cp[2][4], False)


def test_coefficients_are_linear_between_rows():
    j = (TABLE.j[2][4] + TABLE.j[2][5]) / 2
    ct, cp, _ = coefficients(TABLE, TABLE.rpm[2], j)
    assert ct == pytest.approx((TABLE.ct[2][4] + TABLE.ct[2][5]) / 2)
    assert cp == pytest.approx((TABLE.cp[2][4] + TABLE.cp[2][5]) / 2)


def test_rpm_between_blocks_is_between_the_neighbours():
    j = 0.2
    lo = coefficients(TABLE, TABLE.rpm[2], j)[0]
    hi = coefficients(TABLE, TABLE.rpm[3], j)[0]
    mid = coefficients(TABLE, (TABLE.rpm[2] + TABLE.rpm[3]) / 2, j)[0]
    assert min(lo, hi) <= mid <= max(lo, hi)


def test_outside_the_table_is_flagged_and_finite():
    ct, cp, extrapolated = coefficients(TABLE, 1e5, 5.0)
    assert extrapolated and np.isfinite(ct) and np.isfinite(cp)


def test_checksum_mismatch_raises(tmp_path):
    shutil.copytree(DATA / "catalog", tmp_path, dirs_exist_ok=True)
    with (tmp_path / PROP.performance_file).open("ab") as file:
        file.write(b" ")
    with pytest.raises(ValueError, match="checksum"):
        load_prop_table(tmp_path, PROP)


def test_propeller_without_a_performance_file_raises():
    bare = PROP.model_copy(
        update={"performance_file": None, "performance_sha256": None}
    )
    with pytest.raises(ValueError, match="no performance file"):
        load_prop_table(DATA / "catalog", bare)


def test_non_ascending_advance_ratio_raises(tmp_path):
    import hashlib

    shutil.copytree(DATA / "catalog", tmp_path, dirs_exist_ok=True)
    path = tmp_path / PROP.performance_file
    lines = path.read_bytes().decode("latin-1").split("\n")
    first = next(
        i for i, line in enumerate(lines) if re.match(r"\s+0\.00\s+0\.0000", line)
    )
    lines[first + 1] = lines[first]  # duplicate J = 0 row
    path.write_bytes("\n".join(lines).encode("latin-1"))
    edited = PROP.model_copy(
        update={"performance_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    )
    with pytest.raises(ValueError, match="must ascend"):
        load_prop_table(tmp_path, edited)
