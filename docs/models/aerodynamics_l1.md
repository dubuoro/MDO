# L1 aerodynamics of the monoplane (`core/aerodynamics/aero_model.py`)

Status: **verified** against Helmbold's slope and the L0 neutral point (`tests/test_aero_model.py`); **not validated**: no AVL/XFLR5 comparison yet (M2 acceptance). Airfoils are provisional (ASSUMPTIONS #36).

`analyze(design, speed_mps, rho_kgm3, temp_K, fuselage_np_shift)` returns lift slope, zero-lift angle, section-stall CLmax, neutral point and a polar. `x` is measured from the wing root leading edge, positive aft, as at L0.

## Method

- Geometry from the design: straight quarter-chord line, rectangular inner part then linear taper, wing twist equal to the incidence, tail at `tail_arm_m` behind the wing quarter chord, no fuselage, same height as the wing.
- AeroSandbox `VortexLatticeMethod`, 6 spanwise by 8 chordwise panels per section, eight angles of attack from -2° to 12°; the airfoil camber enters the VLM.
- **Section stall:** the VLM is linear, so each wing strip's `cl` is linear in alpha. A strip stalls when `cl` reaches the 2D `cl_max` of NeuralFoil at the strip's Reynolds number (`n_crit` 7, "medium" model); the first strip sets `alpha_stall` and `cl_max`. Viscous lift loss before stall is not modelled.
- **Drag:** induced drag of the VLM plus section profile drag (NeuralFoil `cd` at the strip's `cl` and Reynolds number) of wing and tail. No fuselage, boom, gear, interference or gaps yet.
- **Neutral point:** `x_ref - (Cm_alpha / CL_alpha) c_ref`, minus the L0 fuselage shift (`stability.fuselage_np_shift`). The tail's dynamic pressure comes from the VLM, so `tail_efficiency` is not applied.
- Air: viscosity by Sutherland's law.

## Reference aircraft (synthetic), 13 m/s

CL_alpha 4.19 per rad (Helmbold 4.04), zero-lift angle -9.8°, CLmax 2.08 (the synthetic L0 value is 2.0), neutral point 0.0097 MAC behind the L0 estimate. About 0.7 s per call.

## Aero database (`aero_database.py`) and L1 evaluation

`AeroCache.base(design)` returns the aero base of a geometry: `analyze_speeds` at 8, 12 and 16 m/s in reference air (the VLM runs once, only the polars repeat, about 0.9 s). Queries map speed, density and temperature to the equivalent reference speed. The key holds the aerodynamic variables (not the vertical tail, payload or masses), airfoils, `n_crit`, the grid, and the hash of `core/aerodynamics`, `core/geometry` and the lockfile. In memory, plus SQLite when given a path (`data/cache/aero.sqlite` from the CLI).

`evaluate(..., "L1")` replaces two L0 results (D036): the take-off CLmax (wing alone, at 12 m/s) and the neutral point that places the CG. Drag, thrust and mass stay L0. It warns when the L1 and L0 neutral points differ by more than `np_err_tol`. A non-physical VLM result (lift slope outside 0 to 4 pi) fails the hard constraint `aero_solver`. `python main.py optimize --fidelity L1` runs it.

## Limits

- A section shorter than 10 % of the semi-span (rectangular fraction near 0 or 1) is merged by moving the break, which changes the planform area by a few percent; otherwise the VLM panels are ill-conditioned.
- CLmax is the wing alone: the tail is untrimmed, and its lift would inflate it.
- Monoplane with a conventional tail only; the topology check is the design schema's.
- One speed per call: the polar does not rescale with Reynolds number.
- NeuralFoil `analysis_confidence` is not checked.
- The VLM drag gave an Oswald efficiency near 1: induced drag only, panels are coarse.
- No flaps, dynamic stability or tip Reynolds constraint; no parallel workers for the cache yet.

## Consistency with AeroBuildup

Verified on the reference monoplane (`tests/test_aero_consistency.py`): AeroBuildup gives a 18 % higher `CL_alpha`, a zero-lift angle 3.3 deg more negative and a neutral point 0.27 MAC aft of the VLM's. The VLM neutral point is the one that agrees with the L0 estimate (`np_err_tol`), so the VLM stays the single solver (D037) and AeroBuildup is only a cross-check. Not validated: no AVL/XFLR5 reference yet.

## Biplane

Status: **verified** (limits and a theorem), not validated: there is no AVL/XFLR5 run and no team biplane.

- **Design:** `topology = "biplane"` adds a rectangular, untapered lower wing (`lower_span_m`, `lower_chord_m`) with the upper wing's airfoil, `gap_m` below it. `stagger_m` > 0 when the upper wing is ahead (quarter chords `stagger_m` apart), `decalage_rad` = upper minus lower incidence.
- **Geometry:** `wing_area_m2` is the sum of both wings, `mac_m` (the `c_ref`) their area-weighted mean, `aspect_ratio = span_m**2 / wing_area_m2` (single-span shortcut), tail volumes use the totals.
- **Solver:** the same VLM, NeuralFoil polars and section-stall criterion; the strips of both wings enter the stall search (`stall_y_m` does not say which wing), `CLmax` is the sum of both wings' lift over the total area at the first stalled strip, the minimum tip Reynolds uses the smaller tip chord. The lower wing's panels are told apart by being below mid-gap. A lower wing whose trailing edge reaches the tail raises `AeroFailure`.
- **Checks** (`tests/test_biplane.py`): the monoplane results are unchanged to 1e-9; with the lower wing ten spans below, `CL_alpha * S` equals the sum of the two isolated wings within 5 %; Munk's stagger theorem (NACA Report 151, 1923): Oswald efficiency 1.1317 at zero stagger against 1.1362 at 0.15 m (0.4 %); stall angle falls as decalage grows (0.405, 0.396, 0.387 rad at -0.05, 0, +0.05): the upper wing root is the limiter and a more loaded lower wing unloads it.
- **Example** (upper wing as the reference monoplane, lower 1.6 m by 0.35 m, gap 0.30 m, no stagger or decalage): `CL_alpha` 3.06 per rad against 4.13 (over 1.47 m2 instead of 0.91 m2), Oswald efficiency 1.13 against 1.02, neutral point 0.165 m against 0.237 m, `CLmax` 1.83 against 2.05.
- **Limits:** no struts, no interference drag, no fuselage; the lower wing is straight, rectangular, without dihedral and with the upper wing's airfoil; `evaluate` refuses biplanes (L0 mass, take-off and the analytical neutral point are monoplane models); no separate coarse VLM backend (the L1 resolution is already coarse).
- **Panel ownership:** the lower wing's panels are identified by their index in the VLM mesh (wings are meshed in order, both sides of each segment), not by height, which fails at small gaps or large twist; a mismatch with the tail split raises `AeroFailure`.
- **Caveats:** `oswald_efficiency` uses `span_m**2 / S_total` as the aspect ratio, so it reads above 1 for a biplane; anything feeding it into an L0-style drag formula inherits that. `stability.derivatives` works on a biplane but keeps `b_ref = span_m`. The analytical `neutral_point` refuses a biplane.
