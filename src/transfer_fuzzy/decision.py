"""Puanı sözel bir tavsiyeye çeviren son adım.

Puan (0–100) bulanık sistemden gelir. Yöneticiye ise net bir öneri lazım,
bu yüzden en sonda puan bantlara ayrılır. Bu tek keskin adım bilerek en
sona bırakıldı: bütün tartma işi bulanık yapılır, sadece sonuç etiketlenir.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum

from transfer_fuzzy.variables import CONSISTENCY, PERFORMANCE


class Recommendation(Enum):
    BUY = "Kesinlikle Al"
    OPPORTUNITY = "Fırsat Transferi"
    WATCH = "İzlemeye Devam Et"
    RISKY = "Riskli – Acele Etme"
    AVOID = "Uzak Dur"


@dataclass(frozen=True, kw_only=True)
class Thresholds:
    """Tavsiye bantlarının sınırları. Deneylerde kaydırılıp duyarlılığı ölçülür."""

    buy: float = 70.0
    watch: float = 45.0
    # Fırsat: puan iyi, ama bunu oyuncunun kalitesinden çok fiyatı sağlıyor.
    opportunity: float = 55.0
    opportunity_min_financial_fit: float = 75.0
    opportunity_max_sporting_value: float = 72.5  # "yüksek" teriminin tepe noktası
    spike_risk: float = 0.5

    def shifted(self, points: float) -> Thresholds:
        """Bütün puan eşiklerini aynı miktarda kaydırılmış bir kopya."""
        return replace(
            self,
            buy=self.buy + points,
            watch=self.watch + points,
            opportunity=self.opportunity + points,
        )


DEFAULT_THRESHOLDS = Thresholds()


def short_term_spike_risk(performance: float, consistency: float) -> float:
    """ "Kısa vadeli parlama" riskinin derecesi (0–1).

    Kural: performans (iyi VEYA çok iyi) VE istikrar düşük.
    VEYA = max, VE = min. Sonuç bir bulanık kuralın ateşlenme derecesidir.
    """
    perf = PERFORMANCE.degrees(performance)
    cons = CONSISTENCY.degrees(consistency)
    return min(max(perf["iyi"], perf["çok iyi"]), cons["düşük"])


def is_opportunity(
    *,
    score: float,
    sporting_value: float,
    financial_fit: float,
    thresholds: Thresholds = DEFAULT_THRESHOLDS,
) -> bool:
    """Oyuncu yıldız değil ama koşullar çok uygun mu?"""
    return (
        score >= thresholds.opportunity
        and financial_fit >= thresholds.opportunity_min_financial_fit
        and sporting_value < thresholds.opportunity_max_sporting_value
    )


def recommend(
    *,
    score: float,
    sporting_value: float,
    financial_fit: float,
    spike_risk: float,
    thresholds: Thresholds = DEFAULT_THRESHOLDS,
) -> Recommendation:
    """Puan, ara çıktılar ve risk derecesinden tavsiyeyi seçer.

    Sıra önemlidir:
    1. Önce risk: az maçla gelen yüksek puan "Kesinlikle Al" dememeli.
    2. Sonra fırsat: puanı fiyatı sayesinde yüksek olan oyuncu ayrı işaretlenir.
    3. Sonra puan bantları.
    """
    if spike_risk >= thresholds.spike_risk:
        return Recommendation.RISKY
    if is_opportunity(
        score=score,
        sporting_value=sporting_value,
        financial_fit=financial_fit,
        thresholds=thresholds,
    ):
        return Recommendation.OPPORTUNITY
    if score >= thresholds.buy:
        return Recommendation.BUY
    if score >= thresholds.watch:
        return Recommendation.WATCH
    return Recommendation.AVOID
