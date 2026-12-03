# `mission_lite`

Energy of one flight round against the usable battery energy. **Verified, not validated**: the checks are independent recomputation and trends; there is no flight or bench data. Code: `core/performance/mission_lite.py`; command: `.venv/Scripts/python -m core.performance.mission_lite`.

## Mission

Engineer, 2026-12-02: take off, fly in the air along any path, land in the take-off direction, about 60 to 70 s in total (70 s used). The 2026 scoring has no laps term, so the energy is a battery floor for the optimizer: `margin = (E_req - E_usable) / E_usable <= 0`.

## Equations

- Stall speed `V_s = sqrt(2 W / (rho S CLmax))`; cruise `V = K_CRUISE V_s`.
- Drag `D = q S (CD0 + CL^2 / (pi e AR))`, `CL = W / (q S)` (L0 polar, `core/aerodynamics/polar.py`).
- Take-off: full throttle; the roll uses the mean of the electrical power at 0 and at the lift-off speed times the ground time, the airborne part runs at the lift-off speed.
- Climb: full throttle at `V`, rate `V (T - D) / W`, to `CRUISE_ALTITUDE_M`. `ValueError` if the rate is not positive.
- Cruise: the throttle whose thrust equals `D` (`throttle_for_thrust`), for `mission_time_s - landing_time_s - t_takeoff - t_climb` (never negative).
- Landing: motor at idle, no propulsion energy.
- `E_req = (sum of phases) / 3600 (1 + reserve)`; `E_usable = capacity_Ah * usable_fraction * (Voc(1) + Voc(1 - usable_fraction)) / 2` (the pack is taken as full; `soc` only sets the voltage used for the power).
- Throttle: ideal ESC, motor voltage `d Voc`; `I_motor = (d Voc - Ke w) / (R_m + d^2 R_int)`, battery current `d I_motor`. `d = 1` reproduces the earlier powertrain results to 1e-12.

## Reference result

12 kg, rho 1.1081 kg/m3, 6S 3300 mAh (provisional), MN7005 KV230 and APC 22x12E:

| Phase | Energy |
|---|---|
| takeoff | 2.32 Wh |
| climb | 3.05 Wh |
| cruise (37 s at throttle 0.69) | 3.92 Wh |
| landing | 0 |
| required, with reserve | 11.15 Wh |
| usable | 62.1 Wh |

Margin -0.82. Peak power 1047 W at 43.6 A (13.2 C) with a full pack: **above the provisional 600 W limit** (R[7.2.0.1]); the model reports it and never clips.

## Provisional values

ASSUMPTIONS #48 to #52 (mission time, altitude and speed, landing time, reserve, usable fraction), plus #44 to #47 from the powertrain. Decision: D041.

## Limits

- `throttle_for_thrust` returns the crossing closest to full throttle, because thrust is not monotonic at low throttle (windmilling).
- Failures (`ValueError`: weak pack, no climb, thrust above the maximum) must be mapped to `F_CUT` or an infeasible margin by whoever wires this into the optimizer.
- A mission time shorter than take-off, climb and landing gives cruise time 0 and still reports an energy margin.
- Required energy counts terminal power; usable energy counts open-circuit voltage, so the `I^2 R_int` sag (about 1 V at 43 A) is not charged to the pack; slightly optimistic.

- No turns, no circuit geometry, no wind; the reserve stands in for them and for avionics and servos.
- Idle landing: no energy and no landing distance.
- L0 drag polar, constant `R_int`, constant SoC per phase, ideal ESC (no switching loss).
- Not wired into `evaluate`, `Setup` or the optimizer.

## Use in `evaluate`

`evaluate` runs `mission_lite` for every scenario at the resolved take-off mass with that scenario's take-off result and density, and the `energy` constraint is the worst margin `(e_req - e_usable) / e_usable`. A scenario the powertrain cannot fly (weak pack, no climb, thrust below the cruise drag) makes `energy` take the sentinel instead of raising. See `docs/models/powertrain.md` for the reference table.
