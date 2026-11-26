# Decisions

Spec inconsistencies, gaps and provisional choices, awaiting review by the responsible engineer. Settled architectural decisions are in [ADRs](adrs/README.md).

| ID | Context | Options | Provisional choice | Impact | Status |
|---|---|---|---|---|---|
| D001 | Project language is English; the spec uses `data/regulamento/` and the file name `PROJECT_SPEC.md` (actual file: `PROJECT_SPECS.md`) | keep spec names / translate | `data/regulations/`; keep the actual file name. `TODO_CONFIRMAR` stays, as the spec's marker | paths only | provisional |
| D002 | Axis conversion lives in `exporters/export_manager.py` (§5), but the physics hash excludes `exporters/` (§8.4): a conversion fix would not invalidate L3 cache | include that file in the hash / move conversion into `simulation/` | include `export_manager.py` in the physics hash | cache correctness, M7 | open |
| D003 | Level B key (§8.4) omits `gating`, while `gating="off"` (§8.1) changes results | add to key / do not cache gating-off runs | add `gating` to the level B key | cache correctness, M1/M5a | open |
| D004 | Level B key omits airfoil file hashes (level A has them): editing a `.dat` would return stale results | add to key / rely on design variables | add airfoil file hashes to level B | cache correctness, M2 | open |
| D005 | Tip Re constraint (§7, 2a) is evaluated at stall/approach speed, which depends on mass, but stage 2a is mass-independent | evaluate in 2b / use stage 1 MTOW outside the cache | evaluate in stage 2b (mode B changes MTOW there) | constraint registry and cut list, M2 | open |
| D006 | Mode B payload is an output of stage 2b, but stage 1 places the battery and sizes mass for the full-load case | assume an initial payload / move sizing into 2b | stage 1 uses a nominal initial payload; 2b recomputes | stage 1, mode B | open |
| D007 | Mode A/B is decided at the end of M1 (§8.2), but mode B needs the cached aero base and full cheap loop (M2–M4) | decide on L0 evidence / defer | decide at M1 on L0, revisit at M5a | objectives | open |
| D008 | L0 includes a simplified take-off (§4.2) but maps only to stages 0–1, and `G` holds only executed-stage constraints: the take-off constraint has no stage | assign to stage 1 / L0-only variant of 2b | register simplified L0 checks under stage 1 | M1 constraint registry | open |
| D009 | M2 delivers linear dynamic modes (`stability`), whose inertia comes from `mass_balance_3d`, delivered in M4 | pull inertia forward / take inertia as input | in M2 `stability` takes inertia as an input (analytical or reference values) | M2 tests, M4 integration | open |
