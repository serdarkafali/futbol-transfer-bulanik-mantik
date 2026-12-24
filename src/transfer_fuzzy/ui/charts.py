"""Arayüz grafikleri (Altair). Streamlit'e bağlı değil, ayrı test edilebilir.

Renkler: doğrulanmış kategorik palet, sabit sırayla (terim sırası = renk sırası).
Her grafikte fareyle üzerine gelince değerleri gösteren ipucu (tooltip) vardır.
"""

from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd

from transfer_fuzzy.system import Inference
from transfer_fuzzy.variables import Variable

CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
PRIMARY = CATEGORICAL[0]
TEXT = "#191919"
MUTED = "#9c9c9c"


def _term_scale(variable: Variable) -> alt.Scale:
    names = list(variable.term_names)
    return alt.Scale(domain=names, range=CATEGORICAL[: len(names)])


def membership_frame(variable: Variable, points: int = 241) -> pd.DataFrame:
    """Bir değişkenin bütün terimlerinin eğrileri, uzun tablo biçiminde."""
    x = np.linspace(variable.low, variable.high, points)
    return pd.concat(
        [
            pd.DataFrame({"x": x, "terim": term.name, "üyelik": term.membership(x)})
            for term in variable.terms
        ],
        ignore_index=True,
    )


def membership_chart(variable: Variable, value: float) -> alt.LayerChart:
    """Terim eğrileri + girilen değerdeki dikey çizgi + kesişim noktaları.

    Bulanıklaştırma adımını gösterir: değer her terime ne derecede ait?
    """
    clipped = variable.clip(value)
    frame = membership_frame(variable)
    degrees = variable.degrees(clipped)
    hits = pd.DataFrame(
        {"x": clipped, "terim": list(degrees), "üyelik": list(degrees.values())}
    ).query("üyelik > 0")

    color = alt.Color("terim:N", scale=_term_scale(variable), legend=alt.Legend(title=None))
    lines = (
        alt.Chart(frame)
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X("x:Q", title=variable.name),
            y=alt.Y("üyelik:Q", title="üyelik μ", scale=alt.Scale(domain=[0, 1.05])),
            color=color,
            tooltip=[
                alt.Tooltip("terim:N"),
                alt.Tooltip("x:Q", format=".1f"),
                alt.Tooltip("üyelik:Q", format=".2f"),
            ],
        )
    )
    rule = (
        alt.Chart(pd.DataFrame({"x": [clipped]}))
        .mark_rule(color=TEXT, strokeWidth=1.5)
        .encode(x="x:Q")
    )
    dots = (
        alt.Chart(hits)
        .mark_point(filled=True, size=90, stroke="white", strokeWidth=2)
        .encode(
            x="x:Q",
            y="üyelik:Q",
            color=color,
            tooltip=[alt.Tooltip("terim:N"), alt.Tooltip("üyelik:Q", format=".2f")],
        )
    )
    chart: alt.LayerChart = (lines + rule + dots).properties(height=170)
    return chart


def inference_chart(output: Variable, inference: Inference) -> alt.LayerChart:
    """Çıktı tarafı: kesilmiş kümelerin birleşimi (alan) ve durulaştırılmış sonuç (çizgi).

    Kesme, birleştirme ve durulaştırma adımlarını gösterir.
    """
    curves = membership_frame(output)
    aggregated = pd.DataFrame({"x": inference.universe, "üyelik": inference.aggregated})
    color = alt.Color("terim:N", scale=_term_scale(output), legend=alt.Legend(title=None))
    terms = (
        alt.Chart(curves)
        .mark_line(strokeWidth=1, strokeDash=[4, 3], opacity=0.7)
        .encode(
            x=alt.X("x:Q", title=f"{output.name} (0–100)"),
            y=alt.Y("üyelik:Q", title="üyelik μ", scale=alt.Scale(domain=[0, 1.05])),
            color=color,
        )
    )
    area = (
        alt.Chart(aggregated)
        .mark_area(color=PRIMARY, opacity=0.35, line={"color": PRIMARY, "strokeWidth": 2})
        .encode(
            x="x:Q",
            y="üyelik:Q",
            tooltip=[alt.Tooltip("x:Q", format=".1f"), alt.Tooltip("üyelik:Q", format=".2f")],
        )
    )
    result = pd.DataFrame({"x": [inference.value]})
    rule = (
        alt.Chart(result)
        .mark_rule(color=TEXT, strokeWidth=2)
        .encode(x="x:Q", tooltip=[alt.Tooltip("x:Q", title="durulaştırılmış sonuç", format=".1f")])
    )
    chart: alt.LayerChart = (terms + area + rule).properties(height=190)
    return chart


def comparison_chart(frame: pd.DataFrame, value: str, title: str) -> alt.LayerChart:
    """Oyuncu başına tek değer (tek seri, tek renk), değerin kendisi çubuğun ucunda yazılı."""
    base = alt.Chart(frame).encode(
        y=alt.Y("oyuncu:N", title=None, sort="-x", axis=alt.Axis(labelLimit=360)),
        x=alt.X(f"{value}:Q", title=title),
        tooltip=[alt.Tooltip("oyuncu:N"), alt.Tooltip(f"{value}:Q", format=".1f")],
    )
    bars = base.mark_bar(color=PRIMARY, cornerRadiusEnd=4, height=22)
    labels = base.mark_text(align="left", dx=4, color=TEXT).encode(
        text=alt.Text(f"{value}:Q", format=".1f")
    )
    chart: alt.LayerChart = (bars + labels).properties(height=60 * max(1, len(frame)))
    return chart
