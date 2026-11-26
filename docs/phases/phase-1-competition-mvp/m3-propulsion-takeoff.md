# M3 — Propulsion, static anchoring, take-off, reduced Monte Carlo (L1)

## Scope

- `prop_data`: APC tables with static bench anchoring at J = 0.
- `battery` (thermal dependence of `R_int`), `motor`, `powertrain`.
- `takeoff.py` in Numba, vectorizable over samples, with prop wash.
- `uncertainty`: common samples for the reduced Monte Carlo.
- `mission_lite`.
- Static thrust bench test of candidate propellers.

## Done when

- Manufacturer curves are reproduced.
- The static point is anchored, or marked `TODO_CONFIRMAR` until the bench test.
- Reference aircraft take-off distance is within a documented tolerance.
- `N_loop` and quantile q are set by benchmark.
- `mission_lite` energy matches a simple balance.

## Fallback

No bench or discharge data: manufacturer data marked `TODO_CONFIRMAR` with a larger quantile margin; schedule the bench test before the final design decision.

## Open items and decisions

Assumptions #4, #7, #10, #14, #18

## Read

[propulsion-performance](../../architecture/propulsion-performance.md), [scoring](../../architecture/scoring.md), [robustness](../../architecture/robustness.md)
