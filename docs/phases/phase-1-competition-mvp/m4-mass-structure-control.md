# M4 — 3D mass, landing gear, structure, controllability

## Scope

- `mass_balance_3d`: load cases and CG envelope.
- `landing_gear`, including the re-check after CG refinement.
- `spar_sizing`.
- `weight_sizing`: component buildup + calibrated factors.
- `aeroelasticity` as a diagnostic (warnings stay out of `G`).
- `trim` at the most forward CG.

## Done when

- CG and inertia are verified per load case.
- Gear re-check after CG shift is tested.
- Trim and rotation are tested.
- `spar_sizing` matches analytical solutions.
- Predicted vs. real empty weight of the previous aircraft, with at most N_hist/3 calibrated factors and reported posterior.
- `aeroelasticity` records `stiffness_source`.

## Fallback

Little or no history: factors stay at the prior (`uncalibrated`) with a larger mass margin; calibrate on the first weighed prototype.

## Open items

Assumptions #6, #15

## Read

[geometry-mass-structures](../../architecture/geometry-mass-structures.md), [propulsion-performance](../../architecture/propulsion-performance.md)
