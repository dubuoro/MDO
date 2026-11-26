# M2 — Real aerodynamics and aero database (L1)

## Scope

- `airfoil_db` with `Re_min_valid`.
- `aero_model`: single solver, section stall, drag buildup.
- `aero_database` with level A cache.
- `np_estimate`, coarse VLM backend.
- `stability`: static and linear dynamic modes.
- Flaps, if the regulation allows them.
- Tip Reynolds constraint.

## Done when

- V&V against AVL/XFLR5 on simple cases and a reference biplane.
- Solver consistency test (monoplane: single solver vs. AeroBuildup).
- `np_err_tol` measured.
- Mode eigenvalues match AVL or an analytical case.
- Polar and neutral point are coherent on the reference aircraft.

## Fallback

No AVL/XFLR5: compare with theory and a refined VLM; label results "verified", not "validated".

## Open items and decisions

Assumptions #16, #17, #18 · D004, D005, D009

## Read

[aerodynamics](../../architecture/aerodynamics.md), [cache-parallelism](../../architecture/cache-parallelism.md), [validation](../../architecture/validation.md)
