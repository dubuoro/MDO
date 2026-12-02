# Ballast table (`core/robustness/ballast_table.py`)

Status: **verified** against `takeoff.py` and the mode B payload; **not validated**.

`main.py optimize` writes `ballast.csv`: for every design of the front (`design` matches `pareto.csv`), the largest payload in each weather.

## Method

For each condition, the largest take-off mass whose distance fits the runway less the margin, by bisection, up to the regulation mass limit. Payload is that mass minus the **empty mass of the built design**, which does not change with the weather. Density comes from [the atmosphere](atmosphere.md), headwind is scaled to wing height.

| Axis (ASSUMPTIONS #33) | Values |
|---|---|
| Field pressure altitude [m] | 400, 600, 800 |
| Temperature [°C] | 15 to 40, step 5 |
| Headwind at 10 m [m/s] | 0, 2, 4 |
| Relative humidity | 75 % throughout |

`density_altitude_m` is an output column.

## Reading the table

- `above_structural_design`: the take-off distance allows more mass than the structure was sized for (the design's take-off mass). Do not load it.
- `takes_off` false: not even the empty aircraft fits; the payload is 0.
- `meets_minimum_payload` false: below the regulation minimum.
- `runway_margin` and `thrust_factor` state the margin applied.

## Limits

- L0 [take-off](takeoff.md) model, uncalibrated; **not for loading a real aircraft**.
- By default the margin is a fixed fraction of the runway. With `--robust` the take-off distance is a P95 over uncertainty ([Monte Carlo](monte_carlo.md)).
- No centre of gravity, trim or elevator check per load case (D027, M4).
- No tailwind or crosswind rows; the report plots the table of the best design.
