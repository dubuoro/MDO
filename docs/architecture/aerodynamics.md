# Aerodynamics and stability

## Fast neutral point (`np_estimate.py`, L0)

**Analytical backend** (monoplane with conventional tail only):

$$ X_{np} \approx X_{ac,w} + \bar c_w\,\eta_t V_H \frac{a_t}{a_w}\left(1-\frac{d\epsilon}{d\alpha}\right) - \Delta_{fus}, \qquad V_H = \frac{S_t l_t}{S_w \bar c_w} $$

- `l_t`: wing aerodynamic center to tail aerodynamic center (not to CG, which would be circular).
- `a_w`, `a_t` corrected for finite aspect ratio; `dε/dα ≈ 2 a_w / (π AR_w)`; `Δ_fus` fuselage destabilizing effect (e.g. Multhopp); parametric power-effect correction.

**Coarse VLM backend** (mandatory for biplanes/multiplanes, T-tail, twin boom): a few hundred panels, one angle of attack, X_np only.

`np_err_tol` is the estimator error (fraction of `c_ref`) measured against full VLM in M2; it widens the stage 1 CG window. If `|X_np,L1 - X_np,L0|` exceeds it, stage 2a warns to recalibrate.

## Aerodynamic database (stage 2a)

- **Single solver for every topology:** AeroSandbox VLM + NeuralFoil section polars for viscous terms + section stall criterion (local `cl` vs. 2D `cl_max` at spanwise stations) for 3D CLmax. VLM captures multiplane interference. `AeroBuildup` is a cross-check (and may contribute fuselage terms); it replaces VLM on monoplanes only if the M2 consistency test shows agreement within a documented tolerance.
- NeuralFoil with `Ncrit ≈ 5–7` (covered wing); polar cache by (airfoil, Re, Ncrit, flap).
- Conservative, calibratable CLmax reduction (`k_clmax`).
- Drag buildup: fuselage, boom, gear, struts, interference, control gaps, roughness. No commercial-aviation equations.
- Flaps (only if the regulation allows, `TODO_CONFIRMAR`): chord, span and take-off deflection are variables; deflected polars (e.g. `Airfoil.set_TE_flap`, check API); increments of CLmax, CD, Cm and hinge moment.
- Each airfoil declares `Re_min_valid` with source. Hard constraint `(Re_min_valid - Re_tip) / Re_min_valid ≤ 0` at stall/approach speed; warning if the `cl_max` drop from reference to tip Re exceeds tolerance.
- Control surface effectiveness reduced for gaps (parameter, 15–25%).

**Tables** over α, δe, δf and Re scale (so speed/MTOW changes need no solver run): CL, CD, Cm (fixed reference point, transfer to CG is analytical), X_np, 3D CLmax, static, dynamic and control derivatives, hinge coefficients.

## Stability (`stability.py`, stage 2b)

- Static: X_np, SM per load case, `Cm_α < 0`, `Cn_β > 0`, `Cl_β < 0`.
- Linear modes from database derivatives and `mass_balance_3d` inertia (Ixx, Iyy, Izz, Ixz): short period, phugoid, Dutch roll, roll, spiral.
- Hard: short period and Dutch roll stable (minimum damping `TODO_CONFIRMAR`). Soft: spiral time-to-double below limit warns.
- Hinge moment vs. servo torque.
