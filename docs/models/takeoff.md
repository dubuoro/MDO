# L0 take-off (`core/performance/takeoff.py`)

Status: **verified** against analytical cases and the 2026 team method; **not validated**: the recorded flight has no known mass.

## Equations

Airspeed `V`, headwind `V_w` at wing height (negative for tailwind), weight `W`.

1. **Ground roll**, from rest (`V = V_w`) to `V_LOF = 1.1 V_s`, with `V_s = sqrt(2W / (rho S CLmax))`:
   `m dV/dt = T(V) - q S C_D,g - mu max(W - q S C_L,g, 0)`; ground distance integrates `V - V_w`. Midpoint rule, 10 ms.
2. **Rotation:** 1 s at `V_LOF`.
3. **Transition** at `V_tr = 1.15 V_s` on an arc of radius `R = V_tr² / (0.19 g)`, climbing at `sin γ = T(V_tr)/W - C_D/C_L` with `C_L = 0.824 CLmax`. If the arc rises above the obstacle first, the distance ends on the arc; otherwise on the straight climb. Scaled by `(V_tr - V_w)/V_tr`.

A take-off that cannot happen (no acceleration, no climb, over 60 s of roll) has infinite distance.

| Term | Model |
|---|---|
| Thrust | `T = k_T (c0 + c1 V + c2 V²) rho / rho_ref` |
| Ground lift | `C_L,g = C_L,g0 + a_w (i_w - i_w0)` |
| Ground drag | `C_D0 + C_L,g² / (π e AR) · φ`, `φ = (16h/b)² / (1 + (16h/b)²)` |
| Transition drag | parabolic polar, out of ground effect |

The factors 1.1, 1.15, 1.19, 0.824 and the 1 s rotation come from the 2026 performance report (pp. 17–20, after Gudmundsson); `TODO_CONFIRMAR` (ASSUMPTIONS #29).

## Verification, 2026 aircraft, 13.24 kg, 1.1081 kg/m³

| Quantity | Report | Its method with fitted drag | Project polar, tunnel `CLmax` |
|---|---|---|---|
| Ground roll [m] | 26.74 | 26.74 | 27.1 |
| Roll time [s] | 4.54 | 4.54 | 4.56 |
| Climb angle [deg] | 3.30 | 3.30 | 3.36 |
| Distance [m] | 54.94 | 55.0 | 55.4 |

The last column uses no fitted value, but its `CLmax` (2.136) and area (1.122 m²) differ from the report's (2.245, 1.1 m²), which partly cancel.

## Limits

- Thrust comes from one measured curve scaled by density; no motor, battery or power limit (M3). Its reference density is assumed (ASSUMPTIONS #27).
- The transition leaves only a few percent of the weight as excess thrust, so distance is very sensitive to thrust and drag.
- Constant ground lift, drag and friction; no rotation drag, gusts or crosswind.
- The caller converts the scenario wind to wing height (`atmosphere.wind_speed_mps`).
- Reduced Monte Carlo over these inputs arrives in M3.
