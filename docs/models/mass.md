# L0 geometry and mass (`core/geometry/parametric.py`, `core/structures/weight_sizing.py`)

Status: **verified** against hand calculations and the calibration aircraft; **not validated**. Every result is `uncalibrated`.

## Geometry

High-wing monoplane: constant root chord `c_r` up to `y_r = f_rect b/2`, then linear taper to `c_t`.

| Quantity | Equation |
|---|---|
| Area | `S = 2 [c_r y_r + (c_r + c_t)/2 (b/2 - y_r)]` |
| Mean aerodynamic chord (also `c_ref`) | `MAC = (2/S) [c_r^2 y_r + (c_r^2 + c_r c_t + c_t^2)/3 (b/2 - y_r)]` |
| Aspect ratio | `b^2 / S` |
| Tail volumes | `V_h = S_h l_t / (S MAC)`, `V_v = S_v l_t / (S b)` |

`l_t` runs from the wing to the tail aerodynamic centre. The vertical tail uses the same arm.

For the 2026 aircraft these give `S` = 1.122 m² (reports: 1.1), `V_h` = 0.649 (0.647) and `V_v` = 0.0749 (0.075).

## Empty mass

Each component is scaled from **one** reference aircraft (subscript 0), at its design take-off mass `M_0`.

| Component | Law |
|---|---|
| Wing spar | `m_spar,0 (M / M_0) (b / b_0)^2 (c_r,0 / c_r)` |
| Ribs and skin | areal density × wing area |
| Tail boom | linear density × tail arm |
| Tail surfaces | areal density × (`S_h` + `S_v`) |
| Landing gear | proportional to take-off mass |
| Equipment (motor, battery, servos, electronics) | fixed |
| Other (fuselage, covering, anything unlisted) | fixed: empty mass minus all listed parts |

The spar law is that of a thin-walled spar sized by bending: root moment ∝ `M b`, section area ∝ moment / depth with depth ∝ `c_r`, mass ∝ area × `b`. Load factor, safety factor, material and thickness ratio are those of the reference aircraft and cancel.

With a payload instead of a take-off mass, `empty = f(empty + payload)` is linear and solved directly; a result of `inf` means the structure cannot close.

## Calibration data (2026 aircraft)

Listed parts add to 3.192 kg. With the provisional empty mass of 3.761 kg, "other" is 0.569 kg; with 3.28 kg it would be only 0.088 kg, with no room for a fuselage (ASSUMPTIONS #27).

## Limits

- One aircraft: the densities are not a fit, and no scatter or posterior is available (M4).
- No joints or splices for long wings (ASSUMPTIONS #28): long spans are **optimistic**.
- No minimum gauge: very short spans give an unrealistically light spar.
- Stiffness and aeroelasticity are not checked; a deflection-sized spar would grow faster with span.
- Fuselage and equipment do not change with the design.
- A change of airfoil, material or load factor needs a new reference (M4, `spar_sizing`).
