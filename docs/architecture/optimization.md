# Optimization

Objectives are defined in [scoring](scoring.md).

## Sensitivity first (`sensitivity.py`)

Morris, then Sobol on the reduced set, at L0/L1, to fix irrelevant variables. Runs on raw continuous outputs (mass, `S_TO,q`, energy, static margin) with `gating="off"`. Categorical variables are encoded by physical properties. Results are saved and used in the report.

## Problem setup

- Topology is categorical: **one optimization per topology**, then compare fronts.
- Typical variables: wing (span, chords, taper, twist), airfoils, tail, flap (if allowed), stagger/gap/decalage, component positions, motor/propeller/battery (catalog), payload (mode A), optionally target SM.

## Constraints (`constraints.py`)

Declarative registry: name, function, scale, stage (0, 1, 2a, 2b, 3, 4, 5), `kind: hard`. Only hard constraints form `G`.

Every `G_i ≤ 0` is dimensionless with typical violation ~1: `g = (value - limit) / scale`, where `scale = |limit|` away from zero, otherwise the admissible range width or a documented characteristic scale. `pymoo` sums positive violations, so unnormalized metres would hide 0.05-order constraints. An automated test keeps typical violations in [0.01, 10].

| Constraint | Normalized form |
|---|---|
| Take-off | `(S_TO,q - S_max) / S_max` |
| Static margin | `(SM_min - SM) / (SM_max - SM_min)`, `(SM - SM_max) / (SM_max - SM_min)` |
| Tip-back | `(θ_min - θ) / (θ_max - θ_min)` |
| Reynolds | `(Re_min_valid - Re_tip) / Re_min_valid` |
| Current | `(I - I_max) / I_max` |
| Hinge | `(M_hinge - M_servo) / M_servo` |
| Energy | `(E_req - E_usable) / E_usable` |

## Fixed `G`, finite `F`, stage ordering

- `G` has constant length within a fidelity level.
- No intra-stage early exit.
- Real violations are clipped: `g = min(g, G_CLIP)`, `G_CLIP = 10.0`. Unreached stages get `G_SENTINEL = G_CLIP`.
- **Guaranteed:** a candidate passing stage k has total violation ≤ `G_CLIP · n_{>k}`, strictly less than any candidate cut at k. Advancing always beats failing earlier.
- Cut candidates get finite `F_CUT` objectives (upper bound of each nominal range declared in `design_space.py`, i.e. the worst value). They are excluded from hypervolume and surrogate training. Infeasible ordering uses total violation only.
- Accepted side effect: violations above `G_CLIP` lose gradient.

## Mixed variables and quantization

- `Real`, `Integer`, `Choice` with `MixedVariableGA`/`MixedVariableProblem`. Check multi-objective constrained support in the pinned version; fallback: outer loop over pre-filtered propulsion combinations with continuous NSGA-II inside, or internal enumeration.
- Compatibility pre-filter: cells vs. Kv and ESC limit, propeller diameter vs. gear clearance, current vs. C-rate.
- One `encode(design) -> np.ndarray` (`design_space.py`) feeds surrogate and sensitivity: continuous in [0, 1]; catalog items by physical properties (Kv, R_m, D, P/D, capacity, C-rate, 2D `cl_max`), airfoils also one-hot. Never an arbitrary integer ID.
- `repair.py` quantizes the genome and **writes it back into the population**; duplicate elimination uses the quantized genome.

## Diagnostics (`diagnostics.py`)

Per generation and summarized per run: cut rate per stage and top 3 violated constraints; stage 1 false-cut audit (sample re-evaluated with `gating="off"` and no `np_err_tol`); quantization cache collisions and post-repair duplicates; level A and B hit rates; mean time per stage and hypervolume history.

## Refinement (`refine.py`)

Local CMA-ES or `scipy.optimize` on promising Pareto points, maximizing the **robust score** in a restricted neighbourhood, with reported budget and fixed seed. Replaces the origin only if the score improves and all hard constraints hold.

## Surrogate (M6, optional)

- Built only if the M5a benchmark shows direct NSGA-II does not converge within budget.
- Per fidelity level. Separate feasibility classifier (e.g. `RandomForestClassifier`) by stage.
- Regressors train only on fully evaluated points (no penalties, `F_CUT` or sentinels) and predict continuous quantities, never the score.
- Loop: DOE → train → many virtual candidates → filter → evaluate the best and some exploratory ones in parallel → retrain.
- It only filters: every final Pareto point has a real L1 evaluation; finalists go through L2 (L3 when available).
