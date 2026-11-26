# ADR-0004: Aero database per geometry + cheap loop on array kernels

**Status:** Accepted (spec v2.5 §2, §7, rule 12)
**Date:** 2026-11-26

## Context

Aerodynamics is expensive and depends only on aerodynamic geometry. Payload bisection and Monte Carlo need thousands of evaluations of everything else.

## Decision

Stage 2a computes aerodynamic tables once per geometry and caches them. Stage 2b (mass, CG, trim, take-off, energy, reduced Monte Carlo) reuses them with NumPy/Numba kernels. Pydantic objects are built once, at the end.

## Alternatives considered

- Running the solver inside each evaluation: makes bisection and in-loop robustness unaffordable.
- Pydantic objects inside the loop: too slow and incompatible with Numba.

## Consequences

- Payload as an output and in-loop robustness become feasible.
- Tables must cover α, elevator, flap and Reynolds scale accurately, with interpolation tests.
- Anything affecting aerodynamics must be in the level A cache key (ADR-0010).
