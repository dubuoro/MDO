# Longitudinal CG and battery placement (`core/structures/mass_balance.py`)

Status: **verified** against hand calculations; **not validated**. Positions are `TODO_CONFIRM` (ASSUMPTIONS #55, #56, D044).

x runs from the wing root leading edge, positive aft; every part is a point mass on the centreline.

| Part | Mass | x |
|---|---|---|
| Wing spar and ribs | `MassModel` | `c_r / 4` |
| Tail boom | `MassModel` | `c_r / 4 + l_t / 2` |
| Tail surfaces | `MassModel` | `c_r / 4 + l_t` |
| Gear, other, equipment without the battery | `MassModel` | `[layout]` |
| Battery | catalog pack, or the "propulsion battery" item | solved |
| Payload | design payload (full) or the load case, capped at it | load case bay |

CG: `x_cg = sum(m x) / sum(m)`. The battery position that puts the full-case CG at the target static margin is linear: `x_bat = (x_t M - sum(m_i x_i)) / m_bat`, clamped to the window of `[layout]`.

Constraints (stage 1, hard, value `1 + excess` against limit 1):

- `battery_fit`: the shift the window could not provide over the window length.
- `cg_envelope`: the largest static margin excursion outside `sm_envelope` over all load cases.

## Limits

- No inertia, no lateral or vertical CG; the landing gear check, trim and the CG refinement with the L1 neutral point are not built.
- Positions are lumped and invented for the reference aircraft; results need the real layout.
- The design payload in the full case ignores the reference payload of that case.
