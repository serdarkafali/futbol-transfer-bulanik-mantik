"""Makine öğrenmesi kıyasının (D12) kendi doğruluğunu sınar.

Gerçek veriye dokunmaz: bilinen cevaplı yapay veriyle şunları kanıtlar:
- Gerçek sinyal varsa çapraz doğrulama bunu bulur (AUC yüksek).
- Sinyal yoksa (etiketler karıştırılmış) AUC ≈ 0,5 çıkar; yani ölçüm kendi kendine
  iyi sonuç uydurmaz. Bu, aşırı uydurmanın (veriyi ezberlemenin) sızmadığının sınavıdır.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from transfer_fuzzy.experiments.metrics import auc
from transfer_fuzzy.experiments.ml_baseline import (
    FEATURES,
    MODELS,
    compare_on_target,
    cross_validate,
    logistic_weights,
)


def synthetic(n: int = 300, seed: int = 0) -> tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame(rng.normal(size=(n, len(FEATURES))), columns=list(FEATURES))
    labels = (frame["performance"] + 0.5 * rng.normal(size=n) > 0).to_numpy(np.float64)
    return frame, labels


@pytest.mark.parametrize(("name", "factory"), MODELS)
def test_real_signal_is_found(name: str, factory) -> None:  # type: ignore[no-untyped-def]
    frame, labels = synthetic()
    result = cross_validate(factory, frame, labels, repeats=3)
    positive = labels == 1
    assert auc(result.scores[positive], result.scores[~positive]) > 0.8, name


@pytest.mark.parametrize(("name", "factory"), MODELS)
def test_no_signal_gives_chance_level(name: str, factory) -> None:  # type: ignore[no-untyped-def]
    frame, labels = synthetic()
    shuffled = np.random.default_rng(1).permutation(labels)
    result = cross_validate(factory, frame, shuffled, repeats=3)
    positive = shuffled == 1
    assert abs(auc(result.scores[positive], result.scores[~positive]) - 0.5) < 0.1, name


def test_cross_validation_is_reproducible() -> None:
    frame, labels = synthetic(120)
    first = cross_validate(MODELS[0][1], frame, labels, repeats=2)
    second = cross_validate(MODELS[0][1], frame, labels, repeats=2)
    assert np.allclose(first.scores, second.scores)


def test_compare_on_target_row_per_method() -> None:
    frame, labels = synthetic(150)
    frame["fuzzy_score"] = frame["performance"]
    flags = pd.Series(labels == 1, index=frame.index)
    comparison = compare_on_target("t", frame, flags, ~flags, (("Bulanık", "fuzzy_score"),))
    assert [row["Yöntem"] for row in comparison.rows] == ["Bulanık", *[m for m, _ in MODELS]]
    assert comparison.positives + comparison.negatives == 150


def test_logistic_weights_points_the_right_way() -> None:
    frame, labels = synthetic()
    weights = logistic_weights(frame, labels).set_index("Girdi")["Ağırlık"]
    assert weights["performance"] > 1.0
    assert abs(weights["age"]) < weights["performance"]
