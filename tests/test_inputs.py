"""Ham veriden bulanık girdilere dönüşüm."""

from __future__ import annotations

import pytest

from transfer_fuzzy.inputs import (
    ClubContext,
    PlayerProfile,
    adjusted_performance,
    consistency,
    cost_ratio,
    to_fuzzy_inputs,
    total_cost_m,
)


def _profile(**changes: object) -> PlayerProfile:
    base: dict[str, object] = {
        "name": "Test",
        "position": "Forvet",
        "league": "Premier League",
        "age": 25,
        "performance_percentile": 80,
        "minutes_played": 1800,
        "team_matches": 40,
        "transfer_fee_m": 10,
        "annual_wage_m": 2,
        "contract_years": 5,
    }
    base.update(changes)
    return PlayerProfile(**base)  # type: ignore[arg-type]


def test_consistency_is_share_of_possible_minutes() -> None:
    assert consistency(1800, 40) == pytest.approx(50.0)
    assert consistency(270, 34) == pytest.approx(8.82, abs=0.01)


def test_consistency_is_capped_at_100() -> None:
    assert consistency(5000, 40) == 100.0


def test_cost_includes_wages_for_the_whole_contract() -> None:
    assert total_cost_m(_profile()) == 20.0
    assert cost_ratio(_profile(), ClubContext(transfer_budget_m=40)) == pytest.approx(50.0)


def test_weaker_league_lowers_performance() -> None:
    assert adjusted_performance(80, "Premier League") == 80
    assert adjusted_performance(80, "Eredivisie") < 80


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: adjusted_performance(120, "Premier League"), "0–100"),
        (lambda: adjusted_performance(50, "Uydurma Lig"), "lig katsayısı"),
        (lambda: consistency(100, 0), "maç sayısı"),
        (lambda: cost_ratio(_profile(), ClubContext(transfer_budget_m=0)), "bütçe"),
    ],
)
def test_invalid_values_are_rejected(call: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        call()  # type: ignore[operator]


def test_to_fuzzy_inputs() -> None:
    inputs = to_fuzzy_inputs(_profile(), ClubContext(transfer_budget_m=40))
    assert (inputs.performance, inputs.consistency, inputs.cost, inputs.age) == (80, 50, 50, 25)
