# MDO

Multi-fidelity Multidisciplinary Design Optimization (MDO) and digital twin framework for radio-controlled aircraft in the SAE Brasil AeroDesign competition, Regular class.

A local, CPU-only Python workbench, free of commercial licenses.

## Status

Planning. The specification and architecture are written; there is no code yet. Work starts at [M0 — Foundation and measurement](docs/phases/phase-1-competition-mvp/m0-foundation.md).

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

## Planned stack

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
