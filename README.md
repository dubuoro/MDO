# MDO

Multi-fidelity Multidisciplinary Design Optimization (MDO) and digital twin framework for radio-controlled aircraft in the SAE Brasil AeroDesign competition, Regular class.

A local, CPU-only Python workbench, free of commercial licenses.

## Status

Early development. Milestone M0 is complete: data schemas, the provisional 2027 scoring ruleset, the atmosphere model, the component catalog and [library timings](docs/benchmarks/m0-library-timings.md). No optimization code yet. Next: [M1 — End-to-end thin slice](docs/phases/phase-1-competition-mvp/m1-thin-slice.md).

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
python main.py optimize --topology mono_high
```

Writes the Pareto front (plot, CSV and run record) to `results/`. Options and limits: [L0 optimization](docs/models/optimization.md).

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
