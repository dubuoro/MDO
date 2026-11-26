# ADR-0002: Cascade evaluation with fidelity levels L0–L3

**Status:** Accepted (spec v2.5 §4.2, §7)
**Date:** 2026-11-26

## Context

Candidates vary widely in quality and the accurate models cost orders of magnitude more than the simple ones.

## Decision

Evaluate through stages 0, 1, 2a, 2b, 3, 4, 5 with early cuts between stages only. Group them in levels L0–L3. Every result records its level; populations and surrogate training sets never mix levels.

## Alternatives considered

- Full-fidelity evaluation of every candidate: wastes time on infeasible regions.
- Early exit inside a stage: breaks the constraint ordering guarantee (ADR-0009).

## Consequences

- A thin L0 slice delivers results early; modules are upgraded behind the same interface.
- Cheap estimators can cut good designs, so cut windows must account for their error and false cuts are audited.
