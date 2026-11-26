# M5a — Direct optimization (L1), cache, parallelism

## Scope

- `design_space`: mixed variables, `encode`, quantization, `F_CUT`.
- `repair`.
- `problem` per topology, plain NSGA-II at L1, objective mode from M1.
- `parallel`: spawn-safe on Windows.
- Two-level cache (SQLite WAL).
- `diagnostics`.
- `sensitivity`: Morris, then Sobol, with `gating="off"`.
- Convergence benchmark.

## Done when

- A Pareto front compares at least 2 topologies (e.g. monoplane vs. biplane) with real L1 evaluation, running correctly on Windows.
- Optimizer telemetry report (cuts per stage, cache hit rates, false-cut audit).
- The same seed gives the same result.
- The benchmark records whether M6 is needed and whether internal propulsion enumeration pays off.

## Fallback

Windows/Numba/spawn problems: run serially with the level A cache and reduce population and generations using the M0 benchmark.

## Decisions

Propulsion selection strategy, level switching policy ([pending ADRs](../../adrs/README.md)) · D003, D006, D007

## Read

[optimization](../../architecture/optimization.md), [cache-parallelism](../../architecture/cache-parallelism.md)
