"""Scoring rulesets: one registered Python class per regulation edition (ADR-0006)."""

from collections.abc import Sequence
from typing import Annotated, Protocol

from core.schemas import NAMED, Model, Regulation


class ScoreBreakdown(Model):
    terms: Annotated[tuple[tuple[str, float], ...], *NAMED]
    total: float
    # Non-empty means the score is void; the terms are kept for reporting.
    zero_reasons: tuple[str, ...] = ()


class ScoringRuleset(Protocol):
    def score(self, inputs: Model) -> ScoreBreakdown:
        """Score one flight round."""

    def competition_score(self, rounds: Sequence[ScoreBreakdown]) -> ScoreBreakdown:
        """Final flight score from all rounds."""

    def proxy_objectives(
        self,
        *,
        payload_kg: float,
        empty_mass_kg: float,
        span_m: float,
        lifting_surfaces: int,
    ) -> dict[str, float]:
        """Continuous quantities, monotonic with the score, for the optimizer."""


_RULESETS: dict[str, type] = {}


def register_ruleset(name: str):
    def decorator(cls):
        if name in _RULESETS:
            raise ValueError(f"ruleset {name!r} is already registered")
        _RULESETS[name] = cls
        return cls

    return decorator


def load_ruleset(regulation: Regulation) -> ScoringRuleset:
    from core.scoring import rulesets  # noqa: F401  (importing registers them)

    name = regulation.scoring_ruleset
    if name not in _RULESETS:
        raise ValueError(f"unknown scoring ruleset {name!r}")
    return _RULESETS[name](dict(regulation.scoring_params), regulation.limits)
