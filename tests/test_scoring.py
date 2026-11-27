"""Golden tests of the provisional 2027 ruleset.

SYNTHETIC cases: computed by hand from the 2026 equations cited in data/regulations/2027.toml.
The regulation gives no worked example, so the team should check them.
"""

import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from core.schemas import Regulation
from core.scoring import load_ruleset, register_ruleset
from core.scoring.rulesets.sae_regular_2027 import RoundInputs

REGULATION = Path(__file__).parents[1] / "data" / "regulations" / "2027.toml"

# EE = 12/3 = 4, PEE = 200, N=2 factor = 1.00, span factor = 1.15**-2 = 0.7561436673
BASE = {
    "payload_kg": 12.0,
    "empty_mass_kg": 3.0,
    "span_m": 2.0,
    "lifting_surfaces": 2,
    "power_W": 600.0,
    "valid_flight": True,
    "stopped_on_runway": True,
    "report_score": 185.0,
    "predicted_payload_kg": 12.0,
    "predicted_empty_mass_kg": 3.0,
    "removal_time_s": 20.0,
}


def regulation():
    with REGULATION.open("rb") as file:
        return Regulation.model_validate(tomllib.load(file))


RULESET = load_ruleset(regulation())


def score(**changes):
    return RULESET.score(RoundInputs(**{**BASE, **changes}))


def term(name, **changes):
    return dict(score(**changes).terms)[name]


def test_full_round():
    result = score()
    terms = dict(result.terms)
    assert terms["flight"] == pytest.approx(166.3516068)  # 1.10 * 1.00 * 200 * 0.756...
    assert terms["accuracy"] == pytest.approx(30.0)
    assert terms["stop_bonus"] == pytest.approx(8.0)
    assert terms["removal_bonus"] == pytest.approx(20.0)
    assert terms["dimension_penalty"] == terms["power_penalty"] == 0.0
    assert result.total == pytest.approx(224.3516068)
    assert result.zero_reasons == ()


@pytest.mark.parametrize(
    "name, changes, expected",
    [
        # eq. 7.3
        ("fpv", {"empty_mass_kg": 3.3}, 0.95),
        ("fpv", {"empty_mass_kg": 3.6}, 0.80),
        ("fpv", {"predicted_empty_mass_kg": None}, 0.80),
        # eq. 7.4
        ("fpr", {"report_score": 74.0}, 0.80),
        ("fpr", {"report_score": 185.0}, 1.00),
        ("fpr", {"report_score": 0.0}, 0.50),
        # eq. 7.5
        ("surface_factor", {"lifting_surfaces": 1}, 1.22),
        ("surface_factor", {"lifting_surfaces": 3}, 1.15),
        ("surface_factor", {"lifting_surfaces": 5}, 1.15),
        ("span_factor", {"span_m": 4.0}, 0.5717532456),
        # R[7.6.0.1]: 18 kg on a 5 kg aircraft counts as 15 kg
        ("efficiency", {"payload_kg": 18.0, "empty_mass_kg": 5.0}, 150.0),
        # eq. 7.6
        ("accuracy", {"predicted_payload_kg": 12.5}, 27.0305),
        ("accuracy", {"predicted_payload_kg": 10.0}, 0.0),
        # eq. 7.7
        ("stop_bonus", {"stopped_on_runway": False}, 0.0),
        # eq. 7.8
        ("removal_bonus", {"removal_time_s": 5.0}, 20.0),
        ("removal_bonus", {"removal_time_s": 21.0}, 13.676),
        ("removal_bonus", {"removal_time_s": 30.0}, 0.00176),
        ("removal_bonus", {"removal_time_s": 40.0}, 0.0),
        ("removal_bonus", {"removal_time_s": None}, 0.0),
        # R[7.2.0.1]
        ("dimension_penalty", {"span_m": 4.03}, 3.0),
        ("dimension_penalty", {"span_m": 4.05}, 5.0),
        ("dimension_penalty", {"span_m": 4.06}, 26.0),
        ("power_penalty", {"power_W": 610.0}, 5.0),
    ],
)
def test_terms(name, changes, expected):
    assert term(name, **changes) == pytest.approx(expected, abs=1e-4)


@pytest.mark.parametrize(
    "changes, reason",
    [
        ({"valid_flight": False}, "invalid_flight"),
        ({"payload_kg": 4.99}, "payload_below_minimum"),
        ({"removal_time_s": 601.0}, "removal_time_exceeded"),
        ({"power_W": 2000.0}, "score_not_positive"),
    ],
)
def test_zero_score_conditions(changes, reason):
    result = score(**changes)
    assert result.total == 0.0
    assert reason in result.zero_reasons


@pytest.mark.parametrize("changes", [{"payload_kg": 5.0}, {"removal_time_s": 600.0}])
def test_limits_themselves_are_valid(changes):
    assert score(**changes).zero_reasons == ()


def rounds(*totals):
    return [score().model_copy(update={"total": total}) for total in totals]


@pytest.mark.parametrize(
    "totals, bonus, total",
    [
        ((180.0, 200.0), 15.0, 215.0),  # 20 * (1 - (5 * 20/200)**2)
        ((200.0, 200.0, 100.0), 20.0, 220.0),
        ((200.0, 160.0), 0.0, 200.0),
        ((200.0, 100.0), 0.0, 200.0),
        ((200.0,), 0.0, 200.0),
    ],
)
def test_competition_adds_one_reliability_bonus(totals, bonus, total):
    result = RULESET.competition_score(rounds(*totals))
    assert dict(result.terms)["reliability_bonus"] == pytest.approx(bonus)
    assert result.total == pytest.approx(total)


def test_competition_ignores_invalid_rounds():
    invalid = score(valid_flight=False).model_copy(update={"total": 999.0})
    assert RULESET.competition_score([invalid, *rounds(200.0)]).total == 200.0
    result = RULESET.competition_score([invalid])
    assert result.total == 0.0
    assert result.zero_reasons == ("no_valid_round",)


def test_proxy_objectives_trade_payload_against_span():
    small = RULESET.proxy_objectives(
        payload_kg=12.0, empty_mass_kg=3.0, span_m=2.0, lifting_surfaces=2
    )
    large = RULESET.proxy_objectives(
        payload_kg=14.0, empty_mass_kg=3.3, span_m=2.5, lifting_surfaces=2
    )
    assert small == pytest.approx(
        {"flight_points": 151.2287, "payload_kg": 12.0, "empty_mass_kg": 3.0}, abs=1e-3
    )
    assert large["flight_points"] == pytest.approx(149.5683, abs=1e-3)


def test_proxy_payload_is_capped_by_the_mass_limit():
    proxy = RULESET.proxy_objectives(
        payload_kg=18.0, empty_mass_kg=5.0, span_m=2.0, lifting_surfaces=2
    )
    assert proxy["payload_kg"] == 15.0


def test_inputs_without_a_safe_default_are_required():
    for name in ("report_score", "predicted_payload_kg", "power_W", "valid_flight"):
        data = {key: value for key, value in BASE.items() if key != name}
        with pytest.raises(ValidationError, match=name):
            RoundInputs(**data)


def test_misspelled_or_missing_parameters_are_rejected():
    data = regulation().model_dump()
    params = dict(data["scoring_params"])
    params["fpv_gian"] = params.pop("fpv_gain")
    with pytest.raises(ValidationError, match="fpv_gain"):
        load_ruleset(Regulation.model_validate({**data, "scoring_params": params}))


def test_limits_have_a_single_source():
    data = regulation().model_dump()
    data["limits"] = {**data["limits"], "span_max_m": 3.0}
    ruleset = load_ruleset(Regulation.model_validate(data))
    result = ruleset.score(RoundInputs(**{**BASE, "span_m": 3.03}))
    assert dict(result.terms)["dimension_penalty"] == pytest.approx(3.0)


def test_unknown_and_duplicate_ruleset_names_are_rejected():
    other = Regulation.model_validate(
        {**regulation().model_dump(), "scoring_ruleset": "sae_regular_1999"}
    )
    with pytest.raises(ValueError, match="sae_regular_1999"):
        load_ruleset(other)
    with pytest.raises(ValueError, match="already registered"):
        register_ruleset("sae_regular_2027")(object)
