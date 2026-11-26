# Propulsion and performance

## Powertrain

- Propeller: APC `Ct(J)`, `Cp(J)` per Re/rpm, preferring dynamic data. **Static bench anchoring (J = 0) already in M3** to fix the start of the ground roll.
- Motor: `Kv`, `R_m`, `I0`; current and thermal limits.
- Battery: `V = Voc(SoC) - I · R_int(T, SoC)` (Thevenin), including higher `R_int` when cold. `R_int` comes from the manufacturer or stays `TODO_CONFIRMAR` until a measured discharge.
- Thrust `T(V∞, ρ, SoC)` from motor–propeller torque equilibrium; parametric prop-wash correction.
- Respect the regulation power/current limit (`TODO_CONFIRMAR`).
- Selection: (i) `Choice` in the genome (default) or (ii) internal enumeration of pre-filtered combinations, ranked by `proxy_objectives()`, only with a non-provisional ruleset. Decided by benchmark in M5a.

## Take-off (`takeoff.py`, Numba)

$$ m\,\dot V = T(V) - D - \mu\,(W - L), \qquad D = qS\,(C_{D0} + k C_L^2 \phi_{GE}), \qquad \phi_{GE} = \frac{(16h/b)^2}{1+(16h/b)^2} $$

Ground `CL` from gear attitude; rotation at a configurable fraction of `V_stall`; rotation phase, headwind and battery use during the roll. Returns `S_TO`, lift-off speed, peak current, voltage drop and energy margin. Runs in the hot/humid and cold/dense scenarios; in the critical one it is vectorized over the `N_loop` samples to give `S_TO,q`.

## Trim and controllability (`trim.py`)

- Elevator authority to rotate at `V_rot` with the **most forward CG** and ground effect.
- Cruise trim deflection and margin to elevator/servo saturation.
- Rudder/aileron authority for crosswind.

## Mission-lite (`mission_lite.py`, L1)

Take-off + `N_laps` at cruise power (simplified turn load factor) + reserve. Format and `N_laps`: `TODO_CONFIRMAR`. Hard constraint `(E_req - E_usable) / E_usable ≤ 0`, with `E_usable` = capacity × allowed discharge fraction (`TODO_CONFIRMAR`), plus average/peak current and C-rate limits. Without it the optimizer shrinks the battery to reduce empty weight.

## Landing (cheap loop)

`V_app = k_app · V_stall` (`TODO_CONFIRMAR`) and hard-landing loads feed `spar_sizing` and `landing_gear`. Full landing distance is evaluated in stage 3 if regulated.

## Full mission (`mission.py`, stage 3, L2)

Take-off, climb, laps (load factor and bank vs. CLmax and power), cruise, landing. Returns energy used, battery margin and landing distance.
