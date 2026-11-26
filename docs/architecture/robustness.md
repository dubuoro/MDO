# Atmosphere and robustness

The in-loop reduced Monte Carlo is defined in [scoring](scoring.md).

## Atmosphere (`atmosphere.py`)

Psychrometric model (T in K, RH 0–1, P in Pa): saturation pressure `e_s(T)`, partial pressure `e = RH · e_s`, moist air density `ρ(h, T, P, RH)`. Corrects lift, thrust and motor cooling. Wind profile with vertical gradient, headwind and crosswind.

## Scenarios

At least two operating points in a `ScenarioSet` (e.g. A: 18 °C / 50% RH; B: 34 °C / 75% RH at field altitude), declared in °C/% in TOML and converted at the boundary. Field altitude and typical weather: `TODO_CONFIRMAR`.

## Uncertainty (`uncertainty.py`)

Priors, each with a recorded source or rationale and updated by telemetry: CLmax, CD0, static and dynamic thrust, real mass, CG position, runway friction, battery `R_int` (including thermal sensitivity), propeller efficiency, stiffness (EI, GJ), wind. Exposes:

- the common sample set for the reduced MC (only parameters needing no aero/structural re-run);
- the deterministic worst corner (`TODO_CONFIRMAR` values), for stress testing and diagnostics.

## Monte Carlo and margin policy

`monte_carlo.py` propagates all uncertainties on finalists (LHS/Sobol), including those requiring aero or structural re-runs. The ballast table uses a conservative percentile (e.g. configurable P95 of `S_TO`), because failing to take off costs far more than carrying a few grams less. Reduced (L1) and full (L2) percentiles are compared to check the loop quantile is not optimistic.

## Ballast table (`ballast_table.py`)

For each final Pareto aircraft: **maximum admissible payload × (density altitude, temperature, headwind)**, as CSV and plot, with the applied margin stated in the legend. Every point also checks the load-case CG envelope (SM and elevator authority). Reuses the level A cache, so the sweep costs only the cheap loop.
