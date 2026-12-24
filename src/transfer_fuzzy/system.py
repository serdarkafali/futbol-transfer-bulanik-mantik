"""Hiyerarşik Mamdani çıkarım sistemi.

Akış:

    performans ─┐
                ├─► [Alt sistem 1a] ─► sportif değer ─┐
    istikrar ───┘                                     │
                                                      ├─► [Alt sistem 2] ─► uygunluk puanı
    maliyet ────┐                                     │
                ├─► [Alt sistem 1b] ─► finansal uyg. ─┘
    yaş ────────┘

Her alt sistem iki girdili bir Mamdani sistemidir (VE = min, kesme = min,
birleştirme = max, durulaştırma = varsayılan olarak ağırlık merkezi / centroid). Ara çıktılar
sayıya çevrilip bir sonraki alt sisteme girdi olarak verilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt
import skfuzzy as fuzz

from transfer_fuzzy.decision import Recommendation, recommend, short_term_spike_risk
from transfer_fuzzy.rules import (
    FINANCIAL_RULES,
    SPORTING_RULES,
    SUITABILITY_RULES,
    RuleTable,
)

DefuzzifyMethod = Literal["centroid", "bisector", "mom", "som", "lom"]


@dataclass(frozen=True, kw_only=True)
class FiredRule:
    """Ateşlenen bir kural ve ateşlenme derecesi (açıklama için)."""

    row_term: str
    column_term: str
    output_term: str
    strength: float

    def describe(self, table: RuleTable) -> str:
        return (
            f"EĞER {table.rows.name} '{self.row_term}' VE {table.columns.name} "
            f"'{self.column_term}' İSE {table.output.name} '{self.output_term}' "
            f"(derece {self.strength:.2f})"
        )


@dataclass(frozen=True, kw_only=True)
class FuzzyInputs:
    """Sisteme giren dört sayı (hepsi önceden hazırlanmış, birimleri variables.py'de)."""

    performance: float
    consistency: float
    cost: float
    age: float


@dataclass(frozen=True, kw_only=True)
class Evaluation:
    """Bir oyuncunun değerlendirme sonucu."""

    inputs: FuzzyInputs
    sporting_value: float
    financial_fit: float
    score: float
    spike_risk: float
    recommendation: Recommendation
    explanation: dict[str, tuple[FiredRule, ...]]


@dataclass(frozen=True, kw_only=True)
class Inference:
    """Bir alt sistemin bir hesaplamasının ara sonuçları."""

    universe: npt.NDArray[np.float64]  # kesişim noktaları eklenmiş çıktı ızgarası
    aggregated: npt.NDArray[np.float64]  # birleştirilmiş (max) çıktı kümesi
    cuts: dict[str, float]  # her çıktı teriminin kesme yüksekliği
    value: float  # durulaştırılmış sonuç


class SubSystem:
    """İki girdili tek bir Mamdani alt sistemi (bir kural tablosundan kurulur).

    compute() Mamdani'nin beş adımını sırayla yapar:

    1. Bulanıklaştırma: her girdinin her terime üyelik derecesi
       (ör. yaş 24 → genç 0,25 · olgun 0,44 · ileri 0)
    2. Kural ateşleme: "EĞER A VE B" kuralının derecesi = min(A'nın derecesi, B'nin derecesi)
    3. Kesme (implication): kuralın çıktı terimi, ateşlenme derecesinde kesilir
       (çıktı kümesinin tepesi o yüksekliğe indirilir)
    4. Birleştirme (aggregation): bütün kesilmiş kümelerin her noktadaki en büyüğü (max)
    5. Durulaştırma: birleşik kümeden tek bir sayı (varsayılan: ağırlık merkezi)

    Sonuçların scikit-fuzzy'nin ControlSystem'i ile aynı olduğu testle doğrulanır
    (tests/test_system.py). Kendi yazmamızın nedeni hız (~30 kat) ve adımların
    kodda açıkça görünmesi.
    """

    def __init__(self, table: RuleTable, defuzzify_method: DefuzzifyMethod) -> None:
        self.table = table
        self.defuzzify_method = defuzzify_method
        self._universe = table.output.universe
        self._output_sets = {
            term.name: term.membership(self._universe) for term in table.output.terms
        }

    def compute(self, row_value: float, column_value: float) -> float:
        """İki girdiyi alır, durulaştırılmış çıktıyı (0–100) döndürür."""
        return self.infer(row_value, column_value).value

    def infer(self, row_value: float, column_value: float) -> Inference:
        """Mamdani'nin beş adımı; ara sonuçlarla birlikte (arayüzde çizilir)."""
        # 1) bulanıklaştırma
        row_degrees = self.table.rows.degrees(row_value)
        column_degrees = self.table.columns.degrees(column_value)

        # 2) kural ateşleme (VE = min). Aynı çıktı terimine giden kurallardan
        #    en güçlüsü o terimin kesme yüksekliği olur (max).
        cuts = dict.fromkeys(self._output_sets, 0.0)
        for (row, column), result in self.table.cells.items():
            strength = min(row_degrees[row], column_degrees[column])
            cuts[result] = max(cuts[result], strength)
        if not any(cuts.values()):
            raise ValueError(
                f"{self.table.output.name}: hiçbir kural ateşlenmedi ({row_value}, {column_value})"
            )

        # Kesme çizgisinin üyelik eğrisini kestiği tam noktalar ızgaraya eklenir;
        # yoksa kesilmiş kümenin köşeleri ızgara aralığına düşer ve sonuç biraz kayar.
        extra = [
            fuzz.interp_universe(self._universe, self._output_sets[name], cut)
            for name, cut in cuts.items()
        ]
        universe = np.union1d(self._universe, np.concatenate(extra))

        # 3) kesme (min) + 4) birleştirme (max)
        aggregated = np.zeros_like(universe)
        for name, cut in cuts.items():
            curve = fuzz.interp_membership(self._universe, self._output_sets[name], universe)
            np.maximum(aggregated, np.minimum(cut, curve), out=aggregated)

        # 5) durulaştırma
        value = float(fuzz.defuzz(universe, aggregated, self.defuzzify_method))
        return Inference(universe=universe, aggregated=aggregated, cuts=cuts, value=value)

    def fired_rules(self, row_value: float, column_value: float, top: int) -> tuple[FiredRule, ...]:
        """En güçlü ateşlenen kurallar (VE = min). Kararı açıklamak için kullanılır."""
        row_degrees = self.table.rows.degrees(row_value)
        column_degrees = self.table.columns.degrees(column_value)
        fired = [
            FiredRule(
                row_term=row,
                column_term=column,
                output_term=result,
                strength=min(row_degrees[row], column_degrees[column]),
            )
            for (row, column), result in self.table.cells.items()
        ]
        fired = [rule for rule in fired if rule.strength > 0]
        fired.sort(key=lambda rule: rule.strength, reverse=True)
        return tuple(fired[:top])


class TransferEvaluator:
    """Dört girdiyi alıp Transfer Uygunluk Puanı ve tavsiye üreten sistem."""

    def __init__(self, defuzzify_method: DefuzzifyMethod = "centroid") -> None:
        self.defuzzify_method = defuzzify_method
        self._sporting = SubSystem(SPORTING_RULES, defuzzify_method)
        self._financial = SubSystem(FINANCIAL_RULES, defuzzify_method)
        self._suitability = SubSystem(SUITABILITY_RULES, defuzzify_method)

    @property
    def subsystems(self) -> tuple[SubSystem, SubSystem, SubSystem]:
        """Sportif, finansal ve son alt sistem (arayüz ve deneyler için)."""
        return self._sporting, self._financial, self._suitability

    def score(self, inputs: FuzzyInputs) -> float:
        """Sadece puanı hesaplar (deneylerde binlerce kez çağrılır, açıklama üretmez)."""
        sporting = self._sporting.compute(inputs.performance, inputs.consistency)
        financial = self._financial.compute(inputs.cost, inputs.age)
        return self._suitability.compute(sporting, financial)

    def evaluate(self, inputs: FuzzyInputs, top_rules: int = 3) -> Evaluation:
        """Puan + ara çıktılar + risk + tavsiye + ateşlenen kurallar."""
        sporting = self._sporting.compute(inputs.performance, inputs.consistency)
        financial = self._financial.compute(inputs.cost, inputs.age)
        score = self._suitability.compute(sporting, financial)
        risk = short_term_spike_risk(inputs.performance, inputs.consistency)
        return Evaluation(
            inputs=inputs,
            sporting_value=sporting,
            financial_fit=financial,
            score=score,
            spike_risk=risk,
            recommendation=recommend(
                score=score,
                sporting_value=sporting,
                financial_fit=financial,
                spike_risk=risk,
            ),
            explanation={
                SPORTING_RULES.output.name: self._sporting.fired_rules(
                    inputs.performance, inputs.consistency, top_rules
                ),
                FINANCIAL_RULES.output.name: self._financial.fired_rules(
                    inputs.cost, inputs.age, top_rules
                ),
                SUITABILITY_RULES.output.name: self._suitability.fired_rules(
                    sporting, financial, top_rules
                ),
            },
        )
