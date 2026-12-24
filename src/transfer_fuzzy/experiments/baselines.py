"""Kıyas yöntemleri (baseline): bulanık sistemin karşılaştırıldığı iki klasik yol.

1. Keskin kural sistemi: AYNI kural tabloları, AYNI terimler; tek fark, her girdi
   tek bir terime "tam" atanır (en yüksek üyelikli terim) ve kuralın sonucu o
   terimin merkez değeridir. Böylece iki sistem arasındaki tek fark bulanıklıktır.
   Hocanın "bunu if-else ile de yapardım" sorusunun deneysel cevabı budur.

2. Ağırlıklı ortalama: her girdi 0–1'e çevrilip sabit ağırlıklarla toplanır.
   Ağırlıklar ÖNCEDEN seçildi, veriye göre ayarlanmadı (adil kıyas için).
"""

from __future__ import annotations

from functools import cache

import numpy as np

from transfer_fuzzy.rules import FINANCIAL_RULES, SPORTING_RULES, SUITABILITY_RULES, RuleTable
from transfer_fuzzy.system import FuzzyInputs
from transfer_fuzzy.variables import COST, Variable


def strongest_term(variable: Variable, value: float) -> str:
    """Değerin en yüksek üyelik derecesine sahip olduğu terim (keskin atama)."""
    degrees = variable.degrees(value)
    return max(variable.term_names, key=lambda name: degrees[name])


@cache
def term_centre(variable: Variable, term_name: str) -> float:
    """Bir terimin ağırlık merkezi: keskin sistemde kuralın vereceği tek sayı."""
    universe = variable.universe
    term = next(t for t in variable.terms if t.name == term_name)
    weights = term.membership(universe)
    return float(np.sum(universe * weights) / np.sum(weights))


class CrispEvaluator:
    """Bulanık sistemle aynı kural tabanını keskin eşiklerle çalıştırır."""

    def _apply(self, table: RuleTable, row_value: float, column_value: float) -> float:
        row = strongest_term(table.rows, row_value)
        column = strongest_term(table.columns, column_value)
        return term_centre(table.output, table.cells[(row, column)])

    def sporting_value(self, inputs: FuzzyInputs) -> float:
        return self._apply(SPORTING_RULES, inputs.performance, inputs.consistency)

    def financial_fit(self, inputs: FuzzyInputs) -> float:
        return self._apply(FINANCIAL_RULES, inputs.cost, inputs.age)

    def score(self, inputs: FuzzyInputs) -> float:
        return self._apply(
            SUITABILITY_RULES, self.sporting_value(inputs), self.financial_fit(inputs)
        )


# Ağırlıklı ortalama: ağırlıklar toplamı 1.
WEIGHTS = {"performance": 0.35, "consistency": 0.20, "cost": 0.30, "age": 0.15}
IDEAL_MAX_AGE = 24.0  # bu yaşa kadar yaş puanı tam
ZERO_SCORE_AGE = 34.0  # bu yaşta yaş puanı 0


def weighted_parts(inputs: FuzzyInputs) -> dict[str, float]:
    """Her girdinin 0–1 arası "iyilik" puanı."""
    age_part = (ZERO_SCORE_AGE - inputs.age) / (ZERO_SCORE_AGE - IDEAL_MAX_AGE)
    return {
        "performance": inputs.performance / 100,
        "consistency": inputs.consistency / 100,
        "cost": 1 - COST.clip(inputs.cost) / COST.high,
        "age": min(1.0, max(0.0, age_part)),
    }


def weighted_score(inputs: FuzzyInputs) -> float:
    """Ağırlıklı ortalama puan (0–100)."""
    parts = weighted_parts(inputs)
    return 100 * sum(WEIGHTS[name] * value for name, value in parts.items())


def weighted_sporting_value(inputs: FuzzyInputs) -> float:
    """Sadece sportif iki girdinin ağırlıklı ortalaması (0–100)."""
    parts = weighted_parts(inputs)
    total = WEIGHTS["performance"] + WEIGHTS["consistency"]
    return (
        100
        * (
            WEIGHTS["performance"] * parts["performance"]
            + WEIGHTS["consistency"] * parts["consistency"]
        )
        / total
    )
