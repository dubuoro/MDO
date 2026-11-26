# M7 — Dynamic validation of finalists (L3)

## Scope

- Decide JSBSim vs. own 6-DOF.
- `jsbsim_runner`, `pilot` (gains from the linear model), `flight_tests` (crosswind take-off, gust, pulse, landing).
- `controller_limited` classification.

## Done when

- JSBSim and `takeoff.py` agree within a configurable limit, with alerts beyond it.
- Time step convergence test passes.
- Pilot is stable on at least 3 configurations without manual tuning.
- Simulated modes are coherent with linear modes.

## Open items and decisions

Assumptions #19 · D002

## Read

[simulation-telemetry](../../architecture/simulation-telemetry.md), [data-model](../../architecture/data-model.md) (axes)
