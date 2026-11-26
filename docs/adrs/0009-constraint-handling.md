# ADR-0009: Normalized hard constraints with stage sentinels

**Status:** Accepted (spec v2.5 §8.2)
**Date:** 2026-11-26

## Context

`pymoo` sums positive violations; early cuts leave constraints unevaluated; NaN/inf break the optimizer.

## Decision

Only hard constraints enter a fixed-size, dimensionless `G`. Violations are clipped at `G_CLIP = 10`, unreached stages receive the same value, and cut candidates get finite `F_CUT`. Soft items go to warnings.

## Alternatives considered

- Raw units: metres would hide small-magnitude constraints.
- Boolean or ad hoc penalties: no gradient, and a candidate failing early could rank above one failing later.

## Consequences

- Advancing a stage always ranks better (covered by a property test).
- Violations above the clip lose gradient.
- No early exit inside a stage.
