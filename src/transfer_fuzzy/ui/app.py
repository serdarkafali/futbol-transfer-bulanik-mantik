"""Transfer Karar Destek Sistemi – Streamlit arayüzü.

Çalıştırma:  uv run transfer-fuzzy-ui
             (ya da: uv run streamlit run src/transfer_fuzzy/ui/app.py)

Sayfalar:
    Oyuncu Değerlendir  – scout bilgileri → puan, tavsiye, gerekçe, Mamdani adımları
    Kıyasla             – 2–4 oyuncu yan yana, paranın karşılığı
    Gerçek Transferler  – 562 gerçek transfer: sistemin kararı ve gerçekte olan
    Deney Sonuçları     – Faz 3 raporu ve grafikleri
"""

from __future__ import annotations

import re

import pandas as pd
import streamlit as st

from transfer_fuzzy.data.outcomes import Outcome
from transfer_fuzzy.data.sources import PROCESSED_DIR, PROJECT_ROOT
from transfer_fuzzy.examples import EXAMPLE_CLUB, EXAMPLE_PLAYERS
from transfer_fuzzy.inputs import (
    LEAGUE_COEFFICIENTS,
    ClubContext,
    PlayerProfile,
    to_fuzzy_inputs,
    total_cost_m,
)
from transfer_fuzzy.rules import ALL_RULES
from transfer_fuzzy.system import Evaluation, FuzzyInputs, TransferEvaluator
from transfer_fuzzy.ui.charts import comparison_chart, inference_chart, membership_chart
from transfer_fuzzy.variables import AGE, CONSISTENCY, COST, PERFORMANCE

TRANSFERS_FILE = PROCESSED_DIR / "transfers.csv"
RESULTS_FILE = PROJECT_ROOT / "docs" / "deney_sonuclari.md"

RECOMMENDATION_ICONS = {
    "Kesinlikle Al": "✅",
    "Fırsat Transferi": "💡",
    "İzlemeye Devam Et": "👀",
    "Riskli – Acele Etme": "⚠️",
    "Uzak Dur": "⛔",
}


# ------------------------------------------------------------------ veri ve önbellek


@st.cache_resource
def evaluator() -> TransferEvaluator:
    """Sistem bir kez kurulur, bütün sayfalar paylaşır."""
    return TransferEvaluator()


@st.cache_data
def scored_transfers() -> pd.DataFrame | None:
    """İşlenmiş gerçek transferler + sistemin puanı (dosya yoksa None)."""
    if not TRANSFERS_FILE.exists():
        return None
    data = pd.read_csv(TRANSFERS_FILE, parse_dates=["transfer_date"])
    system = evaluator()
    results = [system.evaluate(row_inputs(row), top_rules=0) for _, row in data.iterrows()]
    data["puan"] = [r.score for r in results]
    data["sportif"] = [r.sporting_value for r in results]
    data["finansal"] = [r.financial_fit for r in results]
    data["parlama_riski"] = [r.spike_risk for r in results]
    data["tavsiye"] = [r.recommendation.value for r in results]
    data["etiket"] = (
        data["player_name"]
        + " → "
        + data["to_club_name"]
        + " ("
        + data["transfer_date"].dt.year.astype(str)
        + ")"
    )
    return data


def row_inputs(row: pd.Series) -> FuzzyInputs:
    return FuzzyInputs(
        performance=float(row["performance"]),
        consistency=float(row["consistency"]),
        cost=float(row["cost"]),
        age=float(row["age"]),
    )


# ------------------------------------------------------------------ ortak parçalar


def show_result(result: Evaluation) -> None:
    """Tavsiye (renkli kutu) ve puanlar (bir sıra metrik)."""
    recommendation = result.recommendation.value
    message = f"{RECOMMENDATION_ICONS.get(recommendation, '')} **Tavsiye: {recommendation}**"
    if recommendation in {"Kesinlikle Al", "Fırsat Transferi"}:
        st.success(message)
    elif recommendation == "İzlemeye Devam Et":
        st.info(message)
    elif recommendation == "Riskli – Acele Etme":
        st.warning(message)
    else:
        st.error(message)
    columns = st.columns(4)
    columns[0].metric("Transfer Uygunluk Puanı", f"{result.score:.0f} / 100")
    columns[1].metric("Sportif değer", f"{result.sporting_value:.0f}")
    columns[2].metric("Finansal uygunluk", f"{result.financial_fit:.0f}")
    columns[3].metric("Parlama riski", f"{result.spike_risk:.2f}")


def show_explanation(result: Evaluation) -> None:
    """Her katmanda en güçlü ateşlenen kurallar."""
    st.subheader("Neden bu karar?")
    for table in ALL_RULES:
        fired = result.explanation[table.output.name]
        if not fired:
            continue
        st.markdown(f"**{table.output.name.capitalize()}**")
        for rule in fired:
            st.markdown(
                f"- EĞER {table.rows.name} **{rule.row_term}** VE {table.columns.name} "
                f"**{rule.column_term}** İSE {table.output.name} **{rule.output_term}** "
                f"— derece {rule.strength:.2f}"
            )


def show_mamdani_steps(inputs: FuzzyInputs, result: Evaluation) -> None:
    """Her alt sistem için: bulanıklaştırma (iki girdi) ve çıktı kümesi."""
    st.subheader("Adım adım Mamdani çıkarımı")
    st.caption(
        "1) Bulanıklaştırma: girilen değer her terime ne derecede ait (noktalar). "
        "2) Kural ateşleme: VE = en küçük derece. 3) Kesme: kuralın çıktı kümesi o "
        "yükseklikte kesilir. 4) Birleştirme: kesilmiş kümelerin en büyüğü (mavi alan). "
        "5) Durulaştırma: alanın ağırlık merkezi (siyah çizgi)."
    )
    sporting, financial, suitability = evaluator().subsystems
    layers = [
        ("Sportif değer", sporting, inputs.performance, inputs.consistency),
        ("Finansal uygunluk", financial, inputs.cost, inputs.age),
        ("Transfer uygunluğu", suitability, result.sporting_value, result.financial_fit),
    ]
    for tab, (title, subsystem, row_value, column_value) in zip(
        st.tabs([layer[0] for layer in layers]), layers, strict=True
    ):
        with tab:
            table = subsystem.table
            left, right = st.columns(2)
            left.altair_chart(membership_chart(table.rows, row_value), width="stretch")
            right.altair_chart(membership_chart(table.columns, column_value), width="stretch")
            inference = subsystem.infer(row_value, column_value)
            st.altair_chart(inference_chart(table.output, inference), width="stretch")
            cuts = {name: round(cut, 2) for name, cut in inference.cuts.items() if cut > 0}
            st.caption(f"{title}: kesme yükseklikleri {cuts} → sonuç {inference.value:.1f}")


# ------------------------------------------------------------------------- sayfalar


def page_evaluate() -> None:
    st.title("Oyuncu Değerlendir")
    st.caption(
        "Scout'un ham bilgileri sistemin dört girdisine çevrilir, 46 kurallı hiyerarşik "
        "Mamdani sistemi Transfer Uygunluk Puanı ve tavsiye üretir."
    )
    mode = st.radio(
        "Girdi biçimi",
        ["Scout bilgileri", "Doğrudan bulanık girdiler"],
        horizontal=True,
    )
    with st.sidebar:
        inputs = scout_form() if mode == "Scout bilgileri" else direct_form()

    result = evaluator().evaluate(inputs)
    st.markdown(
        f"**Sistemin girdileri:** performans {inputs.performance:.1f} · istikrar "
        f"%{inputs.consistency:.1f} · maliyet bütçenin %{inputs.cost:.0f}'i · yaş {inputs.age:.1f}"
    )
    show_result(result)
    if result.spike_risk >= 0.5:
        st.caption(
            "Kısa vadeli parlama: performans iyi ama çok az oynamış. Birkaç maçlık "
            "form sezonun tamamını temsil etmeyebilir."
        )
    show_explanation(result)
    show_mamdani_steps(inputs, result)


def scout_form() -> FuzzyInputs:
    st.header("Scout bilgileri")
    st.caption("Senaryo seçip değerleri değiştirebilirsiniz (senaryolar uydurmadır).")
    names = [player.name for player in EXAMPLE_PLAYERS]
    chosen = st.selectbox("Senaryo", names, index=0)
    base = EXAMPLE_PLAYERS[names.index(chosen)]
    leagues = list(LEAGUE_COEFFICIENTS)
    league = st.selectbox(
        "Lig", leagues, index=leagues.index(base.league) if base.league in leagues else 0
    )
    percentile = st.slider(
        "Performans yüzdeliği (mevkisindekilere göre)", 0, 100, int(base.performance_percentile)
    )
    team_matches = st.number_input("Takımın lig maç sayısı", 1, 60, base.team_matches)
    minutes = st.number_input(
        "Oynadığı dakika", 0, int(team_matches) * 90, min(base.minutes_played, team_matches * 90)
    )
    age = st.slider("Yaş", 16.0, 40.0, float(base.age), 0.5)
    fee = st.number_input("Bonservis (milyon €)", 0.0, 300.0, float(base.transfer_fee_m), 0.5)
    wage = st.number_input("Yıllık maaş (milyon €)", 0.0, 50.0, float(base.annual_wage_m), 0.1)
    years = st.number_input("Sözleşme süresi (yıl)", 1, 7, base.contract_years)
    budget = st.number_input(
        "Kulübün transfer bütçesi (milyon €)", 1.0, 500.0, float(EXAMPLE_CLUB.transfer_budget_m)
    )
    profile = PlayerProfile(
        name=chosen,
        position=base.position,
        league=league,
        age=age,
        performance_percentile=percentile,
        minutes_played=int(minutes),
        team_matches=int(team_matches),
        transfer_fee_m=fee,
        annual_wage_m=wage,
        contract_years=int(years),
    )
    club = ClubContext(transfer_budget_m=budget)
    st.caption(f"Toplam maliyet: {total_cost_m(profile):.1f} M€")
    return to_fuzzy_inputs(profile, club)


def direct_form() -> FuzzyInputs:
    st.header("Bulanık girdiler")
    return FuzzyInputs(
        performance=st.slider("Performans", PERFORMANCE.low, PERFORMANCE.high, 70.0),
        consistency=st.slider("İstikrar (%)", CONSISTENCY.low, CONSISTENCY.high, 70.0),
        cost=st.slider("Maliyet (bütçenin %'si)", COST.low, COST.high, 50.0),
        age=st.slider("Yaş", AGE.low, AGE.high, 25.0, 0.5),
    )


def page_compare() -> None:
    st.title("Oyuncu Kıyasla")
    st.caption(
        '"Hangi oyuncu verdiğimiz paranın karşılığını daha fazla verir?" Puan / milyon €, '
        "harcanan her milyon euro başına alınan uygunluk puanıdır."
    )
    options: dict[str, tuple[FuzzyInputs, float]] = {}
    for player in EXAMPLE_PLAYERS:
        options[player.name] = (to_fuzzy_inputs(player, EXAMPLE_CLUB), total_cost_m(player))
    data = scored_transfers()
    if data is not None:
        for _, row in data.iterrows():
            options[row["etiket"]] = (row_inputs(row), row["transfer_fee"] / 1e6)

    default = [name for name in options if name.startswith("Senaryo")][:3]
    chosen = st.multiselect(
        "Oyuncular (en fazla 4; gerçek transferler için isim yazın)",
        list(options),
        default=default,
        max_selections=4,
    )
    if len(chosen) < 2:
        st.info("Kıyaslamak için en az iki oyuncu seçin.")
        return

    rows = []
    for name in chosen:
        inputs, cost_m = options[name]
        result = evaluator().evaluate(inputs, top_rules=0)
        rows.append(
            {
                "oyuncu": name,
                "puan": result.score,
                "tavsiye": result.recommendation.value,
                "sportif değer": result.sporting_value,
                "finansal uygunluk": result.financial_fit,
                "parlama riski": result.spike_risk,
                "maliyet (M€)": cost_m,
                "puan / M€": result.score / cost_m if cost_m > 0 else float("nan"),
                "performans": inputs.performance,
                "istikrar": inputs.consistency,
                "maliyet (% bütçe)": inputs.cost,
                "yaş": inputs.age,
            }
        )
    frame = pd.DataFrame(rows)
    st.altair_chart(comparison_chart(frame, "puan", "Transfer Uygunluk Puanı"), width="stretch")
    st.altair_chart(
        comparison_chart(frame.dropna(subset=["puan / M€"]), "puan / M€", "Puan / milyon €"),
        width="stretch",
    )
    st.table(frame.set_index("oyuncu").map(format_cell).T)
    best = frame["oyuncu"].iloc[int(frame["puan"].to_numpy().argmax())]
    value = frame.dropna(subset=["puan / M€"])
    if not value.empty:
        cheapest = value["oyuncu"].iloc[int(value["puan / M€"].to_numpy().argmax())]
        st.success(
            f"En yüksek uygunluk: **{best}**. Paranın karşılığını en çok veren: **{cheapest}**."
        )


def format_cell(value: object) -> str:
    """Tablo hücresi metne çevrilir: küçük sayılar 2, diğerleri 1 ondalıkla.

    Aynı sütunda sayı ve metin karışık olunca tablo motoru (Arrow) uyarı veriyordu.
    """
    if isinstance(value, float):
        return f"{value:.2f}" if abs(value) < 1 else f"{value:.1f}"
    return str(value)


def page_transfers() -> None:
    st.title("Gerçek Transferler")
    data = scored_transfers()
    if data is None:
        st.warning(
            "İşlenmiş veri bulunamadı. Önce `uv run transfer-fuzzy-build-data` çalıştırın "
            "(ham veri `data/raw/` klasöründe olmalı)."
        )
        return
    st.caption(
        "2018–2022 arası 1 M€ üstü hücum oyuncusu transferleri. Sistem, transfer "
        'ANINDAKİ bilgilerle puanladı; "sonuç" sütunu transferden sonra olanı gösterir '
        "(ADR 0002)."
    )
    with st.sidebar:
        st.header("Filtreler")
        name = st.text_input("Oyuncu ara")
        years = st.slider("Yıl", 2018, 2022, (2018, 2022))
        groups = st.multiselect(
            "Mevki", sorted(data["position_group"].unique()), placeholder="Hepsi"
        )
        recommendations = st.multiselect("Tavsiye", list(RECOMMENDATION_ICONS), placeholder="Hepsi")
        outcomes = st.multiselect("Sonuç", [o.value for o in Outcome], placeholder="Hepsi")

    view = data[data["transfer_date"].dt.year.between(*years)]
    if name:
        view = view[view["player_name"].str.contains(name, case=False, na=False)]
    if groups:
        view = view[view["position_group"].isin(groups)]
    if recommendations:
        view = view[view["tavsiye"].isin(recommendations)]
    if outcomes:
        view = view[view["outcome"].isin(outcomes)]

    st.markdown(f"**{len(view)}** transfer")
    if not view.empty:
        summary = pd.crosstab(view["tavsiye"], view["outcome"])
        with st.expander("Tavsiye × sonuç tablosu"):
            st.dataframe(summary, width="stretch")
    columns = {
        "transfer_date": "tarih",
        "player_name": "oyuncu",
        "to_club_name": "alan kulüp",
        "puan": "puan",
        "tavsiye": "tavsiye",
        "outcome": "sonuç",
        "first_season_share": "ilk sezon oynama %",
        "fee_m": "bonservis (M€)",
        "age": "yaş",
        "performance": "performans",
        "consistency": "istikrar",
        "cost": "maliyet %",
        "position_group": "mevki",
    }
    view = view.assign(fee_m=view["transfer_fee"] / 1e6)
    st.dataframe(
        view[list(columns)].rename(columns=columns).round(1),
        width="stretch",
        height=620,
        hide_index=True,
        column_config={"tarih": st.column_config.DateColumn(format="YYYY-MM-DD")},
    )


def page_results() -> None:
    st.title("Deney Sonuçları")
    if not RESULTS_FILE.exists():
        st.warning("Sonuç dosyası yok. Önce `uv run transfer-fuzzy-experiments` çalıştırın.")
        return
    text = RESULTS_FILE.read_text(encoding="utf-8")
    # Dosyanın kendi "# Deney Sonuçları" başlığı sayfa başlığıyla aynı; tekrar yazılmasın.
    render_markdown_with_images(re.sub(r"^# .*\n", "", text, count=1))


IMAGE_LINE = re.compile(r"^!\[(?P<caption>[^\]]*)\]\((?P<path>[^)]+)\)\s*$")


def render_markdown_with_images(text: str) -> None:
    """Markdown'ı gösterir; yerel resim satırlarını st.image ile çizer.

    st.markdown yerel dosya yollarındaki resimleri açamaz, bu yüzden resim
    satırları ayrılıp ayrıca gösterilir.
    """
    buffer: list[str] = []
    for line in text.splitlines():
        match = IMAGE_LINE.match(line)
        if match is None:
            buffer.append(line)
            continue
        st.markdown("\n".join(buffer))
        buffer = []
        image = RESULTS_FILE.parent / match["path"]
        if image.exists():
            st.image(str(image))
    st.markdown("\n".join(buffer))


def main() -> None:
    st.set_page_config(page_title="Transfer Karar Destek Sistemi", page_icon="⚽", layout="wide")
    navigation = st.navigation(
        [
            st.Page(page_evaluate, title="Oyuncu Değerlendir", icon="🧮", default=True),
            st.Page(page_compare, title="Kıyasla", icon="⚖️", url_path="kiyasla"),
            st.Page(page_transfers, title="Gerçek Transferler", icon="📋", url_path="transferler"),
            st.Page(page_results, title="Deney Sonuçları", icon="📊", url_path="deneyler"),
        ]
    )
    navigation.run()


if __name__ == "__main__":  # streamlit run, betiği __main__ olarak çalıştırır
    main()
