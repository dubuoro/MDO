# MDO

Multi-fidelity Multidisciplinary Design Optimization (MDO) and digital twin framework for radio-controlled aircraft in the SAE Brasil AeroDesign competition, Regular class.

A local, CPU-only Python workbench, free of commercial licenses.

## Status

Early development. Milestones M0 and M1 are complete: an end-to-end L0 flow with component mass, a parabolic polar, a simplified take-off, constrained NSGA-II, an evaluation cache and a ballast table. The models are uncalibrated and the regulation is provisional, so no result is a design recommendation. Next: [M2 — Real aerodynamics](docs/phases/phase-1-competition-mvp/m2-aerodynamics.md).

## Setup

Requires Python 3.13.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install --require-hashes -r requirements.lock
pytest
ruff check .
```

To change a dependency, edit `requirements.txt` and regenerate the lockfile with [uv](https://docs.astral.sh/uv/):

```powershell
uv pip compile --universal --python-version 3.13 --generate-hashes requirements.txt -o requirements.lock
```

## Optimize

```powershell
python main.py optimize --topology mono_high --robust
python main.py report results/mono_high_B
```

`--robust` sizes and constrains take-off at the P90 under uncertainty, and adds the Monte Carlo columns and a P95 ballast table (about 40 times slower per evaluation); `report` writes `report.md` with PNG plots. `--fidelity L1` takes CLmax and the neutral point from the VLM (about 1 s per new geometry, cached in `data/cache/aero.sqlite`).

Writes the Pareto front (plot, CSV, ballast table and run record) to `results/`. Options and limits: [L0 optimization](docs/models/optimization.md).

## Goals

- Maximize the official flight score under weather and model uncertainty.
- Compare topologies (monoplane, biplane, tail and boom variants) with the same aerodynamic solver.
- Model aerodynamics, propulsion, mass and balance, structure, stability and mission energy.
- Produce competition deliverables: ballast table, plots and tables for the design report.
- Calibrate the models with bench and flight data.

## Roadmap

| Phase | Milestones | Outcome |
|---|---|---|
| 1 — Competition MVP | M0–M5b | Optimization, robustness analysis and reports, ready to design the aircraft |
| 2 — Advanced | M6–M10 | Surrogate, 6-DOF validation, UI, digital twin, CFD |

Details in [project phases](docs/phases/README.md).

## Stack

Python with `pymoo`, `AeroSandbox`, `NeuralFoil`, `numba`, `pydantic`, SQLite/Parquet and `Plotly`. `jsbsim` is used from M7.

## Documentation

| Document | Content |
|---|---|
| [Specification](PROJECT_SPECS.md) | Authoritative spec (Portuguese) |
| [Architecture](docs/architecture/README.md) | Modules, pipeline, models and validation |
| [ADRs](docs/adrs/README.md) | Architecture decisions |
| [Phases](docs/phases/README.md) | Milestones and acceptance criteria |
| [Assumptions](docs/ASSUMPTIONS.md) | Open items and provisional values |
| [Decisions](docs/DECISIONS.md) | Spec gaps and provisional choices |

## Contributing

- Everything is written in English.
- Start from a GitHub issue and work on a branch named `<type>/<issue-number>-<slug>`.
- `main` holds validated code only; changes arrive through pull requests.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/) with a brief description.
