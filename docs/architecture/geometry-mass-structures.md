# Geometry, mass, landing gear and structures

Bracketed values marked `TODO_CONFIRMAR` are provisional; see [assumptions](../ASSUMPTIONS.md).

## Stage 1 sequence

1. Parametric geometry per topology; add joint/splice mass when span exceeds the maximum section length.
2. Landing gear: tip-back in [12°, 16°], turnover < 55°, propeller and tail clearance (`TODO_CONFIRMAR` ranges).
3. Fast neutral point ([aerodynamics](aerodynamics.md)).
4. Slide the battery to reach `SM ∈ [6%, 15%]` in the full-load case; check internal bounding-box collisions. The reachable-CG window is **widened by `np_err_tol`**; the strict cut happens in stage 2b with the real X_np.
5. Compute CG and inertia for every load case.
6. Empty weight from `weight_sizing` + `spar_sizing`, plus hard-landing loads, motor mount and joints; iterate empty weight ↔ MTOW with a convergence criterion and iteration limit.

## Load cases

`LoadCase` defines at least full (nominal), partial and empty payload, with bay position (`x_payload_m`) and ballast mass. The nominal case meets `SM ∈ [6%, 15%]`; others meet `[SM_env,lo, SM_env,hi]` (`TODO_CONFIRMAR`, provisional [3%, 20%]). Rotation is critical at the **most forward CG** across cases.

## CG refinement (first step of stage 2b)

With the real X_np (independent of battery position), recompute the battery shift without re-running the solver, re-check collisions, recompute CG and inertia of all load cases, then **immediately re-run the landing gear checks**. If the battery does not fit, the violation is the missing shift normalized by usable fuselage length.

## `weight_sizing.py`

- Component buildup: wing spar mass (from `spar_sizing`) + skin/ribs by areal density; fuselage/boom by linear density; tail by areal density; gear by mass/load; motor mount; joints; catalog servos, electronics, battery, motor, propeller; payload fittings.
- Calibration through a few scalar factors `k_i` (one per component group), lognormal prior around 1, Bayesian shrinkage.
- **Calibrated parameters ≤ N_hist / 3.** With `N_hist < 3`, factors stay at the prior and the result warns `uncalibrated`. No free regression over design variables with small `N_hist`.
- Posterior empty-weight uncertainty feeds the mass tolerance prior in `uncertainty.py`.

## `spar_sizing.py`

- Loads: Schrenk-like lift distribution scaled by `n_max · MTOW` with inertial relief of distributed and point masses; hard landing; boom/tail torque. `n_max`, safety factor and sink rate: `TODO_CONFIRMAR`.
- Sizes the section (tube/box) for the target safety factor in bending, shear and, if applicable, buckling/torsion. Material properties come from `data/catalog/` with `source`.
- Outputs spar mass and nominal `EI(y)`, `GJ(y)` (`stiffness_source: "estimate"`, replaced by `"measured"` after a static test).
- Warns on extrapolation outside the validity range.

## `aeroelasticity.py`

Diagnostic indicator: wing torsion margin (maximum Cm) and tail-boom bending margin (maximum elevator). Wide ±50% prior on stiffness. **Hard failure only if it fails with optimistic (+50%) stiffness.** Failure at nominal stiffness only is a warning (optionally a documented additive penalty on empty weight), never part of `G`.

## Manufacturability and logistics (stage 1 or `G`)

Minimum bend radius and buildable thickness, transport section length, joint mass and complexity, field repair access, assembly time (`TODO_CONFIRMAR` limits).
