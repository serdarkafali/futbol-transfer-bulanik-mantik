"""Arayüz testleri: sayfalar hatasız açılıyor ve doğru sonucu gösteriyor mu?

Streamlit'in AppTest aracı uygulamayı tarayıcı olmadan çalıştırır. Gerçek veri
dosyası bu testlerde gerekmez; veri gerektiren sayfalar dosya yoksa uyarı gösterir.
"""

from __future__ import annotations

import altair as alt
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from transfer_fuzzy.system import TransferEvaluator
from transfer_fuzzy.ui import app
from transfer_fuzzy.ui.charts import (
    comparison_chart,
    inference_chart,
    membership_chart,
    membership_frame,
)
from transfer_fuzzy.variables import AGE, PERFORMANCE

TIMEOUT = 60


def _page(name: str) -> AppTest:
    script = f"from transfer_fuzzy.ui.app import {name}\n{name}()\n"
    return AppTest.from_string(script, default_timeout=TIMEOUT)


def test_evaluate_page_shows_the_first_scenario() -> None:
    page = _page("page_evaluate").run()
    assert not page.exception
    assert page.metric[0].value == "50 / 100"
    assert "Riskli" in page.warning[0].value  # tavsiye kutusu


def test_evaluate_page_direct_inputs() -> None:
    page = _page("page_evaluate").run()
    page.radio[0].set_value("Doğrudan bulanık girdiler").run()
    assert not page.exception
    assert len(page.slider) == 4


def test_compare_page_needs_two_players() -> None:
    page = _page("page_compare").run()
    assert not page.exception
    assert len(page.table) == 1
    page.multiselect[0].set_value([page.multiselect[0].options[0]]).run()
    assert "en az iki" in page.info[0].value


@pytest.mark.parametrize("name", ["page_transfers", "page_results"])
def test_data_pages_open_without_errors(name: str) -> None:
    page = _page(name).run()
    assert not page.exception


def test_membership_chart_marks_the_degrees() -> None:
    chart = membership_chart(AGE, 24)
    assert isinstance(chart, alt.LayerChart)
    frame = membership_frame(PERFORMANCE)
    assert set(frame["terim"]) == set(PERFORMANCE.term_names)


def test_inference_chart_and_comparison_chart_build() -> None:
    sporting, _, _ = TransferEvaluator().subsystems
    inference = sporting.infer(80, 10)
    assert inference.cuts["orta"] > 0
    assert isinstance(inference_chart(sporting.table.output, inference), alt.LayerChart)
    frame = pd.DataFrame({"oyuncu": ["a", "b"], "puan": [50.0, 70.0]})
    assert isinstance(comparison_chart(frame, "puan", "Puan"), alt.LayerChart)


def test_format_cell() -> None:
    assert app.format_cell(0.553) == "0.55"
    assert app.format_cell(89.7847) == "89.8"
    assert app.format_cell("Uzak Dur") == "Uzak Dur"
