# ADR-0001: Local, CPU-only Python with open-source libraries

**Status:** Accepted (spec v2.5 §1, §3)
**Date:** 2026-11-26

## Context

The team needs to replace static conceptual sizing with an MDO workbench, without commercial licenses, on ordinary computers.

## Decision

Python, running locally on CPU: `pymoo`, `AeroSandbox` + `NeuralFoil`, `numba`, `pydantic`, SQLite/Parquet, `Plotly`. Versions pinned with a lockfile. `core/` never imports UI libraries.

## Alternatives considered

- Commercial CAE tools: license cost.
- CFD (SU2/OpenFOAM) in the main loop: high effort and low confidence at low Reynolds with transition.

## Consequences

- Runs on team hardware; every dependency is inspectable.
- Performance depends on caching, Numba and multiprocessing, which must work on Windows `spawn`.
- Library APIs change between versions and must be checked against the installed one.
