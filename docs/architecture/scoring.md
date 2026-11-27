# Scoring and objectives

The target is the regulation score, not a proxy.

## Rulesets (`core/scoring/`)

- One Python ruleset per edition: `rulesets/sae_regular_<year>.py`, registered with `@register_ruleset("sae_regular_<year>")`, implementing `ScoringRuleset.score(inputs) -> ScoreBreakdown`. The formula is never a text expression in a data file.
- The edition file (`data/regulations/<year>.toml`) holds `scoring_ruleset` and `scoring_params` (constants, caps, steps), plus its edition, status, `[limits]` (shared with the constraints) and `todo_confirmar` items.
- `ScoreBreakdown` separates score terms and flags zero-score conditions.
- `proxy_objectives()` exposes continuous quantities monotonic with the score. The optimizer and surrogate work on continuous quantities; the score is computed afterwards for ranking and reporting.
- **Golden tests** cover regulation (or hand-computed) examples, including conditional edges, caps, steps and zero score. Synthetic cases are marked.
- Ruleset and `scoring_params` hashes are part of the cache key.
- `TODO_CONFIRMAR`: current formula (payload vs. empty weight, bonuses, penalties, attempts, zero-score conditions). Record edition, date and regulation excerpt.

## Robustness inside the loop

L1 runs a **reduced Monte Carlo over `takeoff.py` only**, reusing the cached aero base.

- Common random numbers: `N_loop` LHS/Sobol samples generated once with a recorded seed (provisional 64), so objectives are deterministic across candidates.
- Sampled multipliers/offsets: `k_CLmax`, `k_CD0`, `k_T` (static and dynamic thrust), friction `μ`, mass tolerance. Anything requiring an aero or structural re-run (stiffness, geometry) is excluded.
- Output: quantile `S_TO,q` (provisional P90) in the critical scenario. Robustness margin `m_rob = (S_max - S_TO,q) / S_max`.
- The deterministic worst corner (all priors at their extremes) is a stress test for finalists only, never an objective.
- Full Monte Carlo runs on finalists only (L2).

## Optimizer objectives (per topology)

The mode is decided at the end of M1 and recorded in `docs/DECISIONS.md`.

| Mode | Payload | Objectives (minimized) | Robustness |
|---|---|---|---|
| A | design variable | `-W_payload` (or ruleset proxy), empty weight, `-m_rob` | `S_TO,q ≤ S_max` is a hard constraint; nominal `S_TO` is not an objective |
| B | output: largest payload satisfying all cheap-loop constraints | `-W_payload*`, empty weight | embedded in the quantile constraint |

- Mode B tends to converge faster, but is correct only if the bisection wraps the **whole cheap loop (stage 2b)** on a cached aero base, using NumPy/Numba kernels. Bisection inside `takeoff.py` alone is rejected.
- At most 3 objectives, so NSGA-II suffices (NSGA-III only beyond 3).
- `refine.py` then optimizes the robust score locally; the reporting score is never an NSGA-II objective.
