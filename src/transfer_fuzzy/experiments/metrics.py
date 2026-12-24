"""Deney ölçüleri.

AUC (eğri altındaki alan): rastgele seçilen bir "olumlu" örneğin (ör. yeni
kulüpte oynayan) puanının, rastgele bir "olumsuz" örneğin (oynamayan)
puanından yüksek olma olasılığı.
    0,50 = yazı-tura (ayırt edemiyor), 1,00 = kusursuz ayırıyor.
Eşik seçmeye gerek bırakmadığı için puanları kıyaslamak için uygundur.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy.stats import mannwhitneyu

FloatArray = npt.NDArray[np.float64]


@dataclass(frozen=True, kw_only=True)
class AucResult:
    auc: float
    low: float  # %95 güven aralığı alt sınır
    high: float  # %95 güven aralığı üst sınır
    p_value: float  # "gerçekte ayırt edemiyor" varsayımı altında bu sonucun olasılığı

    def format(self) -> str:
        return f"{self.auc:.3f} [{self.low:.3f}–{self.high:.3f}], p = {self.p_value:.4f}"


def auc(positive: FloatArray, negative: FloatArray) -> float:
    """Mann-Whitney U istatistiğinden AUC (eşitlikler yarım sayılır)."""
    if len(positive) == 0 or len(negative) == 0:
        raise ValueError("iki grup da boş olmamalı")
    statistic = mannwhitneyu(positive, negative).statistic
    return float(statistic / (len(positive) * len(negative)))


def auc_with_interval(
    positive: FloatArray, negative: FloatArray, *, resamples: int = 2000, seed: int = 42
) -> AucResult:
    """AUC, bootstrap ile %95 güven aralığı ve Mann-Whitney p değeri.

    Bootstrap: iki gruptan yerine koyarak yeniden örneklem çekilir, AUC tekrar
    hesaplanır; 2000 sonucun %2,5 ve %97,5'lik dilimleri aralığı verir.
    """
    rng = np.random.default_rng(seed)
    samples = [
        auc(rng.choice(positive, len(positive)), rng.choice(negative, len(negative)))
        for _ in range(resamples)
    ]
    low, high = np.percentile(samples, [2.5, 97.5])
    p_value = float(mannwhitneyu(positive, negative, alternative="two-sided").pvalue)
    return AucResult(auc=auc(positive, negative), low=float(low), high=float(high), p_value=p_value)


def largest_jump(scores: FloatArray) -> float:
    """Ardışık iki nokta arasındaki en büyük puan değişimi (sıçrama ölçüsü)."""
    return float(np.abs(np.diff(scores)).max())
