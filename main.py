"""Command line entry point: python main.py optimize --topology mono_high."""

import argparse
import csv
import json
import tomllib
from pathlib import Path

import plotly.express as px

from core.aerodynamics.aero_database import AeroCache
from core.aircraft_data import load_aircraft_data
from core.catalog import load_catalog, load_reference
from core.evaluate import make_setup
from core.optimization.cache import EvaluationCache
from core.optimization.problem import optimize
from core.reporting.report_builder import build_report
from core.robustness.ballast_table import ballast_table
from core.robustness.monte_carlo import SEED, compare
from core.robustness.uncertainty import BALLAST_QUANTILE, N_LOOP, QUANTILE, samples
from core.schemas import Regulation

ROOT = Path(__file__).parent
DATA = ROOT / "data"


def _arguments(argv):
    parser = argparse.ArgumentParser(prog="main.py")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("optimize", help="NSGA-II Pareto front at L0 or L1")
    command.add_argument("--topology", choices=["mono_high"], required=True)
    command.add_argument("--mode", choices=["A", "B"], default="B")
    command.add_argument(
        "--fidelity",
        choices=["L0", "L1"],
        default="L0",
        help="L1 takes CLmax and the neutral point from the VLM (about 1 s per new geometry)",
    )
    command.add_argument("--seed", type=int, default=1)
    command.add_argument("--pop", type=int, default=100)
    command.add_argument("--generations", type=int, default=100)
    command.add_argument(
        "--data",
        type=Path,
        default=DATA / "reference_dummy" / "model.toml",
        help="aircraft data that calibrates the models",
    )
    command.add_argument(
        "--scenarios",
        type=Path,
        default=DATA / "reference_dummy" / "aircraft.toml",
        help="reference file holding the weather scenarios",
    )
    command.add_argument(
        "--cache",
        type=Path,
        default=DATA / "cache" / "evaluations.sqlite",
        help="evaluations already computed with the same inputs and code",
    )
    command.add_argument(
        "--robust",
        action="store_true",
        help="size and constrain take-off at the P90 under uncertainty; add Monte Carlo columns and a P95 ballast table",
    )
    command.add_argument("--out", type=Path, help="default: results/<topology>_<mode>")
    report = commands.add_parser(
        "report", help="Markdown report from an optimize folder"
    )
    report.add_argument("folder", type=Path)
    return parser.parse_args(argv)


def _row(point) -> dict:
    resolved = point.result.resolved
    takeoff = next(c for c in point.result.constraints if c.name == "takeoff")
    return point.design.model_dump() | {
        "payload_kg": resolved.payload_kg,
        "mtow_kg": resolved.mtow_kg,
        "empty_mass_kg": resolved.empty_mass_kg,
        "flight_points": -point.objectives[0],
        "takeoff_distance_m": takeoff.value,
    }


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write(out: Path, rows: list[dict], ballast: list[dict], run: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "run.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    _write_csv(out / "pareto.csv", rows)
    _write_csv(out / "ballast.csv", ballast)
    title = (
        f"{run['fidelity']} Pareto front: {run['topology']}, mode {run['mode']}<br>"
        f"<sup>regulation {run['regulation_status']}; "
        f"{'; '.join(run['warnings'])}</sup>"
    )
    figure = px.scatter(
        {key: [row[key] for row in rows] for key in rows[0]},
        x="empty_mass_kg",
        y="flight_points",
        color="payload_kg",
        hover_data=list(rows[0]),
        title=title,
    )
    figure.write_html(out / "pareto.html")


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    if args.command == "report":
        print(f"report written to {build_report(args.folder)}")
        return 0
    with (DATA / "regulations" / "2027.toml").open("rb") as file:
        regulation = Regulation.model_validate(tomllib.load(file))
    data = load_aircraft_data(args.data)
    if data.design.topology != args.topology:
        raise SystemExit(f"{args.data} describes a {data.design.topology} aircraft")
    scenarios = load_reference(args.scenarios, load_catalog(DATA / "catalog")).scenarios
    setup = make_setup(
        data,
        regulation,
        takeoff_quantile=QUANTILE if args.robust else None,
        aero_cache=AeroCache(DATA / "cache" / "aero.sqlite"),
    )
    with EvaluationCache(args.cache) as cache:
        front = optimize(
            setup,
            scenarios,
            mode=args.mode,
            seed=args.seed,
            pop_size=args.pop,
            generations=args.generations,
            cache=cache,
            fidelity=args.fidelity,
        )
    print(f"cache: {cache.hits} hits, {cache.misses} evaluations")
    if not front:
        print("no feasible design found: nothing written")
        return 1
    run = {
        "topology": args.topology,
        "mode": args.mode,
        "fidelity": args.fidelity,
        "seed": args.seed,
        "pop_size": args.pop,
        "generations": args.generations,
        "data": args.data.as_posix(),
        "scenarios": scenarios.model_dump()["scenarios"],
        "regulation_status": regulation.status,
        "versions": setup.versions.model_dump(),
        "warnings": sorted({w for point in front for w in point.result.warnings}),
        "front_size": len(front),
    }
    out = args.out or ROOT / "results" / f"{args.topology}_{args.mode}"
    rows = [{"design": index} | _row(point) for index, point in enumerate(front)]
    options = {}
    if args.robust:
        run["monte_carlo_seed"] = SEED
        run["takeoff_quantile"] = QUANTILE
        options = {
            "quantile": BALLAST_QUANTILE,
            "sample_set": samples(N_LOOP, SEED, full=False),
        }
        for row, point in zip(rows, front, strict=True):
            row |= compare(
                point.design,
                point.result.resolved.mtow_kg,
                scenarios.scenarios,
                setup,
                point.result.resolved.clmax,
            )
    ballast = [
        {"design": index} | row
        for index, point in enumerate(front)
        for row in ballast_table(point.design, point.result.resolved, setup, **options)
    ]
    _write(out, rows, ballast, run)
    print(f"{len(front)} designs on the front, written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
