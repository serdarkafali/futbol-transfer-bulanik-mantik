"""Kıyas yöntemleri ve deney ölçüleri."""

from __future__ import annotations

import numpy as np
import pytest

from transfer_fuzzy.decision import DEFAULT_THRESHOLDS, Recommendation, Thresholds, recommend
from transfer_fuzzy.experiments.baselines import (
    CrispEvaluator,
    strongest_term,
    term_centre,
    weighted_score,
)
from transfer_fuzzy.experiments.metrics import auc, auc_with_interval, largest_jump
from transfer_fuzzy.system import FuzzyInputs, TransferEvaluator
from transfer_fuzzy.variables import AGE, SUITABILITY


def _inputs(**changes: float) -> FuzzyInputs:
    base = {"performance": 70.0, "consistency": 70.0, "cost": 50.0, "age": 26.0}
    base.update(changes)
    return FuzzyInputs(**base)


def test_strongest_term_and_centre() -> None:
    assert strongest_term(AGE, 18) == "genç"
    assert strongest_term(AGE, 26.5) == "olgun"
    assert term_centre(SUITABILITY, "orta") == pytest.approx(50.0)


def test_crisp_system_only_takes_a_few_values() -> None:
    crisp = CrispEvaluator()
    scores = {round(crisp.score(_inputs(age=float(a))), 3) for a in np.arange(16, 40, 0.1)}
    assert len(scores) <= len(SUITABILITY.terms)


def test_crisp_system_jumps_where_fuzzy_system_does_not() -> None:
    crisp, fuzzy = CrispEvaluator(), TransferEvaluator()
    ages = np.arange(20, 34, 0.05)
    crisp_scores = np.array([crisp.score(_inputs(age=float(a))) for a in ages])
    fuzzy_scores = np.array([fuzzy.score(_inputs(age=float(a))) for a in ages])
    assert largest_jump(crisp_scores) > 10
    assert largest_jump(fuzzy_scores) < 3


def test_weighted_score_is_bounded_and_rewards_better_inputs() -> None:
    best = weighted_score(_inputs(performance=100, consistency=100, cost=0, age=20))
    worst = weighted_score(_inputs(performance=0, consistency=0, cost=150, age=38))
    assert best == pytest.approx(100)
    assert worst == pytest.approx(0)


def test_auc_known_values() -> None:
    assert auc(np.array([3.0, 4.0]), np.array([1.0, 2.0])) == 1.0
    assert auc(np.array([1.0, 2.0]), np.array([3.0, 4.0])) == 0.0
    assert auc(np.array([1.0, 2.0]), np.array([1.0, 2.0])) == 0.5


def test_auc_interval_contains_the_estimate() -> None:
    rng = np.random.default_rng(0)
    result = auc_with_interval(rng.normal(1, 1, 200), rng.normal(0, 1, 200), resamples=300)
    assert result.low <= result.auc <= result.high
    assert result.p_value < 0.001


def test_auc_rejects_an_empty_group() -> None:
    with pytest.raises(ValueError, match="boş"):
        auc(np.array([]), np.array([1.0]))


def test_shifted_thresholds_change_the_band() -> None:
    def decide(thresholds: Thresholds) -> Recommendation:
        return recommend(
            score=72.5,
            sporting_value=80.0,
            financial_fit=60.0,
            spike_risk=0.0,
            thresholds=thresholds,
        )

    assert decide(DEFAULT_THRESHOLDS) is Recommendation.BUY
    assert decide(DEFAULT_THRESHOLDS.shifted(5)) is Recommendation.WATCH
