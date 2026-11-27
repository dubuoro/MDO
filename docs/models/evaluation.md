# L0 evaluation cascade (`core/evaluate.py`, `core/optimization/`)

`evaluate(design, scenarios, "L0", setup=setup)` never changes the design. `make_setup(data, regulation)` calibrates the mass model, loads the scoring ruleset and records the versions once.

## Stages

Cuts happen between stages only; every constraint of a stage is computed.

| Stage | Constraint | Sense | Limit |
|---|---|---|---|
| 0 | `span` | ≤ | regulation `span_max_m` |
| 0 | `vtail_volume` | ≥ | 0.07 (ASSUMPTIONS #30) |
| 0 | `htail_volume` | ≥ | 0.647, the tail flown in 2026 (ASSUMPTIONS #30) |
| 1 | `mass_convergence` | ≤ | empty mass slope against take-off mass < 1 |
| 1 | `mtow` | ≤ | regulation `mtow_max_kg` |
| 1 | `payload` | ≥ | regulation `payload_min_kg` |
| 1 | `takeoff` | ≤ | runway × (1 - 5 % margin), worst scenario |

`g = (value - limit) / |limit|` (sign reversed for ≥), clipped at `G_CLIP = 10`. A constraint not computed, or not finite (no take-off possible), gets 10. So a candidate that passes a stage always has less total violation than one cut at it.

## Payload

- `design.payload_kg` given (mode A): the take-off mass follows from it.
- `None` (mode B): the take-off mass is the largest that fits the runway in every scenario, up to the mass limit, found by bisection; payload is what remains after the empty mass.

## Objectives (minimized, finite)

Mode A: `-flight_points`, empty mass, `-(runway - S_TO)/runway`. Mode B: the first two. Cut candidates get the worst value of each (`F_CUT`): 0 points, the mass limit and a margin of -1. `flight_points` is the flight term with `FPV = FPR = 1` for two lifting surfaces.

## Assumptions and limits

- The centre of gravity is imposed at a 9 % static margin; nothing checks that a real layout reaches it, nor trim or rotation (M4).
- **Tail size therefore only costs mass.** An optimizer will shrink both tails to their minimum volumes, and the minimum volumes are the only thing holding them.
- No power, current or energy constraint (M3); no landing gear, structure or control checks (M4).
- Crosswind is ignored; headwind is scaled to wing height.
- `gating="off"` is not implemented yet (sensitivity analysis, M5a).
