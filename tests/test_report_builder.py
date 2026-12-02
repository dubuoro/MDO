"""Report builder: Markdown from an optimize output folder."""

import json
from pathlib import Path

from core.reporting.report_builder import build_report


def _folder(tmp_path: Path, status: str) -> Path:
    run = {
        "topology": "mono_high", "fidelity": "L0", "mode": "B", "seed": 1,
        "pop_size": 2, "generations": 3, "regulation_status": status,
        "versions": {"code": "x"}, "warnings": ["w1"],
    }  # fmt: skip
    (tmp_path / "run.json").write_text(json.dumps(run))
    (tmp_path / "pareto.csv").write_text(
        "design,payload_kg,mtow_kg,empty_mass_kg,flight_points,takeoff_distance_m\n"
        "0,5,9,3,70,50\n1,6,10,3,80,51\n"
    )
    (tmp_path / "ballast.csv").write_text(
        "design,field_altitude_m,temp_degC,headwind_10m_mps,max_payload_kg,mtow_kg,"
        "takeoff_distance_m,runway_margin,takeoff_quantile,thrust_factor\n"
        "0,0,15,0,5,9,50,0.05,,1.0\n1,0,15,0,6.5,10,51,0.05,,1.0\n"
    )
    return tmp_path


def test_report_picks_best_design_and_flags_provisional(tmp_path):
    text = build_report(_folder(tmp_path, "provisional")).read_text()
    assert "not final" in text and "- w1" in text
    assert "design 1 (highest flight points)" in text and "6.5" in text
    assert "| 5 |" not in text.split("## Ballast")[1]
    assert (tmp_path / "pareto.png").stat().st_size > 0
    assert (tmp_path / "ballast.png").stat().st_size > 0
    assert "## Monte Carlo" not in text


def test_report_lists_monte_carlo_when_present(tmp_path):
    _folder(tmp_path, "confirmed")
    (tmp_path / "pareto.csv").write_text(
        "design,payload_kg,mtow_kg,empty_mass_kg,flight_points,takeoff_distance_m,"
        "takeoff_q_reduced_m,takeoff_q_full_m,robustness_margin,mc_agrees\n"
        "0,5,9,3,70,50,60,59,-0.1,True\n1,6,10,3,80,51,55,55,0.1,True\n"
    )
    text = build_report(tmp_path).read_text()
    assert "1 of 2 designs exceed" in text and "not final" not in text
