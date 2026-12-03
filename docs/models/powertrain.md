# Powertrain (`core/propulsion/`)

Status: **verified** (torque residual, circuit identity, trends), not validated: APC data is computed by the manufacturer, there is no bench test and the pack of the 2026 tunnel measurement is unknown.

## Equations

- Pack: `Voc = n_cells (3.5 + 0.7 SoC)` V (TODO_CONFIRM, a straight line between an empty and a full cell, no source); terminal voltage `Voc - I R_int`, constant `R_int`.
- Motor: `Ke = 1 / Kv` V s/rad (the catalog stores `Kv` in rad/s per V); `I = (Voc - Ke w) / (R_m + R_int)`; torque `Q = Ke (I - I0)`.
- Propeller (APC): `J = V / (n D)`, `T = Ct rho n^2 D^4`, `P = Cp rho n^3 D^5`, `Q = P / w`, `Ct` and `Cp` from the table, linear in `J` within each rpm block and linear in rpm between blocks; outside the table the edge value is used and the result is flagged `extrapolated`.
- Equilibrium: `Ke (I(w) - I0) = Q_prop(w)` solved by a bracketed root finder (Brent); a pack that cannot overcome `I0` returns zeros, a propeller that drives the motor returns the no-load speed.
- Static anchor: `Ct` is multiplied by `1 + (k_static - 1) max(0, 1 - J / 0.1)`; `k_static = 1.0` until a bench test (ASSUMPTIONS #47).
- `thrust_polynomial` fits `c0 + c1 V + c2 V^2` over 0 to 20 m/s, the form the take-off takes.

## Comparison with the 2026 tunnel measurement

T-Motor MN7005 230KV, APC 22x12E, 1.1081 kg/m3, measured curve from `data/history/2026.toml`. `python -m core.propulsion.powertrain [--soc S]`:

| V [m/s] | measured [N] | model, full pack (25.2 V) | model, SoC 0.3 (22.1 V) | model, SoC 0 (21.0 V) |
|---|---|---|---|---|
| 0 | 41.1 | 61.8 (+50 %) | 49.6 (+21 %) | 44.7 (+9 %) |
| 5 | 37.0 | 55.7 (+51 %) | 44.2 (+20 %) | 39.5 (+7 %) |
| 10 | 31.5 | 48.4 (+54 %) | 37.4 (+19 %) | 33.1 (+5 %) |
| 15 | 24.7 | 39.9 (+62 %) | 29.5 (+20 %) | 25.4 (+3 %) |
| 20 | 16.5 | 30.7 (+86 %) | 21.0 (+27 %) | 17.1 (+4 %) |

Reading: the level depends strongly on the pack voltage, which is unknown for the tunnel test; the shape of the curve over 0 to 20 m/s agrees within 3 to 9 % at about 21 V. The model with a full 6S pack draws 43.6 A and 1047 W at the pack terminals at standstill, above the motor's 28 A peak rating (itself `TODO_CONFIRM` in the catalog) and the provisional 600 W regulation limit: either that pairing was not run at full 6S voltage, or the pack sagged heavily. Nothing was tuned to fit; the pack voltage of the test (or a bench run) is the data that closes this.

## Limits

- No temperature dependence of `R_int` (spec gap, D040); no prop-wash correction; no thermal model; current and power are reported, never clipped.
- Constant SoC during the evaluation; `Voc(SoC)` straight line.
- APC tables are computed, not measured; the propeller variant ("E") is assumed (catalog note); `Ct`/`Cp` near stall and at very low rpm come from the table edge.
- The quadratic fit is valid over 0 to 20 m/s only.

## Use in `evaluate`

A design that names `motor`, `propeller` and `battery` (all or none) takes its take-off thrust from `thrust_polynomial` at each scenario's air density, in place of the 2026 measured curve (`thrust_factor` still scales it). The fit is cached per setup. The empty mass follows the chosen motor and battery (ASSUMPTIONS #53), the `energy` constraint comes from `mission_lite` (#54), and `peak_power_W`, `peak_current_A` and `c_rate` are scenario outputs, never constraints (D042). Warm, `evaluate` costs about 20 ms against 1.5 ms with the measured curve.

Reference aircraft (`python -m core.evaluate`, L0, reference scenarios):

| | mtow | payload | empty | take-off | energy G | peak power |
|---|---|---|---|---|---|---|
| measured thrust | 10.36 kg | 6.85 kg | 3.52 kg | 46.6 m | -1.00 (trivial) | none |
| catalog powertrain | 15.03 kg | 11.28 kg | 3.75 kg | 48.4 m | -0.85 | 1478 W, 61.3 A, 12.3 C |

The catalog case lifts about 4.4 kg more because the reference motor, the APC 22x12E and the synthetic 6S 5000 mAh pack give more thrust than the 2026 measurement; this is a verified comparison, not a validated one. Propellers without a performance file (Falcon) raise `ValueError`; the robustness paths refuse catalog designs (D043).
