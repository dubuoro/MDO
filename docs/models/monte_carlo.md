# Take-off Monte Carlo (`core/robustness/uncertainty.py`, `monte_carlo.py`)

Status: **verified** (tests/test_monte_carlo.py); **not validated**. Priors are provisional (ASSUMPTIONS #34, #35).

## Method

Scrambled Sobol samples of multipliers around 1, fixed seed (`monte_carlo.SEED`), so every candidate sees the same set (common random numbers). Each sample runs the [take-off model](takeoff.md) in every scenario and keeps the worst distance.

| Multiplier | Applies to | Reduced | Full |
|---|---|---|---|
| clmax | `wing_lift.clmax` | yes | yes |
| cd0 | `drag.cd0` | yes | yes |
| thrust | thrust factor | yes | yes |
| friction | dry rolling friction | yes | yes |
| mass | take-off mass | yes | yes |
| wind | headwind | no | yes |

Reduced: 64 samples, quantile P90 in the loop. Full: 1024 samples. The quantile never interpolates (`method="higher"`), so a sample that cannot take off gives an infinite quantile, not NaN.

`compare()` returns both quantiles, the robustness margin `(S_max - S_q) / S_max` of the full one and `mc_agrees`: the reduced quantile is at most 5 % below the full one.

## Ballast at a percentile

`ballast_table(..., quantile=0.95, sample_set=...)` bisects the largest mass whose P95 distance fits the regulation limit (no extra margin, D033). `python main.py optimize --robust` writes these rows and the Monte Carlo columns of `pareto.csv`; `main.py report` shows them.

## In the optimizer

`Setup.takeoff_quantile` (set by `--robust`, P90) replaces the nominal distance and runway margin in stage 1: the take-off mass is bisected on the reduced-set quantile and the `takeoff` constraint (`pareto.csv` column `takeoff_distance_m`) is that quantile. It is part of the cache key.

## Limits

- Uniform, independent, unsourced priors. Quantiles are only as good as them.
- No stiffness, geometry or CG sampling: they need the L1 aero base and M4, so "full" differs from "reduced" only by size and wind.
- The quantile constrains the optimizer only with `--robust` (`Setup.takeoff_quantile`): mode B then bisects the take-off mass on the P90 distance and the `takeoff` constraint is that quantile against the regulation limit. It costs about 40 times more per evaluation (about 0.1 s). Without it, mode B designs sized with the 5 % margin exceed the limit at P90.
- The deterministic worst corner (ASSUMPTIONS #12) is not implemented.
- No mission or energy: see D033.
