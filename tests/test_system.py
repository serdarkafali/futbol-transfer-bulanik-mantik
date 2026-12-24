"""Hiyerarşik sistemin davranışı: senaryolar, monotonluk, sürekli değişim."""

from __future__ import annotations

import numpy as np
import pytest
import skfuzzy.control as ctrl

from transfer_fuzzy.decision import Recommendation, recommend, short_term_spike_risk
from transfer_fuzzy.examples import EXAMPLE_CLUB, EXAMPLE_PLAYERS
from transfer_fuzzy.inputs import to_fuzzy_inputs
from transfer_fuzzy.rules import ALL_RULES, RuleTable
from transfer_fuzzy.system import FuzzyInputs, SubSystem, TransferEvaluator
from transfer_fuzzy.variables import Variable


@pytest.fixture(scope="module")
def evaluator() -> TransferEvaluator:
    return TransferEvaluator()


def _inputs(**changes: float) -> FuzzyInputs:
    base = {"performance": 70.0, "consistency": 70.0, "cost": 50.0, "age": 26.0}
    base.update(changes)
    return FuzzyInputs(**base)


@pytest.mark.parametrize(
    ("index", "expected"),
    [
        (0, Recommendation.RISKY),
        (1, Recommendation.OPPORTUNITY),
        (2, Recommendation.AVOID),
        (3, Recommendation.BUY),
        (4, Recommendation.AVOID),
    ],
    ids=["parlayan", "firsat", "yasli-yildiz", "istikrarli", "zayif"],
)
def test_proposal_scenarios(
    evaluator: TransferEvaluator, index: int, expected: Recommendation
) -> None:
    player = EXAMPLE_PLAYERS[index]
    result = evaluator.evaluate(to_fuzzy_inputs(player, EXAMPLE_CLUB))
    assert result.recommendation is expected


def test_score_stays_in_range(evaluator: TransferEvaluator) -> None:
    rng = np.random.default_rng(7)
    for _ in range(200):
        inputs = _inputs(
            performance=rng.uniform(0, 100),
            consistency=rng.uniform(0, 100),
            cost=rng.uniform(0, 150),
            age=rng.uniform(16, 40),
        )
        assert 0 <= evaluator.score(inputs) <= 100


@pytest.mark.parametrize(
    ("field", "values", "direction"),
    [
        ("performance", np.linspace(0, 100, 41), +1),
        ("consistency", np.linspace(0, 100, 41), +1),
        ("cost", np.linspace(0, 150, 41), -1),
    ],
)
def test_score_moves_in_the_expected_direction(
    evaluator: TransferEvaluator, field: str, values: np.ndarray, direction: int
) -> None:
    scores = [evaluator.score(_inputs(**{field: float(v)})) for v in values]
    steps = direction * np.diff(scores)
    assert steps.min() >= -0.5  # küçük sayısal dalgalanmaya izin
    assert direction * (scores[-1] - scores[0]) > 20


@pytest.mark.parametrize(
    ("field", "start", "stop"),
    [("age", 20.0, 34.0), ("performance", 0.0, 100.0), ("cost", 0.0, 150.0)],
)
def test_score_has_no_cliffs(
    evaluator: TransferEvaluator, field: str, start: float, stop: float
) -> None:
    # Bulanık mantığın asıl gerekçesi: keskin eşikteki gibi bir sıçrama olmamalı.
    # Sürekli bir fonksiyonda adım 10 kat küçülünce en büyük değişim de belirgin
    # şekilde küçülür; bir sıçramada ise aynı kalır.
    def largest_jump(step: float) -> float:
        values = np.arange(start, stop, step)
        scores = [evaluator.score(_inputs(**{field: float(v)})) for v in values]
        return float(np.abs(np.diff(scores)).max())

    assert largest_jump(0.05) < largest_jump(0.5) / 4


def test_short_spike_risk_is_highest_for_good_form_without_minutes() -> None:
    assert short_term_spike_risk(95, 5) == pytest.approx(1.0)
    assert short_term_spike_risk(95, 90) == 0.0
    assert short_term_spike_risk(20, 5) == 0.0


def test_risk_overrides_a_high_score() -> None:
    result = recommend(score=95, sporting_value=90, financial_fit=90, spike_risk=0.8)
    assert result is Recommendation.RISKY


def test_explanation_lists_strongest_rules_first(evaluator: TransferEvaluator) -> None:
    result = evaluator.evaluate(_inputs(performance=95, consistency=10))
    fired = result.explanation["sportif değer"]
    assert fired[0].row_term == "çok iyi"
    assert fired[0].column_term == "düşük"
    strengths = [rule.strength for rule in fired]
    assert strengths == sorted(strengths, reverse=True)


@pytest.mark.parametrize("method", ["centroid", "bisector", "mom"])
def test_other_defuzzification_methods_work(method: str) -> None:
    evaluator = TransferEvaluator(defuzzify_method=method)  # type: ignore[arg-type]
    assert 0 <= evaluator.score(_inputs()) <= 100


def _reference_control_system(table: RuleTable, method: str) -> ctrl.ControlSystemSimulation:
    """Aynı kural tablosunun scikit-fuzzy ControlSystem ile kurulmuş hali (referans)."""

    def antecedent(variable: Variable) -> ctrl.Antecedent:
        result = ctrl.Antecedent(variable.universe, variable.name)
        for term in variable.terms:
            result[term.name] = term.membership(variable.universe)
        return result

    rows, columns = antecedent(table.rows), antecedent(table.columns)
    output = ctrl.Consequent(table.output.universe, table.output.name, defuzzify_method=method)
    for term in table.output.terms:
        output[term.name] = term.membership(table.output.universe)
    rules = [
        ctrl.Rule(rows[row] & columns[column], output[result])
        for (row, column), result in table.cells.items()
    ]
    return ctrl.ControlSystemSimulation(ctrl.ControlSystem(rules))


@pytest.mark.parametrize("method", ["centroid", "bisector", "mom"])
@pytest.mark.parametrize("table", ALL_RULES, ids=lambda t: t.output.name)
def test_own_mamdani_matches_scikit_fuzzy(table: RuleTable, method: str) -> None:
    ours = SubSystem(table, method)  # type: ignore[arg-type]
    # mom, "en yüksek değerdeki noktaların ortalaması"dır. Kesişim noktasının değeri
    # kesme yüksekliğine kayan nokta hassasiyetinde eşit olup olmamasına göre
    # ortalamaya girer ya da girmez; bu yüzden iki uygulama birkaç onda bir
    # ayrışabilir. centroid ve bisector alan üzerinden hesaplandığı için birebir tutar.
    tolerance = 0.5 if method == "mom" else 1e-6
    reference = _reference_control_system(table, method)
    rng = np.random.default_rng(3)
    for _ in range(150):
        row = float(rng.uniform(table.rows.low, table.rows.high))
        column = float(rng.uniform(table.columns.low, table.columns.high))
        reference.input[table.rows.name] = row
        reference.input[table.columns.name] = column
        reference.compute()
        expected = reference.output[table.output.name]
        assert ours.compute(row, column) == pytest.approx(expected, abs=tolerance)
