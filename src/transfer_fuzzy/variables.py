"""Bulanık değişkenlerin tek tanım yeri.

Her değişkenin evreni (alabileceği değer aralığı) ve sözel terimleri
(ör. "genç", "pahalı") burada durur. Sistem, grafikler ve rapor tabloları
hep bu tanımları okur; bir sınırı değiştirmek için tek bir yere bakılır.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np
import numpy.typing as npt
import skfuzzy as fuzz

FloatArray = npt.NDArray[np.float64]


class Shape(Enum):
    """Üyelik fonksiyonunun şekli."""

    TRIANGLE = "üçgen"  # 3 nokta: a (başlangıç), b (tepe), c (bitiş)
    TRAPEZOID = "yamuk"  # 4 nokta: a, b ve c arası düz tepe, d bitiş


@dataclass(frozen=True, kw_only=True)
class Term:
    """Bir sözel terim: adı, şekli ve şeklin köşe noktaları."""

    name: str
    shape: Shape
    points: tuple[float, ...]

    def __post_init__(self) -> None:
        expected = 3 if self.shape is Shape.TRIANGLE else 4
        if len(self.points) != expected:
            raise ValueError(f"{self.name}: {self.shape.value} için {expected} nokta gerekir")
        if list(self.points) != sorted(self.points):
            raise ValueError(f"{self.name}: noktalar küçükten büyüğe sıralı olmalı")

    def membership(self, universe: FloatArray) -> FloatArray:
        """Evrendeki her değer için üyelik derecesini (0–1) döndürür."""
        if self.shape is Shape.TRIANGLE:
            return np.asarray(fuzz.trimf(universe, list(self.points)), dtype=np.float64)
        return np.asarray(fuzz.trapmf(universe, list(self.points)), dtype=np.float64)


@dataclass(frozen=True, kw_only=True)
class Variable:
    """Bir bulanık değişken: adı, birimi, evreni ve terimleri."""

    name: str
    unit: str
    low: float
    high: float
    terms: tuple[Term, ...]
    step: float = 0.5

    @property
    def universe(self) -> FloatArray:
        """Değişkenin ayrık evreni (hesaplamada kullanılan değer ızgarası)."""
        count = round((self.high - self.low) / self.step) + 1
        return np.linspace(self.low, self.high, count, dtype=np.float64)

    @property
    def term_names(self) -> tuple[str, ...]:
        return tuple(term.name for term in self.terms)

    def clip(self, value: float) -> float:
        """Evren dışındaki bir değeri en yakın sınıra çeker."""
        return min(max(value, self.low), self.high)

    def degrees(self, value: float) -> dict[str, float]:
        """Tek bir değerin her terime üyelik derecesi (bulanıklaştırma)."""
        x = np.array([self.clip(value)], dtype=np.float64)
        return {term.name: float(term.membership(x)[0]) for term in self.terms}


def _tri(name: str, a: float, b: float, c: float) -> Term:
    return Term(name=name, shape=Shape.TRIANGLE, points=(a, b, c))


def _trap(name: str, a: float, b: float, c: float, d: float) -> Term:
    return Term(name=name, shape=Shape.TRAPEZOID, points=(a, b, c, d))


# ---------------------------------------------------------------- girdiler

PERFORMANCE = Variable(
    name="performans",
    unit="mevkisindeki oyunculara göre yüzdelik (0–100), lig katsayısıyla düzeltilmiş",
    low=0,
    high=100,
    terms=(
        _trap("düşük", 0, 0, 25, 45),
        _tri("orta", 30, 50, 70),
        _tri("iyi", 55, 72, 88),
        _trap("çok iyi", 75, 90, 100, 100),
    ),
)

CONSISTENCY = Variable(
    name="istikrar",
    unit="oynadığı dakikanın mümkün dakikaya oranı (%)",
    low=0,
    high=100,
    terms=(
        _trap("düşük", 0, 0, 20, 45),
        _tri("orta", 30, 55, 80),
        _trap("yüksek", 65, 85, 100, 100),
    ),
)

COST = Variable(
    name="maliyet",
    unit="(bonservis + sözleşme boyu maaş) / transfer bütçesi (%)",
    low=0,
    high=150,
    terms=(
        _trap("düşük", 0, 0, 20, 45),
        _tri("orta", 30, 55, 80),
        _trap("yüksek", 65, 95, 150, 150),
    ),
)

AGE = Variable(
    name="yaş",
    unit="yıl",
    low=16,
    high=40,
    step=0.1,
    terms=(
        _trap("genç", 16, 16, 21, 25),
        _tri("olgun", 22, 26.5, 31),
        _trap("ileri", 28, 32, 40, 40),
    ),
)

# ------------------------------------------- ara ve son çıktılar (0–100)

_FIVE_LEVELS = ("çok düşük", "düşük", "orta", "yüksek", "çok yüksek")


def _five_level_output(name: str, unit: str, labels: tuple[str, ...] = _FIVE_LEVELS) -> Variable:
    """0–100 evreninde eşit aralıklı beş terimli bir çıktı değişkeni."""
    a, b, c, d, e = labels
    return Variable(
        name=name,
        unit=unit,
        low=0,
        high=100,
        terms=(
            _trap(a, 0, 0, 10, 25),
            _tri(b, 10, 27.5, 45),
            _tri(c, 35, 50, 65),
            _tri(d, 55, 72.5, 90),
            _trap(e, 75, 90, 100, 100),
        ),
    )


SPORTING_VALUE = _five_level_output("sportif değer", "puan (0–100)")
FINANCIAL_FIT = _five_level_output("finansal uygunluk", "puan (0–100)")
SUITABILITY = _five_level_output(
    "transfer uygunluğu",
    "Transfer Uygunluk Puanı (0–100)",
    labels=("uzak dur", "zayıf", "orta", "iyi", "mükemmel"),
)

INPUTS: tuple[Variable, ...] = (PERFORMANCE, CONSISTENCY, COST, AGE)
OUTPUTS: tuple[Variable, ...] = (SPORTING_VALUE, FINANCIAL_FIT, SUITABILITY)
