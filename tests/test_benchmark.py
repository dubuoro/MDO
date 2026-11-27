from benchmarks.library_timings import measure, render


def test_every_library_is_timed_and_reported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    rows = measure(repeats=1, sim_seconds=0.5, import_repeats=1)
    report = render(rows, repeats=1)
    for library in ("NeuralFoil", "VLM", "AeroBuildup", "JSBSim", "Import"):
        assert any(row["group"] == library for row in rows), library
    for topology in ("monoplane", "biplane"):
        assert any(r["group"] == "VLM" and topology in r["case"] for r in rows)
    for row in rows:
        assert row["median_ms"] > 0
        assert row["case"] in report
    assert "SYNTHETIC" in report and "aerosandbox" in report
    assert list(tmp_path.iterdir()) == [], "a library wrote files while being timed"
