# Conventions, data model and fidelity

## Units and naming

- SI in all of `core/`: m, kg, s, N, W, rad, Pa. Temperature in **K**, relative humidity as **0–1**. °C and % exist only in input files, UI and reports, converted at the boundary by `schemas.py` validators. Degrees only in UI and reports.
- Quantity names carry the unit: `mass_kg`, `span_m`, `dens_kgm3`, `temp_K`.

## Axes

- Geometry and mass: +X nose to tail, +Y right wing, +Z up.
- JSBSim body frame: +X forward. `TODO_CONFIRMAR` on the pinned version: the JSBSim structural frame (CG, gear, aero reference point) may already use +X aft. Check the docs, including the sign of Ixz.
- Conversion happens only in `export_manager.py` / `jsbsim_runner.py`, with a test comparing CG and inertia before and after.

## Static margin

`SM = (X_np - X_cg) / c_ref`, +X aft; SM > 0 is stable. `c_ref` is the area-weighted MAC of the main lifting surfaces (the wing MAC for a monoplane). For multiplanes, stagger, gap and decalage are explicit variables of `parametric.py`, and the adopted `c_ref` is recorded in `ResolvedDesign`.

## Schemas (`core/schemas.py`)

`Regulation`, `AircraftDesign`, `Scenario`, `ScenarioSet`, `LoadCase`, `ResolvedDesign`, `EvalResult`.

- `AircraftDesign`, `Scenario`, `ScenarioSet`, `Regulation` are `frozen=True`.
- `frozen` does not protect containers: collections are `tuple` or NumPy arrays with `flags.writeable = False`, reapplied on unpickling (validator or `__setstate__`).
- Stages that adjust a design (battery slide, CG refinement, mode B payload) create new instances. `model_copy(update=...)` does not validate, so pass the result through `model_validate` or the constructor.
- `ResolvedDesign`: `x_bat_m`, `payload_kg`, `mtow_kg`, `cg_m` per load case, `inertia_kgm2`, `empty_mass_kg`, `cref_m`.
- `EvalResult`: `fidelity_level`, versions, constraints with raw value and limit, normalized violations, stage where cut (if any), `warnings`, `resolved`, `per_scenario`.

## Evaluation contract

```python
evaluate(design, scenarios, fidelity) -> EvalResult
```

- `scenarios` is an immutable `ScenarioSet` (e.g. `hot_humid` critical for take-off, `cold_dense` critical for current/power, plus uncertainty settings). Its hash is part of the cache key.
- `design` is never mutated. The cache key uses the quantized input design.
- `gating="off"` runs without stage cuts and returns raw outputs with violation flags (sensitivity analysis, false-cut audit).
- Pydantic objects are built once, at the end; the inner loop works on scalars and NumPy arrays.

## Fidelity levels

| Level | Content | Stages | Use |
|---|---|---|---|
| L0 | Empirical mass, parabolic polar, fast X_np, simplified take-off, geometric checks | 0, 1 (+ simplified checks) | Screening, DOE, initial battery placement |
| L1 | Single solver with cached aero base, drag buildup, propeller data, spar sizing, cheap loop (load cases, trim, take-off with reduced MC, mission-lite), static and linear dynamic stability | 0, 1, 2a, 2b | Optimizer default |
| L2 | L1 + full mission + full Monte Carlo | L1 + 3, 4 | Finalists, ballast table |
| L3 | JSBSim 6-DOF with virtual pilot | L2 + 5 | Finalist validation (M7) |

- Stage order for sentinels: 0, 1, 2a, 2b, 3, 4, 5.
- Each level's `G` contains only the constraints of its executed stages.
- Surrogates are trained and used per level.
- An NSGA-II population never mixes levels: on switching L0 → L1 the whole population is re-evaluated, or switching is forbidden (decided in M5a).
