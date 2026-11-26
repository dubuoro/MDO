# Verification and validation

Tests run in CI. V&V results are summarized in `docs/models/`. `reference_dummy` results count as regression, not validation.

| Module | Acceptance test |
|---|---|
| `atmosphere` | ISA density at sea level and known altitudes; moist air vs. psychrometric tables; density falls with RH and T; K/fraction inputs |
| `scoring` | Golden cases: conditional edges, caps, steps, zero score |
| `parametric` | Areas, MAC, aspect ratio, tail volumes and `c_ref` (mono and multi) vs. hand calculations |
| `mass_balance_3d` | CG/inertia of elementary bars/boxes vs. analytical; axis transforms; correct CG per load case; envelope |
| `landing_gear` | Tip-back/turnover on known geometries; re-check triggered after stage 2b CG refinement |
| `np_estimate` | Analytical vs. full VLM/AVL on simple monoplanes; coarse vs. full VLM on multiplanes; `np_err_tol` measured and documented |
| `aero_model` | Rectangular wing and reference biplane vs. theory/AVL/XFLR5 (`CL_α`, e, X_np); airfoils vs. low-Re published data |
| `aero_model` consistency | Single solver vs. `AeroBuildup` on a monoplane within documented tolerance |
| `aero_database` | Deterministic; key independent of mass, payload, battery, motor/propeller; interpolation matches solver off-grid |
| flaps (if allowed) | Increments vs. published deflected-airfoil data; coherent hinge moment |
| `stability` | SM and derivatives vs. AVL; SM sign convention; mode eigenvalues vs. AVL or analytical |
| `spar_sizing` | Beam analytical solutions (bending, shear, torsion); monotonic with load; extrapolation warning |
| `aeroelasticity` | Beam/plate analytical; nominal-only failure warns and never enters `G` |
| `weight_sizing` | Reproduces reference aircraft mass; factors ≤ N_hist/3; posterior reported; no free regression |
| `powertrain` | Manufacturer curves, J = 0 bench point, one measured discharge including `R_int(T)` |
| `takeoff` | Constant thrust/drag analytical case, then previous team aircraft; vectorized equals scalar |
| `trim` | Analytical moment equilibrium; known limit authority case; most forward CG is critical |
| `mission_lite` / `mission` | Energy balance on simple cases; mutual consistency (difference documented) |
| `uncertainty` | Same seed → same samples; reproducible worst corner; sourced distributions |
| `monte_carlo` | Percentile convergence with N; known distributions match analytical; reduced vs. full quantile within tolerance |
| `ballast_table` | Payload falls with density altitude; consistent with `takeoff.py` at the margin; CG envelope respected |
| `constraints` | Violations in [0.01, 10]; fixed `G` per level; only hard; no intra-stage early exit |
| `constraints` ordering | Property test: any A cut at stage k and B passing k give CV(A) > CV(B), including violations far above `G_CLIP`; 2a and 2b distinct |
| `evaluate` (`F_CUT`) | Cut candidates have finite objectives and are excluded from hypervolume |
| `design_space` / `encode` / `repair` | Deterministic; fixed size; no integer catalog IDs; idempotent quantization; repair writes genome and removes duplicates |
| `diagnostics` | Correct cut rates, collisions, duplicates, hit rates and false-cut audit |
| `refine` | Never worsens the origin's robust score; respects constraints and seed |
| `schemas` / `evaluate` | Same design hash before and after; mutation raises; `writeable=False` survives pickle; `model_copy` followed by validation; accepts `ScenarioSet` |
| `export_manager` | Axis round trip preserves CG and inertia; convention checked on pinned version |
| `jsbsim_runner` | Trivial model vs. own integration; conservation; dt convergence |
| `pilot` | Closed-loop stable on ≥ 3 configurations (including biplane and high Iyy) without manual tuning |
| `saea_engine` | ZDT and known constraints; surrogate does not alter the real Pareto; hypervolume comparison |
| `cache` | Same input → same hash; physics/lockfile change misses; docs/tests change hits; level A independent of mass/propulsion; raw values survive `G_CLIP` change; no corruption under concurrency |
| `parallel` | Correct on Windows spawn; no Numba recompile per worker; deterministic reduced MC |
| `calibrator` | Synthetic recovery: true factors inside the posterior |
| **System** | Previous team aircraft: mass, CG, `S_TO` and stall speed within documented tolerances; divergences become calibration or model fixes |
