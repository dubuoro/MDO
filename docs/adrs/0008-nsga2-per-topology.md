# ADR-0008: Direct NSGA-II per topology; surrogate optional

**Status:** Accepted (spec v2.5 §8)
**Date:** 2026-11-26

## Context

At most three objectives, mixed variables, categorical topologies, and a competition deadline.

## Decision

One NSGA-II run per topology with real physics, comparing Pareto fronts, followed by local single-objective refinement. A surrogate is built only if the M5a benchmark requires it, and only filters candidates.

## Alternatives considered

- Topology as a variable in one run: rejected by the spec.
- NSGA-III: only needed beyond three objectives.
- Surrogate from the start: effort and bias before knowing it is needed.

## Consequences

- Simple MVP with no surrogate dependency.
- Total cost grows with the number of topologies.
- `pymoo` support for constrained multi-objective mixed variables must be checked in the pinned version.
