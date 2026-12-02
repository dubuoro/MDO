"""Turn an `optimize` output folder into a Markdown report."""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # files only, no window
import matplotlib.pyplot as plt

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


def _plot_pareto(designs: list[dict], path: Path) -> None:
    figure, axes = plt.subplots(figsize=(6, 4))
    points = axes.scatter(
        [float(d["empty_mass_kg"]) for d in designs],
        [float(d["flight_points"]) for d in designs],
        c=[float(d["payload_kg"]) for d in designs],
    )
    figure.colorbar(points, label="payload (kg)")
    axes.set(xlabel="empty mass (kg)", ylabel="flight points", title="Pareto front")
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)


def _plot_ballast(rows: list[dict], path: Path) -> None:
    figure, axes = plt.subplots(figsize=(6, 4))
    still_air = [r for r in rows if float(r["headwind_10m_mps"]) == 0]
    for altitude in sorted({r["field_altitude_m"] for r in still_air}, key=float):
        line = [r for r in still_air if r["field_altitude_m"] == altitude]
        axes.plot(
            [float(r["temp_degC"]) for r in line],
            [float(r["max_payload_kg"]) for r in line],
            marker="o",
            label=f"{float(altitude):.0f} m",
        )
    quantile = rows[0]["takeoff_quantile"]
    margin = rows[0]["runway_margin"]
    axes.set(
        xlabel="temperature (degC)",
        ylabel="largest payload (kg)",
        title="Ballast table, no headwind",
    )
    axes.legend(
        title=f"take-off P{float(quantile) * 100:.0f}"
        if quantile
        else f"margin {margin}"
    )
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)


MC_COLUMNS = (
    "design",
    "takeoff_q_reduced_m",
    "takeoff_q_full_m",
    "robustness_margin",
    "mc_agrees",
)


def _monte_carlo(designs: list[dict]) -> list[str]:
    if "takeoff_q_full_m" not in designs[0]:
        return []
    beyond = sum(float(d["robustness_margin"]) < 0 for d in designs)
    return [
        "## Monte Carlo",
        "",
        (
            "Take-off distance quantile under provisional priors (ASSUMPTIONS #34), "
            "reduced loop set against the full set."
        ),
        (
            f"{beyond} of {len(designs)} designs exceed the regulation limit at the "
            "quantile (negative robustness margin)."
        ),
        "",
        _table(designs, MC_COLUMNS),
        "",
    ]


def build_report(folder: Path) -> Path:
    """Write `report.md` next to the run files and return its path."""
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    designs = _read(folder / "pareto.csv")
    ballast = _read(folder / "ballast.csv")
    best = max(designs, key=lambda row: float(row["flight_points"]))
    best_ballast = [row for row in ballast if row["design"] == best["design"]]
    _plot_pareto(designs, folder / "pareto.png")
    _plot_ballast(best_ballast, folder / "ballast.png")
    _plot_pareto(designs, folder / "pareto.png")
    _plot_ballast(best_ballast, folder / "ballast.png")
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
        "![Pareto front](pareto.png)",
        "",
        _table(designs, ("design", *DESIGN_COLUMNS)),
        "",
        *_monte_carlo(designs),
        f"## Ballast table, design {best['design']} (highest flight points)",
        "",
        (
            f"Runway margin {best_ballast[0]['runway_margin']}, "
            f"take-off quantile {best_ballast[0]['takeoff_quantile'] or 'none'}, "
            f"thrust factor {best_ballast[0]['thrust_factor']}."
        ),
        "",
        "![Ballast table](ballast.png)",
        "",
        _table(best_ballast, BALLAST_COLUMNS),
        "",
    ]
    path = folder / "report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
