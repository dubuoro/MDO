"""PROVISIONAL Regular class flight score: the 2026 equations, until 2027 is published.

Section and equation numbers, and the source document: data/regulations/2027.toml.
Interpretations not spelled out by the regulation: D016-D018 in docs/DECISIONS.md.
"""

from pydantic import Field

from core.schemas import Limits, Model
from core.scoring import ScoreBreakdown, register_ruleset


class Params(Model):
    span_penalty_per_m: float
    span_excess_threshold_m: float
    span_extra_penalty: float
    power_penalty_per_W: float
    efficiency_factor: float
    fpv_max: float
    fpv_gain: float
    fpv_min: float
    fpr_max: float
    fpr_base: float
    fpr_gain: float
    report_score_max: float
    surfaces_polynomial: tuple[float, float, float]
    surfaces_max: float
    span_decay_base: float
    accuracy_max: float
    accuracy_gain: float
    accuracy_exponent: float
    stop_bonus_factor: float
    removal_bonus_max: float
    removal_full_bonus_time_s: float
    removal_gain: float
    removal_time_max_s: float
    reliability_bonus_max: float
    reliability_gain: float


class RoundInputs(Model):
    """One flight round. Fields without a default have no safe assumption."""

    payload_kg: float = Field(ge=0)
    empty_mass_kg: float = Field(gt=0)
    span_m: float = Field(gt=0)
    lifting_surfaces: int = Field(ge=1)
    power_W: float = Field(ge=0)
    valid_flight: bool
    stopped_on_runway: bool
    report_score: float = Field(ge=0)
    predicted_payload_kg: float = Field(gt=0)
    # None: not submitted, so the minimum factor applies (NC[7.7.2.1]).
    predicted_empty_mass_kg: float | None = Field(default=None, gt=0)
    # None: removal bonus not earned.
    removal_time_s: float | None = Field(default=None, ge=0)


@register_ruleset("sae_regular_2027")
class SaeRegular2027:
    def __init__(self, params: dict, limits: Limits):
        self.params = Params.model_validate(params)
        self.limits = limits

    def _design_terms(self, payload_kg, empty_mass_kg, span_m, lifting_surfaces):
        p = self.params
        scored_payload_kg = max(
            0.0, min(payload_kg, self.limits.mtow_max_kg - empty_mass_kg)
        )
        ratio = scored_payload_kg / empty_mass_kg
        n = min(lifting_surfaces, p.surfaces_max)
        a, b, c = p.surfaces_polynomial
        return {
            "scored_payload_kg": scored_payload_kg,
            "structural_ratio": ratio,
            "efficiency": p.efficiency_factor * ratio,
            "surface_factor": a * n**2 + b * n + c,
            "span_factor": p.span_decay_base**-span_m,
        }

    def score(self, inputs: RoundInputs) -> ScoreBreakdown:
        p = self.params
        terms = self._design_terms(
            inputs.payload_kg,
            inputs.empty_mass_kg,
            inputs.span_m,
            inputs.lifting_surfaces,
        )

        if inputs.predicted_empty_mass_kg is None:
            terms["fpv"] = p.fpv_min
        else:
            predicted = inputs.predicted_empty_mass_kg
            error = (predicted - inputs.empty_mass_kg) / predicted
            terms["fpv"] = max(p.fpv_min, p.fpv_max - p.fpv_gain * error**2)
        terms["fpr"] = min(
            p.fpr_max,
            p.fpr_base + p.fpr_gain * inputs.report_score / p.report_score_max,
        )
        terms["flight"] = (
            terms["fpv"]
            * terms["fpr"]
            * terms["efficiency"]
            * terms["surface_factor"]
            * terms["span_factor"]
        )

        predicted = inputs.predicted_payload_kg
        error = abs((predicted - terms["scored_payload_kg"]) / predicted)
        terms["accuracy"] = max(
            0.0, p.accuracy_max - p.accuracy_gain * error**p.accuracy_exponent
        )
        terms["stop_bonus"] = (
            p.stop_bonus_factor * terms["structural_ratio"]
            if inputs.stopped_on_runway
            else 0.0
        )

        time_s = inputs.removal_time_s
        if time_s is None:
            terms["removal_bonus"] = 0.0
        elif time_s <= p.removal_full_bonus_time_s:
            terms["removal_bonus"] = p.removal_bonus_max
        else:
            loss = p.removal_gain * (time_s - p.removal_full_bonus_time_s) ** 0.5
            terms["removal_bonus"] = max(0.0, p.removal_bonus_max - loss)

        excess_m = max(0.0, inputs.span_m - self.limits.span_max_m)
        extra = p.span_extra_penalty if excess_m > p.span_excess_threshold_m else 0.0
        terms["dimension_penalty"] = p.span_penalty_per_m * excess_m + extra
        terms["power_penalty"] = p.power_penalty_per_W * max(
            0.0, inputs.power_W - self.limits.power_max_W
        )

        total = (
            terms["flight"]
            + terms["accuracy"]
            + terms["stop_bonus"]
            + terms["removal_bonus"]
            - terms["dimension_penalty"]
            - terms["power_penalty"]
        )
        failures = {
            "invalid_flight": not inputs.valid_flight,
            "payload_below_minimum": inputs.payload_kg < self.limits.payload_min_kg,
            "removal_time_exceeded": (
                time_s is not None and time_s > p.removal_time_max_s
            ),
            "score_not_positive": total <= 0,
        }
        reasons = [reason for reason, failed in failures.items() if failed]
        return ScoreBreakdown(
            terms=terms, total=0.0 if reasons else total, zero_reasons=reasons
        )

    def competition_score(self, rounds) -> ScoreBreakdown:
        p = self.params
        totals = sorted((r.total for r in rounds if not r.zero_reasons), reverse=True)
        if not totals:
            return ScoreBreakdown(
                terms={"best_round": 0.0, "reliability_bonus": 0.0},
                total=0.0,
                zero_reasons=("no_valid_round",),
            )
        bonus = 0.0
        if len(totals) > 1:
            spread = p.reliability_gain * (totals[0] - totals[1]) / totals[0]
            bonus = max(0.0, p.reliability_bonus_max * (1 - spread**2))
        return ScoreBreakdown(
            terms={"best_round": totals[0], "reliability_bonus": bonus},
            total=totals[0] + bonus,
        )

    def proxy_objectives(
        self, *, payload_kg, empty_mass_kg, span_m, lifting_surfaces
    ) -> dict[str, float]:
        terms = self._design_terms(payload_kg, empty_mass_kg, span_m, lifting_surfaces)
        potential = terms["efficiency"] * terms["surface_factor"] * terms["span_factor"]
        return {
            "flight_points": potential,  # flight term with FPV = FPR = 1
            "payload_kg": terms["scored_payload_kg"],
            "empty_mass_kg": empty_mass_kg,
        }
