# Overview

A local, license-free Python CAE workbench replacing static conceptual sizing for SAE Brasil AeroDesign (Regular class).

## Goals

1. Compare topologies (high-wing monoplane, biplane, conventional/T tail, twin boom) under one regulation and one aerodynamic solver.
2. Maximize the official flight score; explore the Pareto front of payload, empty weight and robustness margin.
3. Stay robust to weather (cold/dense morning vs. hot/humid afternoon) and to model uncertainty (thrust, CLmax, real weight, drag, structural stiffness).
4. Model real subsystems: LiPo battery, brushless motor, propeller (APC/BEMT + static anchoring), servos, landing gear, prop wash, primary structure (spar).
5. Estimate 3D mass, CG and inertia, including joints, over the load-case envelope.
6. Guarantee controllability, trim and linear dynamic stability.
7. Model the mission and energy: minimal version in the loop (L1), full version for finalists (L2).
8. Validate finalists in a 6-DOF simulator (post-MVP).
9. Close the loop with telemetry and ground tests through prior-based calibration.
10. Generate competition deliverables.

## Design principles

| Principle | Meaning |
|---|---|
| Thin slice first | M1 already produces a payload vs. empty weight Pareto with simple models; modules are then upgraded without breaking interfaces. |
| Code before specification | Design doubts are resolved by implementing M0/M1 and recording them in `docs/DECISIONS.md`. |
| Competition MVP before speed/UI | M0–M5b deliver L1 + L2 + report with plain NSGA-II, no surrogate, JSBSim or UI. |
| Progressive fidelity | Levels L0–L3; every result carries its level; levels never mix in a population. |
| Aero base × cheap loop | Aerodynamics is computed once per geometry and cached; mass, CG, trim, take-off, energy and reduced Monte Carlo reuse it. |
| One solver for all topologies | Avoids systematic monoplane/biplane bias. |
| Stable interfaces | `schemas.py` and the `evaluate` signature are frozen early. |
| SI in the core | Conversions only at boundaries. |
| UI decoupled | `core/` never imports UI libraries. |
| Continuous normalized penalties | A violation is a dimensionless magnitude, never a boolean. |
| Soft stays out of `G` | Soft items go to `EvalResult.warnings`, optionally a documented additive penalty. |
| Finite values only | Cut candidates get `F_CUT`. |
| No code in data | Formulas in Python, parameters in data files. |
| Surrogate only filters | Optional; nothing reaches the final Pareto without real physics. |
| Versioned two-level cache | Designs are quantized before evaluation. |
| Explicit uncertainty | Poorly known parameters are distributions. |
| The optimizer exploits model errors | Exploitable models (weight vs. span, battery vs. energy) get minimal physics or their own constraint. |
| Measure before optimizing | Time budgets are hypotheses measured in M0. |
| Immutable designs | Resolved state returns in `EvalResult.resolved`. |

## Stack

| Concern | Libraries |
|---|---|
| Optimization | `pymoo` (NSGA-II, mixed variables, CMA-ES), `scipy` |
| Sensitivity / DOE | `SALib` (Sobol, Morris), `scipy.stats.qmc` |
| Aerodynamics | `AeroSandbox` (VLM; `AeroBuildup` as cross-check only), `NeuralFoil` |
| Flight simulation | `jsbsim` (M7) |
| Acceleration | `numba` (`@njit(cache=True)`); `scikit-learn` for surrogates (M6) |
| Data | `pydantic`, `pandas`, `pyarrow` |
| Calibration | `scipy.optimize`, `emcee` |
| Visualization | `Plotly` (required), `PyVista` (optional) |
| UI (M8) | `NiceGUI` or `PySide6` |
| Persistence | SQLite (WAL), Parquet, TOML (hand-edited), JSON (generated) |
| Quality | `pytest`, `ruff`, `mypy` (optional), CI |
| Optional exports | `.avl`, `.dat`, JSBSim XML, `openvsp` |

## Competition deliverables (`report_builder.py`)

- Pareto plots per topology with trade-off justification, stating the single solver.
- Sensitivity results.
- Polars, static and dynamic stability, spar loads and margins.
- Ballast table with its assumptions and CG envelope.
- Predicted vs. measured comparison, once flights exist.
- CSV/PDF/PNG exports for the design report and presentation.
