# L0 aerodynamics (`core/aerodynamics/polar.py`, `np_estimate.py`)

Status: **verified** by hand calculations; compared with the 2026 reports, **not validated** in flight.

## Equations

`AR` aspect ratio; datum for `x`: wing root leading edge, positive aft.

| Quantity | Equation | Source |
|---|---|---|
| Lift slope (wing and tail) | `a = 2π AR / (sqrt(AR² + 4) + 2)` | Helmbold, unswept wing with section slope 2π (as given in ERAU and UTM finite-wing notes) |
| Oswald efficiency | `e = 1.78 (1 - 0.045 AR^0.68) - 0.64` | Raymer, straight wing (eq. 12.49 in the 4th ed.); formula text taken from the team's drag workbook |
| Polar | `CD = CD0 + CL² / (π e AR)` | parabolic |
| Downwash | `dε/dα = 2 a_w / (π AR_w)` | spec §7 |
| Neutral point | `h_np = 0.25 + η_t V_H (a_t/a_w)(1 - dε/dα) - Δ_fus` | spec §7; `x_np = c_r/4 + (h_np - 0.25) MAC` |
| Static margin | `SM = (x_np - x_cg) / MAC` | positive is stable |

`CD0`, wing `CLmax`, `η_t` and `Δ_fus` come from the aircraft data, with their provenance.

## Comparison with the 2026 reports

| Quantity | This model | Reports |
|---|---|---|
| Wing lift slope [1/rad] | 4.01 | 4.02 (wind tunnel, scale model) |
| Neutral point [MAC fraction] | 0.449 | 0.43 final, 0.47 preliminary |

The neutral points differ by 0.019 of the MAC, mostly the downwash: 0.59 here against 0.45 in the reports (DATCOM). This difference is a third of the 6 % lower bound of the static margin.

## Limits

- Monoplane with a conventional tail only; other topologies need the VLM backend (M2).
- Unswept quarter-chord line. The reports place the MAC leading edge at 0.057 m; this geometry gives 0.014 m, so centre-of-gravity positions in metres use different datums.
- No power effect; the fuselage shift is a constant, not computed from its shape.
- `CD0` and `CLmax` do not change with the design, so a larger wing adds drag in proportion to its area.
- Thin-airfoil section slope; viscous and low-Reynolds effects are absent.
- No battery placement: component positions are missing. In M1 the centre of gravity is imposed at the target static margin for every load case, with the payload bay on it (D027). A real layout may not reach it.
