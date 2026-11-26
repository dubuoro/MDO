# ADR-0006: Scoring rulesets as versioned Python

**Status:** Accepted (spec v2.5 §6)
**Date:** 2026-11-26

## Context

The score formula changes each edition, has conditionals, caps and zero-score cases, and is the real optimization target.

## Decision

One registered Python ruleset per edition; the regulation file holds the ruleset name and parameters, with no formulas. Amended 2026-11-26: the file is TOML instead of JSON, so each value can carry its source in a comment (D014). The optimizer works on continuous proxy objectives and the score is applied afterwards.

## Alternatives considered

- Text expression in the data file: needs `eval()` or a custom parser.
- Optimizing the score directly: it can be discontinuous.

## Consequences

- Testable with golden cases and safe to load.
- A new edition requires code; ruleset and parameter hashes invalidate the cache.
