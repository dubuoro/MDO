# ADR-0006: Scoring rulesets as versioned Python

**Status:** Accepted (spec v2.5 §6)
**Date:** 2026-11-26

## Context

The score formula changes each edition, has conditionals, caps and zero-score cases, and is the real optimization target.

## Decision

One registered Python ruleset per edition; the regulation JSON holds only the ruleset name and parameters. The optimizer works on continuous proxy objectives and the score is applied afterwards.

## Alternatives considered

- Text expression in JSON: needs `eval()` or a custom parser.
- Optimizing the score directly: it can be discontinuous.

## Consequences

- Testable with golden cases and safe to load.
- A new edition requires code; ruleset and parameter hashes invalidate the cache.
