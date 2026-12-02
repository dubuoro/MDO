# Linear flight modes (`core/aerodynamics/stability.py`)

Status: **verified** (hand-built matrices, closed-form short period, sign checks), not validated against AVL/XFLR5.

## Method

1. Trim: `CL = m g / (q S)` at the given speed and density; alpha from the L1 polar (`analyze`); total `CD` from the same polar.
2. Derivatives: `asb.VortexLatticeMethod.run_with_stability_derivatives` on the L1 airplane plus a vertical fin (area `vtail_area_m2`, arm `tail_arm_m`, aspect ratio `VTAIL_ASPECT_RATIO`), moments about the caller's CG. Forces come in wind axes, moments in body axes; the rotation by alpha between body and stability axes is neglected.
3. Longitudinal matrix, states `(u, w, q, theta)`, level flight, `CL_u = CD_u = Cm_u = 0`, `Cm_alpha_dot` neglected: `Xu = -2 CD qS/(mU)`, `Xw = (CL - CD_alpha) qS/(mU)`, `Zu = -2 CL qS/(mU)`, `Zw = -(CL_alpha + CD) qS/(mU)`, `Zq = -CL_q qS c/(2mU)`, `Mw = Cm_alpha qS c/(Iyy U)`, `Mq = Cm_q qS c^2/(2 Iyy U)`.
4. Lateral matrix, states `(v, p, r, phi)`: side force, roll and yaw moment derivatives per `v, p, r`; roll and yaw accelerations from the inverse of `[[Ixx, -Ixz], [-Ixz, Izz]]`.
5. Modes from `numpy.linalg.eigvals`: short period and phugoid by root magnitude; Dutch roll is the complex lateral pair, roll the larger real root, spiral the smaller. `zeta = -Re/|lambda|` for a pair, +-1 for a real root; time-to-double `ln 2 / Re` for `Re > 0`, else infinity.

Inertia, mass, speed, density and CG are inputs (D009); nothing here estimates inertia.

## Limits

- No fuselage: `Cn_beta` is overestimated (the fuselage destabilizes).
- No dihedral and no high-wing effect in the VLM geometry, so `Cl_beta` is about zero and the **spiral comes out strongly unstable** on the reference design (time-to-double about 2 s at the demo inputs). Read the spiral as a worst case until the geometry carries dihedral.
- Inviscid VLM derivatives; propeller thrust and slipstream effects neglected; speed derivatives zero (incompressible).
- Phugoid follows the coupled matrix, not the Lanchester `sqrt(2) g/U`: with low pitch stiffness it is well below it (0.62 against 1.07 rad/s on the reference design).
- Fin aspect ratio, damping limits and demo radii of gyration are `TODO_CONFIRM` (ASSUMPTIONS #39). Single-fin, single-plane monoplane only; flaps not modelled.

## Command

`.venv/Scripts/python -m core.aerodynamics.stability [--data model.toml] [--mass-kg 8] [--speed-mps 13]` prints the mode table for the reference design.

## Notes from review

- `fuselage_np_shift` is applied to the pitch stiffness: `Cm_alpha += CL_alpha * shift`, the same shift the L1 neutral point uses.
- A coupled roll-spiral oscillation (two complex lateral pairs) is not a standard case: the faster pair is the Dutch roll and the slower pair is reported as both `roll` and `spiral`.
- Moments are taken about a reference at `z = 0` (no vertical CG input), so `Cl_beta` and `Cl_r` depend on that choice. The `Ixz` input should be the stability-axis value.
