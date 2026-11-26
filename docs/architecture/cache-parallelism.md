# Cache and parallel execution

## Deterministic two-level cache (`cache.py`)

Designs are quantized (per-variable step in `design_space.py`, fine enough for local refinement) **before** evaluation; hash and evaluation use the same design. Quantization is idempotent.

| Level | Stores | SHA-256 key |
|---|---|---|
| A | aero base | aerodynamic variables only (surfaces, airfoils, fuselage/boom/gear, flaps, stagger/gap/decalage) + airfoil file hashes + aero code hash + aero `k_factors` hash + Re grid. No mass, payload, battery, motor/propeller or internal positions |
| B | full evaluation | quantized design + regulation + `ScenarioSet` + ruleset and `scoring_params` + objective mode and reduced MC settings (`N_loop`, q, seed) + physics code hash + library lockfile hash + catalog hash + `k_factors` hash + fidelity level |

- Open key gaps are logged in [decisions](../DECISIONS.md).
- **Physics code hash:** content of the result-affecting files in `core/` (excluding `ui/`, `tests/`, `docs/`, `exporters/`, `telemetry/`) plus per-module version constants. Docs or commits without physics changes keep the cache; the commit hash is metadata only.
- Cache **raw** constraint values and limits; normalization, `G_CLIP` and `F_CUT` are applied on read.
- SQLite in WAL mode with a **single writer process**; lookups also happen in the main process before dispatch.
- Expect most speed-up from level A; level B mainly helps resumes, reruns and objective changes. New calibration invalidates old entries through the `k_factors` hash.

## Parallel execution (`parallel.py`, Windows `spawn`)

- `if __name__ == "__main__":` in every entry point.
- `@njit(cache=True)` on numeric functions; compile and warm up in the main process **before** creating the pool.
- One `ProcessPoolExecutor` per optimization, reused across generations; its `initializer` imports `aerosandbox`/`neuralfoil`, loads catalogs and warms the polar cache.
- Small serializable tasks (dicts/arrays). Reapply `writeable=False` after unpickling.
- `OMP_NUM_THREADS = MKL_NUM_THREADS = OPENBLAS_NUM_THREADS = 1` in workers; `n_workers = physical cores - 1`.
- Workers return results (including new aero bases); only the main process writes. Reduced MC samples come from a common fixed seed.
