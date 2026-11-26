# ADR-0007: Reduced Monte Carlo with common samples inside the loop

**Status:** Accepted (spec v2.5 §6)
**Date:** 2026-11-26

## Context

Model error outweighs weather variation, so robustness must influence the search, not only the finalists.

## Decision

A fixed set of common samples (provisional 64) drives `takeoff.py` only; the quantile (provisional P90) defines the robustness margin. Full Monte Carlo runs on finalists.

## Alternatives considered

- Deterministic worst corner as objective: combining every extreme is improbable and can remove all feasibility. Kept as stress test.
- Resampling per candidate: noisy objective.
- Full Monte Carlo in the loop: too expensive.

## Consequences

- Deterministic, millisecond robustness estimate.
- Parameters needing aero or structural re-runs are excluded, so the loop quantile must be checked against the full one.
