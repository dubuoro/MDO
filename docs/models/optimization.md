# L0 optimization (`core/optimization/`, `main.py`)

```
.venv/Scripts/python main.py optimize --topology mono_high
```

Writes `pareto.html`, `pareto.csv`, the [ballast table](ballast_table.md) `ballast.csv` and `run.json` (seed, settings, scenarios, versions, warnings) to `results/<topology>_<mode>/`. Defaults: `reference_dummy` data and scenarios, mode B, seed 1, population 100, 100 generations (about 15 s on the machine of ASSUMPTIONS #9). `--data data/history/2026.toml` calibrates on the 2026 aircraft. Exit code 1, and nothing written, when no design is feasible.

## Search

Constrained NSGA-II (`pymoo`, feasibility first on the summed violations of [the evaluation](evaluation.md)). One topology per run.

| Gene | Range (ASSUMPTIONS #31) | Step (#32) |
|---|---|---|
| `span_m` | 1.0 to the regulation limit | 0.005 |
| `root_chord_m` | 0.30–0.70 | 0.0025 |
| taper ratio (tip / root) | 0.4–1.0 | 0.005 |
| `rect_fraction` | 0–1 | 0.01 |
| `htail_area_m2` | 0.05–0.60 | 0.001 |
| `vtail_area_m2` | 0.02–0.40 | 0.001 |
| `tail_arm_m` | 0.8–2.0 | 0.005 |
| `payload_kg` (mode A only) | regulation minimum payload to mass limit | 0.01 |

Wing incidence and tail aspect ratio come from the aircraft data (D030).

The same seed, code, libraries and inputs give identical files.

## Quantization and cache

`repair.py` snaps every genome to the grid above and writes it back into the population, so duplicate elimination and `evaluate` see the same point.

`cache.py` keeps full evaluations in `data/cache/evaluations.sqlite` (`--cache` selects another file). The key hashes the design, the scenarios, the fidelity level, the versions (code, libraries, catalog, regulation, ruleset, `k_factors`, aircraft data) and the `Setup` options. Values and limits are stored raw; violations and objectives are computed on read.

- A rerun of the default case takes about 6 s instead of 17 s. Within one run, repeats are about 1 % of the evaluations.
- Any change under `core/` invalidates every entry. Old entries stay in the file, about 17 MB per default run: delete it when it grows.

## Limits

- Verified, not validated: nothing here has been compared with a reference.
- The fronts inherit every limit of [the evaluation](evaluation.md): tails shrink to their minimum volumes, and low taper and long tail arms cost almost nothing.
- Convergence is not monitored. On `reference_dummy` in mode B, the best flight points are 78.0, 77.5 and 78.0 (seeds 1 to 3) and 78.5 (seed 1, 300 generations): compare differences below about 1 point across several seeds. Some genes, such as the rectangular fraction, vary freely between near-equal designs.
