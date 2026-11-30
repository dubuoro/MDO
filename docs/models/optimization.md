# L0 optimization (`core/optimization/`, `main.py`)

```
.venv/Scripts/python main.py optimize --topology mono_high
```

Writes `pareto.html`, `pareto.csv` and `run.json` (seed, settings, scenarios, versions, warnings) to `results/<topology>_<mode>/`. Defaults: `reference_dummy` data and scenarios, mode B, seed 1, population 100, 100 generations (about 15 s on the machine of ASSUMPTIONS #9). `--data data/history/2026.toml` calibrates on the 2026 aircraft. Exit code 1, and nothing written, when no design is feasible.

## Search

Constrained NSGA-II (`pymoo`, feasibility first on the summed violations of [the evaluation](evaluation.md)). One topology per run.

| Gene | Range (ASSUMPTIONS #31) |
|---|---|
| `span_m` | 1.0 to the regulation limit |
| `root_chord_m` | 0.30–0.70 |
| taper ratio (tip / root) | 0.4–1.0 |
| `rect_fraction` | 0–1 |
| `htail_area_m2` | 0.05–0.60 |
| `vtail_area_m2` | 0.02–0.40 |
| `tail_arm_m` | 0.8–2.0 |
| `payload_kg` (mode A only) | regulation minimum payload to mass limit |

Wing incidence and tail aspect ratio come from the aircraft data (D030).

The same seed, code, libraries and inputs give identical files.

## Limits

- Verified, not validated: nothing here has been compared with a reference.
- The fronts inherit every limit of [the evaluation](evaluation.md): tails shrink to their minimum volumes, and low taper and long tail arms cost almost nothing.
- Convergence is not monitored. On `reference_dummy` in mode B, the best flight points are 77.2 (seed 1), 78.2 (seed 2) and 77.8 (seed 1, 300 generations): compare differences below about 1 point across several seeds. Some genes, such as the rectangular fraction, vary freely between near-equal designs.
- No design quantization or cache yet.
