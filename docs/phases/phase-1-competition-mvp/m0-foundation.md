# M0 — Foundation and measurement

## Scope

- Repository, pinned `requirements.txt` + lockfile, CI running `pytest`.
- `core/schemas.py`: frozen models, K / humidity fraction, validators, `ScenarioSet`, `LoadCase`.
- Versioned regulation TOML with `status: "provisional"`.
- Scoring ruleset registry with golden tests.
- `core/environment/atmosphere.py`.
- `data/reference_dummy/` with manufacturer data and sources.
- Library timing benchmark: NeuralFoil, VLM (monoplane and biplane), AeroBuildup, JSBSim.

## Done when

- Atmosphere and ruleset golden tests pass (synthetic cases marked).
- `reference_dummy` loads and validates against the schema.
- Immutability and pickle tests pass.
- A report with measured timings exists.

## Open items and decisions

Assumptions #1, #2, #9, #20 · D001

## Read

[data-model](../../architecture/data-model.md), [scoring](../../architecture/scoring.md), [robustness](../../architecture/robustness.md), [structure](../../architecture/structure.md)
