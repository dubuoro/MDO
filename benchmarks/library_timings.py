"""Time the aerodynamics and flight dynamics libraries on this machine (milestone M0).

    python -m benchmarks.library_timings

Writes docs/benchmarks/m0-library-timings.md. Single-threaded, as in a parallel worker.
The geometry is SYNTHETIC: only the cost matters, not the aerodynamic results.
"""

import os

# Before NumPy is imported: one thread per worker (spec §8.5).
os.environ.update(
    OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", JSBSIM_DEBUG="0"
)

import argparse
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date
from importlib.metadata import version
from pathlib import Path

import aerosandbox as asb
import jsbsim
import neuralfoil
import numpy as np

ROOT = Path(__file__).parents[1]
REPORT = ROOT / "docs" / "benchmarks" / "m0-library-timings.md"
LIBRARIES = ("aerosandbox", "neuralfoil", "jsbsim", "numpy", "scipy")
# (label, spanwise panels per section, chordwise panels)
VLM_MESHES = (("coarse", 6, 4), ("default", 10, 10))
JSBSIM_MODEL = "c172x"
JSBSIM_DT_S = 1 / 240
# Illustrative aero base per geometry, for the budget section only.
BASE_ALPHAS = 10
BASE_SECTIONS = 3


def _wing(name, span_m, root_m, tip_m, x_m, z_m, airfoil):
    return asb.Wing(
        name=name,
        symmetric=True,
        xsecs=[
            asb.WingXSec(xyz_le=[x_m, 0, z_m], chord=root_m, airfoil=airfoil),
            asb.WingXSec(xyz_le=[x_m, span_m / 2, z_m], chord=tip_m, airfoil=airfoil),
        ],
    )


def _airplanes():
    cambered, symmetric = asb.Airfoil("naca4412"), asb.Airfoil("naca0012")
    tail = _wing("htail", 0.9, 0.22, 0.18, 1.2, 0.0, symmetric)
    fin = asb.Wing(
        name="fin",
        xsecs=[
            asb.WingXSec(xyz_le=[1.2, 0, 0], chord=0.22, airfoil=symmetric),
            asb.WingXSec(xyz_le=[1.25, 0, 0.35], chord=0.15, airfoil=symmetric),
        ],
    )
    upper = _wing("upper", 2.5, 0.45, 0.35, 0.0, 0.0, cambered)
    lower = _wing("lower", 2.0, 0.35, 0.30, 0.1, -0.45, cambered)
    return {
        "monoplane": asb.Airplane(wings=[upper, tail, fin]),
        "biplane": asb.Airplane(wings=[upper, lower, tail, fin]),
    }


def _time(group, case, call, repeats):
    """The first call is reported apart: it pays for imports, caches and compilation."""
    samples = []
    for _ in range(repeats + 1):
        start = time.perf_counter()
        call()
        samples.append((time.perf_counter() - start) * 1000)
    first, rest = samples[0], samples[1:]
    return {
        "group": group,
        "case": case,
        "first_ms": first,
        "median_ms": statistics.median(rest),
        "min_ms": min(rest),
        "max_ms": max(rest),
    }


def _check_finite(result):
    if not np.all(np.isfinite(result["CL"])):
        raise RuntimeError("non-finite result: the timing would be meaningless")


def _import_rows(repeats):
    rows = []
    for module in ("aerosandbox", "neuralfoil", "jsbsim"):
        command = [sys.executable, "-c", f"import {module}"]
        rows.append(
            _time(
                "Import",
                f"new Python process importing {module}",
                lambda command=command: subprocess.run(command, check=True),
                repeats,
            )
        )
    return rows


def _neuralfoil_rows(repeats):
    airfoil = asb.Airfoil("naca4412")
    kulfan = airfoil.to_kulfan_airfoil().kulfan_parameters
    alpha, reynolds = np.meshgrid(np.linspace(-8, 18, 41), np.geomspace(1e5, 8e5, 5))
    alpha, reynolds = alpha.ravel(), reynolds.ravel()

    def predict(alpha, reynolds, size="xlarge"):
        _check_finite(
            neuralfoil.get_aero_from_kulfan_parameters(
                kulfan, alpha=alpha, Re=reynolds, model_size=size
            )
        )

    rows = [
        _time(
            "NeuralFoil",
            "1 point from coordinates (fits the airfoil each call), xlarge",
            lambda: _check_finite(
                neuralfoil.get_aero_from_airfoil(airfoil, alpha=4.0, Re=3e5)
            ),
            repeats,
        ),
        _time(
            "NeuralFoil",
            "1 point from fitted parameters, xlarge",
            lambda: predict(4.0, 3e5),
            repeats,
        ),
    ]
    for size in ("medium", "large", "xlarge"):
        rows.append(
            _time(
                "NeuralFoil",
                f"polar of {alpha.size} points (41 alpha x 5 Re), {size}",
                lambda size=size: predict(alpha, reynolds, size),
                repeats,
            )
        )
    return rows


def _vlm_rows(airplanes, repeats):
    op_point = asb.OperatingPoint(velocity=15.0, alpha=4.0)
    rows = []
    for topology, airplane in airplanes.items():
        for label, spanwise, chordwise in VLM_MESHES:

            def solve(airplane=airplane, spanwise=spanwise, chordwise=chordwise):
                vlm = asb.VortexLatticeMethod(
                    airplane=airplane,
                    op_point=op_point,
                    spanwise_resolution=spanwise,
                    chordwise_resolution=chordwise,
                )
                _check_finite(vlm.run())
                return len(vlm.areas)

            panels = solve()
            case = f"{topology}, {label} mesh ({panels} panels), 1 alpha"
            rows.append(_time("VLM", case, solve, repeats))
    return rows


def _aerobuildup_rows(airplanes, repeats):
    rows = []
    for topology, airplane in airplanes.items():
        for label, alpha in (("1 alpha", 4.0), ("21 alphas", np.linspace(-8, 18, 21))):

            def solve(airplane=airplane, alpha=alpha):
                op_point = asb.OperatingPoint(velocity=15.0, alpha=alpha)
                _check_finite(
                    asb.AeroBuildup(airplane=airplane, op_point=op_point).run()
                )

            rows.append(_time("AeroBuildup", f"{topology}, {label}", solve, repeats))
    return rows


def _jsbsim_rows(repeats, sim_seconds, output_dir):
    def load():
        fdm = jsbsim.FGFDMExec(None)
        # The model declares a CSV output, created even when output is disabled.
        fdm.set_output_path(output_dir)
        if not fdm.load_model(JSBSIM_MODEL):
            raise RuntimeError(f"JSBSim could not load {JSBSIM_MODEL}")
        fdm.disable_output()
        fdm.set_dt(JSBSIM_DT_S)
        fdm["ic/h-sl-ft"] = 3000
        fdm["ic/vc-kts"] = 90
        if not fdm.run_ic():
            raise RuntimeError("JSBSim initial conditions failed")
        return fdm

    def simulate():
        fdm = load()
        for _ in range(round(sim_seconds / JSBSIM_DT_S)):
            if not fdm.run():
                raise RuntimeError("JSBSim stopped")

    model = f"bundled {JSBSIM_MODEL} stand-in"
    return [
        _time("JSBSim", f"load {model} and initialize", load, repeats),
        _time(
            "JSBSim",
            f"load and simulate {sim_seconds:g} s at 240 Hz, {model}",
            simulate,
            repeats,
        ),
    ]


def measure(repeats=10, sim_seconds=60.0, import_repeats=5):
    airplanes = _airplanes()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as output_dir:
        return [
            *_import_rows(import_repeats),
            *_neuralfoil_rows(repeats),
            *_vlm_rows(airplanes, repeats),
            *_aerobuildup_rows(airplanes, repeats),
            *_jsbsim_rows(repeats, sim_seconds, output_dir),
        ]


def _cpu_name():
    if sys.platform == "win32":
        import winreg

        key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
            return winreg.QueryValueEx(handle, "ProcessorNameString")[0].strip()
    return platform.processor()


def _commit():
    result = subprocess.run(
        ["git", "describe", "--always", "--dirty"],
        cwd=ROOT,
        check=False,  # no git, no commit id
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() or "unknown"


def _budget(rows):
    median = {row["case"]: row["median_ms"] for row in rows}
    polar = next(
        v for k, v in median.items() if k.startswith("polar") and "xlarge" in k
    )
    lines = [
        "## Budget estimate",
        "",
        (
            f"Illustrative aero base per geometry: {BASE_ALPHAS} VLM angles (default "
            f"mesh) plus {BASE_SECTIONS} NeuralFoil polars (xlarge). The real content "
            "of the base is defined in M2. Parallel time assumes ideal scaling, so it "
            "is a lower bound."
        ),
        "",
        "| Topology | Per geometry | 10 000 geometries, 3 workers |",
        "|---|---|---|",
    ]
    for topology in ("monoplane", "biplane"):
        vlm = next(
            v for k, v in median.items() if k.startswith(f"{topology}, default mesh")
        )
        total_s = (BASE_ALPHAS * vlm + BASE_SECTIONS * polar) / 1000
        lines.append(
            f"| {topology} | {total_s:.2f} s | {total_s * 10000 / 3 / 3600:.1f} h |"
        )
    return lines


def render(rows, repeats):
    versions = ", ".join(f"{name} {version(name)}" for name in LIBRARIES)
    lines = [
        "# M0 library timings",
        "",
        "Generated by `python -m benchmarks.library_timings`; do not edit by hand.",
        "SYNTHETIC geometry: these numbers measure cost, not aerodynamic accuracy.",
        "",
        f"- Date: {date.today().isoformat()}",
        f"- CPU: {_cpu_name()} ({os.cpu_count()} logical processors)",
        f"- OS: {platform.platform()}",
        f"- Python {platform.python_version()}; {versions}",
        f"- Code: {_commit()}",
        f"- One thread; {repeats} timed repeats after a first call (imports: separate).",
        "",
        "| Library | Case | First call [ms] | Median [ms] | Min [ms] | Max [ms] |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {r['group']} | {r['case']} | {r['first_ms']:.1f} | {r['median_ms']:.1f} "
        f"| {r['min_ms']:.1f} | {r['max_ms']:.1f} |"
        for r in rows
    ]
    return "\n".join([*lines, "", *_budget(rows), ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--output", type=Path, default=REPORT)
    args = parser.parse_args()
    report = render(measure(repeats=args.repeats), repeats=args.repeats)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8", newline="\n")
    print(report)
    print(f"written to {args.output}")


if __name__ == "__main__":
    main()
