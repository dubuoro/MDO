# Project phases

Milestones are delivered in order and each ends with a runnable command that produces an artifact. Schedule backwards from the design report and flight dates. Progress lives in GitHub Issues: one GitHub milestone per file below, one issue per scope item.

## Phase 1 — Competition MVP

Delivers a complete L1 + L2 + report flow with plain NSGA-II.

| Milestone | Depends on |
|---|---|
| [M0 — Foundation and measurement](phase-1-competition-mvp/m0-foundation.md) | — |
| [M1 — End-to-end thin slice (L0)](phase-1-competition-mvp/m1-thin-slice.md) | M0 |
| [M2 — Real aerodynamics (L1)](phase-1-competition-mvp/m2-aerodynamics.md) | M1 |
| [M3 — Propulsion, take-off, reduced Monte Carlo](phase-1-competition-mvp/m3-propulsion-takeoff.md) | M2 |
| [M4 — Mass, gear, structure, control](phase-1-competition-mvp/m4-mass-structure-control.md) | M2, M3 |
| [M5a — Direct optimization, cache, parallelism](phase-1-competition-mvp/m5a-optimization.md) | M4 |
| [M5b — Mission, robustness, reports (**MVP**)](phase-1-competition-mvp/m5b-robustness-report.md) | M5a |

## Phase 2 — Acceleration, advanced validation, Digital Twin

Starts after the MVP, so it never delays the aircraft design.

| Milestone | Depends on |
|---|---|
| [M6 — Surrogate optimization (optional)](phase-2-advanced/m6-surrogate.md) | M5a benchmark |
| [M7 — Dynamic validation (L3)](phase-2-advanced/m7-dynamic-validation.md) | M5b |
| [M8 — Workspace UI](phase-2-advanced/m8-ui.md) | M5b |
| [M9 — Telemetry and Digital Twin](phase-2-advanced/m9-digital-twin.md) | M5b, flight data |
| [M10 — CFD / wind tunnel (optional)](phase-2-advanced/m10-cfd.md) | external data |

If team or time runs short, the M1 Pareto is already usable: freeze design decisions by the report dates, even with partial L0/L1 models.

Open item numbers (`#n`) refer to [ASSUMPTIONS](../ASSUMPTIONS.md); `Dnnn` to [DECISIONS](../DECISIONS.md).
