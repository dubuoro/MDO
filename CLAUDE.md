# MDO — Multi-fidelity MDO & Digital Twin framework

Local, CPU-only, license-free Python workbench that designs radio-controlled aircraft for the SAE Brasil AeroDesign competition (Regular class): maximize the official flight score under weather and model uncertainty, compare topologies with the same aerodynamic solver, and produce competition deliverables (ballast table, report plots).

`PROJECT_SPECS.md` (v2.5, Portuguese) is the authoritative spec. `docs/architecture/` is its English working version; if they disagree, follow the spec and report the divergence.

## Language

Everything in the repository is **English**: code, identifiers, comments, docs, issues, PRs, commit messages. `PROJECT_SPECS.md` stays as written.

## Git and GitHub workflow

- `main` holds validated code only.
- Untested code lives on a separate branch (`<type>/<issue-number>-<short-slug>`, e.g. `feat/12-atmosphere-model`). It reaches `main` through a PR once tests pass.
- Work is tracked in **GitHub Issues**: start from an issue and link it from the PR (`Closes #12`).
- CI runs on **GitHub Actions**.
- Commits follow **Conventional Commits** with a brief description: `type(scope): description`, e.g. `feat(aero): add polar cache`. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`.
- Commit messages, PRs and issues describe the change only: no mention of Claude or AI tooling, no `Co-Authored-By` trailer, no "Generated with" footer.

## Commands

Use the project `.venv` (setup in `README.md`): `.venv/Scripts/python -m pytest`, `.venv/Scripts/ruff check .`, `.venv/Scripts/ruff format --check .`.

## Hard rules

1. **No invented data.** Regulation values, scoring formulas, catalog data and empirical coefficients come from a cited source. When one is missing, add an explicit `TODO_CONFIRMAR` field with a clearly marked provisional value and log it in `docs/ASSUMPTIONS.md`.
2. **Spec gap or contradiction:** log it in `docs/DECISIONS.md` (context, options, provisional choice, impact) and tell the engineer. A new or changed architectural decision also gets an ADR in `docs/adrs/`.
3. **A physics module is done** when its acceptance tests (`docs/architecture/validation.md`) pass and `docs/models/<module>.md` summarizes equations, assumptions and limits for human review.
4. **"Verified"** means the code does what was intended; **"validated"** means a numerical comparison against a reference (AVL/XFLR5, manufacturer data, previous team aircraft, test). `data/reference_dummy/` is smoke/regression data, never validation.
5. **Check the installed API** of `aerosandbox`, `neuralfoil`, `jsbsim` and `pymoo` before using it; versions are pinned in `requirements.txt` plus lockfile.
6. **Reproducibility:** fixed, recorded seeds; every result stores code, library, catalog, regulation, scoring ruleset and `k_factors` versions.
7. **The regulation file stays `status: "provisional"`** until the target edition is published and confirmed; its results are never presented as final.
8. **Every milestone ends with a runnable command** that produces an artifact. Build M0/M1 on `reference_dummy` first; code before more specification.

## Code invariants

- SI inside `core/`; temperature in K, relative humidity as 0–1, angles in rad. Convert only at boundaries.
- Quantities carry units in their names: `mass_kg`, `span_m`, `temp_K`.
- `evaluate(design, scenarios, fidelity) -> EvalResult` is the stable contract. It never mutates `design`.
- Numba/NumPy kernels take scalars and arrays only; Pydantic objects are built once, at the end of an evaluation.
- `core/` never imports UI libraries.
- The optimizer only ever sees finite values (`F_CUT`, never NaN/inf); only `hard` constraints enter `G`, normalized and dimensionless.
- No `eval()`: formulas are versioned Python, data files hold parameters (hand-edited ones in TOML).
- Windows `spawn` compatible: every entry point has an `if __name__ == "__main__":` guard.

## Where to read before working

| Task touches | Read |
|---|---|
| Goals, principles, stack, deliverables | `docs/architecture/overview.md` |
| Where a file goes | `docs/architecture/structure.md` |
| Schemas, units, axes, fidelity levels, `evaluate` | `docs/architecture/data-model.md` |
| Scoring ruleset, objectives, robustness margin | `docs/architecture/scoring.md` |
| Stage order and cuts | `docs/architecture/pipeline.md` |
| Geometry, mass, CG, landing gear, structures | `docs/architecture/geometry-mass-structures.md` |
| Aerodynamics, stability | `docs/architecture/aerodynamics.md` |
| Propulsion, take-off, trim, mission | `docs/architecture/propulsion-performance.md` |
| Atmosphere, uncertainty, Monte Carlo, ballast | `docs/architecture/robustness.md` |
| Optimizer, constraints, surrogate | `docs/architecture/optimization.md` |
| Cache, parallel execution | `docs/architecture/cache-parallelism.md` |
| JSBSim, telemetry, CFD | `docs/architecture/simulation-telemetry.md` |
| Acceptance tests | `docs/architecture/validation.md` |
| Milestones, what to build next | `docs/phases/README.md` |
| Why the architecture is this way, or changing it | `docs/adrs/README.md` |
