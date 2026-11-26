# M6 — Surrogate-assisted optimization (optional)

Start only if the M5a benchmark shows direct NSGA-II does not converge within budget.

## Scope

- `surrogate`: feasibility classifier + per-level regressors trained only on fully evaluated points.
- `saea_engine`.

## Done when

- With the same L1 evaluation budget as M5a, SAEA hypervolume is at least that of direct NSGA-II.
- The final Pareto front is 100% re-evaluated at L1.

## Read

[optimization](../../architecture/optimization.md)
