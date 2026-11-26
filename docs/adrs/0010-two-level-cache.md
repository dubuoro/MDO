# ADR-0010: Two-level content-hashed cache with a single writer

**Status:** Accepted (spec v2.5 §8.4); key gaps open in D002–D004
**Date:** 2026-11-26

## Context

Aerodynamic bases are reusable across mass and propulsion changes, and stale results must never be served.

## Decision

SQLite (WAL) with level A (aero base) and level B (full evaluation), keyed by SHA-256 of the quantized design and content hashes of inputs, physics code and lockfile. Raw constraint values are stored. Only the main process writes.

## Alternatives considered

- Invalidating by commit hash: drops the cache on doc changes and mishandles dirty trees.
- One level: no aero reuse across payload or propulsion changes.
- Storing normalized values: scale changes would invalidate entries.

## Consequences

- Large reuse in bisection, ballast sweeps and refinement.
- The key must list everything that affects results.
