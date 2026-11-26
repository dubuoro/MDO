# ADR-0005: One aerodynamic solver for all topologies

**Status:** Accepted (spec v2.5 §7)
**Date:** 2026-11-26

## Context

Topologies are compared against each other. Using AeroBuildup for monoplanes and VLM for biplanes biases the comparison.

## Decision

VLM (AeroSandbox) with NeuralFoil section polars and section stall criterion for every topology.

## Alternatives considered

- `AeroBuildup` for monoplanes: cheaper, but solver bias and no multiplane interference. Kept as cross-check; may replace VLM on monoplanes only if the M2 consistency test passes within a documented tolerance.

## Consequences

- Fair topology comparison.
- Higher cost, offset by the per-geometry cache.
- CLmax near stall needs a conservative, calibratable reduction.
