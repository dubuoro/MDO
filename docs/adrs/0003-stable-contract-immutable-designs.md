# ADR-0003: Stable `evaluate` contract and immutable designs

**Status:** Accepted (spec v2.5 §2, §5)
**Date:** 2026-11-26

## Context

Modules are replaced over time, and results are cached by design hash and computed across processes. Mutating a design would corrupt both.

## Decision

`evaluate(design, scenarios, fidelity) -> EvalResult` is frozen early. Inputs are frozen Pydantic models with read-only collections. Adjusted designs are new, re-validated instances; resolved state returns in `EvalResult.resolved`.

## Alternatives considered

- Mutable design updated by each stage: unstable hashes and multiprocessing bugs.
- Single scenario per call: cannot express different critical scenarios (the v2.4 limitation).

## Consequences

- Safe caching and parallelism.
- Unpickling must reapply `writeable=False`, and `model_copy` results must be validated; both need tests.
