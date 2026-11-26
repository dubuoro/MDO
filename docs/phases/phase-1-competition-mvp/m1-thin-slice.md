# M1 — End-to-end thin slice (L0)

## Scope

- Simple monoplane geometry, empirical mass, parabolic polar.
- `np_estimate`, analytical backend.
- Simplified take-off.
- `constraints.py`: normalized hard constraints, `F_CUT`.
- Design quantization and basic cache storing raw values.
- Constrained NSGA-II.
- Pareto plot (Plotly/Jupyter) and simple ballast table.

## Done when

- `python main.py optimize --topology mono_high` runs on `reference_dummy` and yields a Pareto front and ballast CSV.
- The same seed reproduces the result.
- Objective mode A or B is decided and recorded with its benchmark.

## Open items and decisions

Assumptions #3, #5, #8, #13 · D003, D006, D007, D008

## Read

[pipeline](../../architecture/pipeline.md), [optimization](../../architecture/optimization.md), [scoring](../../architecture/scoring.md), [geometry-mass-structures](../../architecture/geometry-mass-structures.md)
