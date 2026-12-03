"""Setup with a catalog: empty mass and propeller tables follow the chosen powertrain."""

import shutil
from pathlib import Path

import pytest
from test_evaluate import REFERENCE, REGULATION

from core.evaluate import make_setup, propulsion_of

DATA = Path(__file__).parents[1] / "data"
REFERENCE_IDS = {
    "motor": "scorpion-sii-4035-250",
    "propeller": "apc-22x12e",
    "battery": "generic-6s",
}
PLAIN = make_setup(REFERENCE, REGULATION)
SETUP = make_setup(
    REFERENCE,
    REGULATION,
    catalog_dir=DATA / "catalog",
    reference_path=DATA / "reference_dummy" / "aircraft.toml",
)


def design(**changes):
    return type(REFERENCE.design).model_validate(
        {**REFERENCE.design.model_dump(), **changes}
    )


def test_reference_ids_reproduce_the_reference_empty_mass():
    with_ids = SETUP.mass_model.empty_mass_kg(design(**REFERENCE_IDS), 12.0)
    assert with_ids == pytest.approx(
        SETUP.mass_model.empty_mass_kg(design(), 12.0), rel=1e-12
    )


def test_heavier_battery_raises_the_empty_mass_by_the_mass_difference():
    catalog = {b.id: b for b in SETUP.catalog.batteries}
    other = design(**REFERENCE_IDS | {"battery": "generic-4s"})
    gap = SETUP.mass_model.empty_mass_kg(other, 12.0) - SETUP.mass_model.empty_mass_kg(
        design(**REFERENCE_IDS), 12.0
    )
    assert gap == pytest.approx(
        catalog["generic-4s"].mass_kg - catalog["generic-6s"].mass_kg
    )


def test_ids_without_a_catalog_raise():
    with pytest.raises(ValueError, match="catalog"):
        PLAIN.mass_model.empty_mass_kg(design(**REFERENCE_IDS), 12.0)
    with pytest.raises(ValueError, match="catalog"):
        propulsion_of(design(**REFERENCE_IDS), PLAIN)


def test_unknown_id_names_it():
    with pytest.raises(ValueError, match="no-such-battery"):
        propulsion_of(design(**REFERENCE_IDS | {"battery": "no-such-battery"}), SETUP)


def test_propeller_without_a_table_raises():
    with pytest.raises(ValueError, match="falcon-20x13"):
        propulsion_of(design(**REFERENCE_IDS | {"propeller": "falcon-20x13"}), SETUP)


def test_propulsion_of_loads_the_table_once():
    first = propulsion_of(design(**REFERENCE_IDS), SETUP)
    again = propulsion_of(design(**REFERENCE_IDS), SETUP)
    assert first[1] is again[1] and first[0].id == REFERENCE_IDS["motor"]


def test_catalog_version_is_a_digest_that_follows_the_files(tmp_path):
    assert PLAIN.versions.catalog == "unused at L0"
    assert len(SETUP.versions.catalog) == 16
    shutil.copytree(DATA / "catalog", tmp_path / "catalog")
    batteries = tmp_path / "catalog" / "batteries.toml"
    batteries.write_bytes(batteries.read_bytes() + b"\n# edited\n")
    edited = make_setup(
        REFERENCE,
        REGULATION,
        catalog_dir=tmp_path / "catalog",
        reference_path=DATA / "reference_dummy" / "aircraft.toml",
    )
    assert edited.versions.catalog != SETUP.versions.catalog


def test_catalog_without_a_reference_raises():
    with pytest.raises(ValueError, match="reference_path"):
        make_setup(REFERENCE, REGULATION, catalog_dir=DATA / "catalog")


def test_the_reference_ids_are_part_of_the_catalog_version(tmp_path):
    text = (DATA / "reference_dummy" / "aircraft.toml").read_text(encoding="utf-8")
    other = tmp_path / "aircraft.toml"
    other.write_text(
        text.replace('battery = "generic-6s"', 'battery = "generic-4s"'),
        encoding="utf-8",
    )
    edited = make_setup(
        REFERENCE, REGULATION, catalog_dir=DATA / "catalog", reference_path=other
    )
    assert edited.versions.catalog != SETUP.versions.catalog
