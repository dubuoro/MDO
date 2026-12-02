"""Turn an `optimize` output folder into a Markdown report."""

import csv
import json
from pathlib import Path

DESIGN_COLUMNS = (
    "payload_kg",
    "mtow_kg",
    "empty_mass_kg",
    "flight_points",
    "takeoff_distance_m",
)
BALLAST_COLUMNS = (
    "field_altitude_m",
    "temp_degC",
    "headwind_10m_mps",
    "max_payload_kg",
    "mtow_kg",
    "takeoff_distance_m",
)


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _table(rows: list[dict], columns: tuple[str, ...]) -> str:
    def cell(value: str) -> str:
        try:
            return f"{float(value):.4g}"
        except ValueError:
            return value

    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(cell(row[c]) for c in columns) + " |" for row in rows]
    return "\n".join(lines)


def build_report(folder: Path) -> Path:
    """Write `report.md` next to the run files and return its path."""
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    designs = _read(folder / "pareto.csv")
    ballast = _read(folder / "ballast.csv")
    best = max(designs, key=lambda row: float(row["flight_points"]))
    best_ballast = [row for row in ballast if row["design"] == best["design"]]
    lines = [
        f"# {run['topology']} report (fidelity {run['fidelity']}, mode {run['mode']})",
        "",
        f"Regulation status: **{run['regulation_status']}**"
        + (
            ": results are not final."
            if run["regulation_status"] == "provisional"
            else "."
        ),
        f"Seed {run['seed']}, population {run['pop_size']}, {run['generations']} generations.",
        f"Versions: `{json.dumps(run['versions'], sort_keys=True)}`",
        "",
        "## Assumptions and warnings",
        "",
        *[f"- {warning}" for warning in run["warnings"] or ["none"]],
        "",
        f"## Pareto front ({len(designs)} designs)",
        "",
        "All designs were evaluated with one aerodynamic solver; see `pareto.html` for the plot.",
        "",
        _table(designs, ("design", *DESIGN_COLUMNS)),
        "",
        f"## Ballast table, design {best['design']} (highest flight points)",
        "",
        (
            f"Runway margin {best_ballast[0]['runway_margin']}, "
            f"thrust factor {best_ballast[0]['thrust_factor']}."
        ),
        "",
        _table(best_ballast, BALLAST_COLUMNS),
        "",
    ]
    path = folder / "report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
