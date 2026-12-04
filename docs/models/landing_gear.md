# Landing gear checks (`core/structures/landing_gear.py`)

Status: **verified** against hand calculations; **not validated** against a known geometry. Layout and limits are `TODO_CONFIRM` (ASSUMPTIONS #8, #57; D045). Tricycle gear, level aircraft, CG height constant over load cases.

| Check | Equation | Limit |
|---|---|---|
| Tip-back | `atan((x_main - x_cg) / h_cg)` | 12° to 16°, every load case |
| Turnover | `atan(h_cg / y)`, `y = l_n sin(atan((t/2) / (l_n + l_m)))` | below 55°, every load case |
| Propeller clearance | `h_axis - D / 2` | at least 0.05 m |

`l_n` and `l_m` are the longitudinal arms from the CG to the nose and main wheels, `t` the track. The checks use the CG of the mass balance after the battery shift, so the re-check the spec asks for after CG refinement happens in the same evaluation.

Constraints `tip_back` (1 + excursion over the range width), `turnover` and `prop_clearance` are hard, stage 1.

## Limits

- Tail strike, gear mass from loads and the rotation attitude are not modelled.
- Propeller clearance is skipped for designs without a catalog propeller.
- CG height does not change with payload or design; the synthetic values are not any real aircraft.
