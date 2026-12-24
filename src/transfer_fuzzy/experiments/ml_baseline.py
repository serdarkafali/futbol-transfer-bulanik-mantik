"""Makine öğrenmesi kıyası (D12).

Soru: "Bulanık sistem yerine makine öğrenmesi kullansaydık daha iyi mi olurdu?"

Adil kıyas için kurallar (sonuç görülmeden önce sabitlendi):
    * Girdiler bulanık sistemin girdileriyle aynı: performans, istikrar, maliyet, yaş.
    * İki basit model, ayarsız: lojistik regresyon ve rastgele orman.
      Hiperparametre aranmaz (arama, küçük veride aşırı uydurmaya yol açar).
    * Değerlendirme çapraz doğrulama: model hiç görmediği oyuncular üzerinde sınanır.
      5 parçalı, 20 tekrar; tekrarlar arası ortalama tahmin kullanılır.
    * Tek deneme: sonuç ne olursa olsun raporlanır.

Çapraz doğrulama (cross-validation): veri 5 parçaya bölünür; model 4 parçayla
eğitilip kalan 1 parçada sınanır, bu 5 kez tekrarlanır. Böylece her oyuncunun
tahmini, o oyuncuyu hiç görmemiş bir modelden gelir.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.base import ClassifierMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from transfer_fuzzy.experiments.metrics import AucResult, FloatArray, auc, auc_with_interval

FEATURES = ("performance", "consistency", "cost", "age")
FOLDS = 5
REPEATS = 20
SEED = 42

ModelFactory = Callable[[], ClassifierMixin]


def logistic_model() -> ClassifierMixin:
    """Doğrusal model: girdiler standartlaştırılır, her girdiye bir ağırlık öğrenilir."""
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))


def forest_model() -> ClassifierMixin:
    """300 karar ağacının oyu; her yaprakta en az 5 örnek (aşırı uydurmayı sınırlar)."""
    return RandomForestClassifier(n_estimators=300, min_samples_leaf=5, random_state=SEED)


MODELS: tuple[tuple[str, ModelFactory], ...] = (
    ("Lojistik regresyon", logistic_model),
    ("Rastgele orman", forest_model),
)


@dataclass(frozen=True, kw_only=True)
class CrossValidated:
    """Çapraz doğrulama çıktısı."""

    scores: FloatArray  # her oyuncu için tekrarlar arası ortalama tahmin
    repeat_aucs: FloatArray  # her tekrarın kendi AUC'si (bölme şansının etkisini gösterir)


def cross_validate(
    model_factory: ModelFactory,
    features: pd.DataFrame,
    labels: FloatArray,
    *,
    folds: int = FOLDS,
    repeats: int = REPEATS,
    seed: int = SEED,
) -> CrossValidated:
    """Her oyuncu için, onu görmeden eğitilmiş modellerin ortalama olasılık tahmini."""
    x = features.to_numpy(np.float64)
    splitter = RepeatedStratifiedKFold(n_splits=folds, n_repeats=repeats, random_state=seed)
    total = np.zeros(len(labels))
    per_repeat = np.zeros((repeats, len(labels)))
    for index, (train, test) in enumerate(splitter.split(x, labels)):
        model = model_factory()
        model.fit(x[train], labels[train])
        probability = model.predict_proba(x[test])[:, 1]
        per_repeat[index // folds, test] = probability
        total[test] += probability
    repeat_aucs = np.array(
        [auc(row[labels == 1], row[labels == 0]) for row in per_repeat], dtype=np.float64
    )
    return CrossValidated(scores=total / repeats, repeat_aucs=repeat_aucs)


@dataclass(frozen=True, kw_only=True)
class Comparison:
    """Bir hedef (etiket) için tüm yöntemlerin AUC'leri."""

    title: str
    positives: int
    negatives: int
    rows: list[dict[str, object]]


def _interval(positive: FloatArray, negative: FloatArray) -> AucResult:
    return auc_with_interval(positive, negative)


def compare_on_target(
    title: str,
    data: pd.DataFrame,
    positive_mask: pd.Series,
    negative_mask: pd.Series,
    fuzzy_columns: tuple[tuple[str, str], ...],
) -> Comparison:
    """Bulanık ölçüler ve makine öğrenmesi modellerini aynı oyuncularda kıyaslar."""
    subset = data[positive_mask | negative_mask]
    labels = positive_mask[subset.index].to_numpy(np.float64)
    positive_flag = labels == 1
    rows: list[dict[str, object]] = []

    for name, column in fuzzy_columns:
        values = subset[column].to_numpy(np.float64)
        result = _interval(values[positive_flag], values[~positive_flag])
        rows.append(_row(name, "kurallar (eğitimsiz)", result, None))

    features = subset[list(FEATURES)]
    for name, factory in MODELS:
        outcome = cross_validate(factory, features, labels)
        result = _interval(outcome.scores[positive_flag], outcome.scores[~positive_flag])
        rows.append(_row(name, "çapraz doğrulama", result, outcome.repeat_aucs))

    return Comparison(
        title=title,
        positives=int(positive_flag.sum()),
        negatives=int((~positive_flag).sum()),
        rows=rows,
    )


def _row(
    name: str, kind: str, result: AucResult, repeat_aucs: FloatArray | None
) -> dict[str, object]:
    spread = "–" if repeat_aucs is None else f"{repeat_aucs.min():.3f}–{repeat_aucs.max():.3f}"
    return {
        "Yöntem": name,
        "Nasıl sınandı": kind,
        "AUC": result.auc,
        "%95 aralık": f"{result.low:.3f}–{result.high:.3f}",
        "p": result.p_value,
        "Bölmeye göre AUC aralığı": spread,
    }


def logistic_weights(data: pd.DataFrame, labels: FloatArray) -> pd.DataFrame:
    """Tüm veriyle eğitilmiş lojistik modelin standartlaştırılmış ağırlıkları.

    Yalnızca yorum içindir (hangi girdi hangi yöne çekiyor); başarı ölçüsü değildir.
    """
    model = logistic_model()
    model.fit(data[list(FEATURES)].to_numpy(np.float64), labels)
    coefficients = model[-1].coef_[0]
    return pd.DataFrame({"Girdi": list(FEATURES), "Ağırlık": coefficients})
