# Atmosphere (`core/environment/atmosphere.py`)

Status: **verified** against reference formulas and tables; not validated against measurements at the field.

## Equations

SI units, temperature in K, relative humidity 0–1. Functions accept scalars or arrays.

| Quantity | Equation |
|---|---|
| Standard temperature | `T(h) = T0 - L h` |
| Standard pressure | `p(h) = p0 (T(h)/T0)^(g0 M_d / (R L))` |
| Saturation vapour pressure | `e_s = 611.21 exp(17.502 t / (240.97 + t))` Pa, `t` in °C |
| Vapour pressure | `e = RH e_s` |
| Density | `rho = ((p - e) M_d + e M_v) / (R T)` |
| Density altitude | `h = (T0/L) (1 - (rho/rho0)^(1/(g0 M_d/(R L) - 1)))` |
| Wind at height `z` | `u = u_ref (z / z_ref)^alpha` |

## Constants and sources

| Constant | Value | Source |
|---|---|---|
| `R` | 8314.32 J/(kmol K) | U.S. Standard Atmosphere 1976 (NOAA-S/T 76-1562), p. 3 |
| `M_d` | 28.9644 kg/kmol | same standard (composition in table 3) |
| `g0`, `T0`, `p0`, `L` | 9.80665 m/s², 288.15 K, 101325 Pa, 6.5 K/km | same standard, pp. 3–4 and table 4 |
| `M_v` | 18.01528 kg/kmol | CIPM-2007, Picard et al., Metrologia 45 (2008) 149 |
| `e_s` | Buck equation over water | Buck, J. Appl. Meteorol. 20 (1981) 1527, as listed by H. Vömel (CIRES) |
| `z_ref`, `alpha` | 10 m, 1/7 | **`TODO_CONFIRMAR`** (ASSUMPTIONS #21) |

## Assumptions

- Pressure comes from field altitude through the standard atmosphere; the day's temperature and humidity come from the scenario. The actual barometric pressure of the day is ignored.
- `altitude_m` is treated as geopotential altitude (about 0.06 m from geometric at 600 m).
- Ideal gas, no enhancement factor, over liquid water.
- Wind components are given at `z_ref`. The same profile scales headwind and crosswind.

## Accuracy

| Comparison | Largest difference |
|---|---|
| Density vs. CIPM-2007 (15–27 °C, 600–1100 hPa, 0–100 % RH) | 0.05 % |
| Saturation pressure vs. CIPM-2007 formula (0–45 °C, beyond its stated 15–27 °C range) | 0.09 % |
| Standard pressure and density at 0, 1000, 2000 m | within table rounding |

## Limits

- Troposphere only: `h ≤ 11 000 m` (enforced on `Scenario`; the functions themselves do not check).
- The power law is a rough fit for open, flat, unobstructed terrain. Near the ground, where the take-off happens, obstacles can make it quite wrong: with the provisional values the wind at 0.5 m is 65 % of the value at 10 m. Measured profiles or a headwind taken at wing height should replace it.
- `wind_speed_mps` needs `height_m ≥ 0`.
- Motor cooling and thrust corrections belong to the propulsion model (M3).

## Field example (about 600 m, São José dos Campos)

| Conditions | Density [kg/m³] | Density altitude [m] |
|---|---|---|
| 18 °C, 50 % RH | 1.124 | 888 |
| 34 °C, 75 % RH | 1.053 | 1551 |
| 34 °C, dry | 1.070 | 1389 |

The temperatures and humidities are the spec's examples, not field data.
