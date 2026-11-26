# Evaluation pipeline

`core/evaluate.py` runs a cascade with early cuts **between stages only**: every constraint of a stage is evaluated. Each failure returns a continuous normalized violation with stage and magnitude; unreached stages get sentinel values ([optimization](optimization.md)). Everything is cached.

| Stage | Content | Cut on | Details |
|---|---|---|---|
| 0 (L0) | Span/area/aspect-ratio limits, minimum chords, plausible installed power, motor/propeller/battery compatibility | obviously infeasible regions | [optimization](optimization.md) |
| 1 | Parametric geometry, gear, fast X_np, battery placement, load cases, structure and empty weight | mass non-convergence, collision, invalid gear, unreachable CG (widened window), no structural solution at maximum section | [geometry](geometry-mass-structures.md) |
| 2a (L1) | Aerodynamic database, cached per geometry | solver non-convergence, tip Re below `Re_min_valid` | [aerodynamics](aerodynamics.md) |
| 2b (L1) | Cheap loop: CG refinement, gear re-check, stability, aeroelasticity, powertrain, take-off, trim, mission-lite, landing | static or dynamic instability, SM outside envelope, invalid gear, saturated servos, insufficient CLmax, no elevator authority, `S_TO,q` over limit, over-current, insufficient energy, aeroelastic failure even with optimistic stiffness | [propulsion-performance](propulsion-performance.md) |
| 3 (L2) | Full mission and energy (take-off, climb, laps, cruise, landing) | — | [propulsion-performance](propulsion-performance.md) |
| 4 (L2) | Full Monte Carlo + worst-corner stress test, finalists only | — | [robustness](robustness.md) |
| 5 (L3) | JSBSim dynamic validation, finalists only (M7) | — | [simulation](simulation-telemetry.md) |

## Aero base vs. cheap loop

Stage 2a runs once per aerodynamic geometry and is independent of mass, payload, battery, motor/propeller and internal component positions. Stage 2b works on that base with NumPy/Numba kernels. In mode B the payload bisection wraps all of stage 2b, since payload changes MTOW, structure, CG, stall and rotation speeds, trim and energy.

## Time budget (planning reference, measure in M0)

L0 milliseconds; stage 2a sub-second to a few seconds per geometry (biplane VLM is the slowest), paid once; stage 2b milliseconds to tens of ms including bisection and reduced MC; L3 several seconds. Size population and generations from measurements and monitor the aero-base cache hit rate.
