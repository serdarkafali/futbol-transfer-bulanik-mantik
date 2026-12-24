"""Bütün deneyleri çalıştırır; rapor için grafik ve tablo üretir.

Çalıştırma:  uv run transfer-fuzzy-experiments
Gerekli:     data/processed/transfers.csv  (önce: uv run transfer-fuzzy-build-data)
Çıktılar:    docs/figures/deney_*.png
             docs/deney_sonuclari.md

Deneyler:
    D1  Sıçrama: keskin eşikte puan zıplıyor mu?
    D2  Karar yüzeyleri (3B)
    D3  Ayırt etme çözünürlüğü: kaç farklı puan üretiliyor?
    D4  Ölçüm hatasına dayanıklılık
    D5  Gerçek veriyle doğrulama: sportif değer ↔ yeni kulüpte oynama süresi
    D6  Kısa vadeli parlama işareti işe yarıyor mu?
    D7  Tavsiye ↔ transfer sonrası etiket
    D8  Durulaştırma yöntemleri
    D9  Duyarlılık: bütçe varsayımı ve tavsiye eşikleri
    D10 Vaka incelemeleri
    D11 Ek analiz: 3 yıllık performans (sonuçlar görüldükten sonra tasarlandı)
    D12 Makine öğrenmesi kıyası (tasarım sonuçlardan önce sabitlendi)
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from scipy.stats import fisher_exact, mannwhitneyu, spearmanr

from transfer_fuzzy.data.outcomes import Outcome
from transfer_fuzzy.data.sources import PROCESSED_DIR, PROJECT_ROOT
from transfer_fuzzy.decision import DEFAULT_THRESHOLDS, Thresholds, recommend
from transfer_fuzzy.experiments.baselines import (
    CrispEvaluator,
    weighted_score,
    weighted_sporting_value,
)
from transfer_fuzzy.experiments.metrics import FloatArray, auc_with_interval, largest_jump
from transfer_fuzzy.experiments.ml_baseline import compare_on_target, logistic_weights
from transfer_fuzzy.rules import ALL_RULES
from transfer_fuzzy.system import FuzzyInputs, SubSystem, TransferEvaluator
from transfer_fuzzy.variables import AGE, CONSISTENCY, COST, PERFORMANCE

FIGURE_DIR = PROJECT_ROOT / "docs" / "figures"
RESULTS_FILE = PROJECT_ROOT / "docs" / "deney_sonuclari.md"

# Renkler: doğrulanmış kategorik palet, sabit sıra (dataviz kontrolünden geçti).
# Kontrast uyarısı nedeniyle seriler çizgi stiliyle de ayrılır ve sayılar tabloda da verilir.
FUZZY_COLOUR, CRISP_COLOUR, WEIGHTED_COLOUR = "#257de0", "#f47230", "#00b894"
TEXT, MUTED = "#191919", "#666666"

PLAYED_SHARE = 50.0  # "oynadı": ilk sezon dakikaların en az yarısı
BENCHED_SHARE = 30.0  # "oynamadı": %30'un altı
BUDGET_SHARE_USED = 0.10  # veri setinin kurulduğu varsayım (BuildConfig)

CASES = [
    ("Erling Haaland", "Man City"),
    ("Jadon Sancho", "Man Utd"),
    ("Romelu Lukaku", "Chelsea"),
    ("Romelu Lukaku", "Inter"),
    ("Alireza Jahanbakhsh", "Brighton"),
    ("Leroy Sané", "Bayern Munich"),
]


@dataclass
class Report:
    """Markdown sonuç dosyasını parça parça biriktirir."""

    parts: list[str] = field(default_factory=list)

    def section(self, title: str, text: str = "") -> None:
        self.parts.append(f"\n## {title}\n\n{text}".rstrip() + "\n")

    def table(self, frame: pd.DataFrame) -> None:
        self.parts.append("\n" + _markdown_table(frame) + "\n")

    def figure(self, path: Path, caption: str) -> None:
        self.parts.append(f"\n![{caption}](figures/{path.name})\n\n*{caption}*\n")

    def text(self, text: str) -> None:
        self.parts.append("\n" + text + "\n")

    def write(self, path: Path) -> None:
        header = (
            "# Deney Sonuçları\n\n"
            "Bu dosya `uv run transfer-fuzzy-experiments` komutuyla otomatik üretilir; "
            "elle düzenlemeyin.\n"
        )
        path.write_text(header + "".join(self.parts), encoding="utf-8")


# ----------------------------------------------------------------- yardımcılar


def _markdown_table(frame: pd.DataFrame) -> str:
    columns = [str(c) for c in frame.columns]
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for row in frame.itertuples(index=False):
        lines.append("| " + " | ".join(_cell(value) for value in row) + " |")
    return "\n".join(lines)


def _cell(value: object) -> str:
    if isinstance(value, float):
        return f"{value:.3f}" if abs(value) < 10 else f"{value:.1f}"
    return str(value)


def _inputs(row: pd.Series) -> FuzzyInputs:
    return FuzzyInputs(
        performance=float(row["performance"]),
        consistency=float(row["consistency"]),
        cost=float(row["cost"]),
        age=float(row["age"]),
    )


def _style(ax: Axes) -> None:
    ax.grid(alpha=0.25, linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)


def _save(fig: Figure, name: str) -> Path:
    path = FIGURE_DIR / name
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def score_dataset(data: pd.DataFrame, evaluator: TransferEvaluator) -> pd.DataFrame:
    """Her transfer için bulanık, keskin ve ağırlıklı puanlar."""
    crisp = CrispEvaluator()
    rows = []
    for _, row in data.iterrows():
        inputs = _inputs(row)
        result = evaluator.evaluate(inputs)
        rows.append(
            {
                "fuzzy_sporting": result.sporting_value,
                "fuzzy_financial": result.financial_fit,
                "fuzzy_score": result.score,
                "spike_risk": result.spike_risk,
                "recommendation": result.recommendation.value,
                "crisp_sporting": crisp.sporting_value(inputs),
                "crisp_score": crisp.score(inputs),
                "weighted_sporting": weighted_sporting_value(inputs),
                "weighted_score": weighted_score(inputs),
            }
        )
    return pd.concat([data.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def band(score: float, thresholds: Thresholds = DEFAULT_THRESHOLDS) -> str:
    """Sadece puana göre üç bant (keskin ve bulanığı adil kıyaslamak için)."""
    if score >= thresholds.buy:
        return "al"
    if score >= thresholds.watch:
        return "izle"
    return "uzak dur"


# ---------------------------------------------------------------------- deneyler


def d1_cliffs(evaluator: TransferEvaluator, report: Report) -> None:
    crisp = CrispEvaluator()
    sweeps: list[tuple[str, str, np.ndarray, Callable[[float], FuzzyInputs]]] = [
        (
            "yaş",
            "Yaş (performans 70, istikrar 70, maliyet %50)",
            np.arange(AGE.low, 36.0, 0.05),
            lambda v: FuzzyInputs(performance=70, consistency=70, cost=50, age=v),
        ),
        (
            "performans",
            "Performans (istikrar 70, maliyet %50, yaş 25)",
            np.arange(PERFORMANCE.low, PERFORMANCE.high, 0.25),
            lambda v: FuzzyInputs(performance=v, consistency=70, cost=50, age=25),
        ),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    rows = []
    for ax, (name, label, values, make) in zip(axes, sweeps, strict=True):
        fuzzy = np.array([evaluator.score(make(float(v))) for v in values])
        sharp = np.array([crisp.score(make(float(v))) for v in values])
        weighted = np.array([weighted_score(make(float(v))) for v in values])
        ax.plot(values, fuzzy, color=FUZZY_COLOUR, linewidth=2, label="Bulanık (Mamdani)")
        ax.plot(
            values, sharp, color=CRISP_COLOUR, linewidth=2, linestyle="--", label="Keskin kurallar"
        )
        ax.plot(
            values,
            weighted,
            color=WEIGHTED_COLOUR,
            linewidth=2,
            linestyle=":",
            label="Ağırlıklı ortalama",
        )
        ax.set_xlabel(label, color=TEXT)
        ax.set_ylabel("Transfer Uygunluk Puanı", color=TEXT)
        ax.set_ylim(0, 100)
        _style(ax)
        rows.append(
            {
                "Tarama": name,
                "Adım": float(values[1] - values[0]),
                "Bulanık en büyük sıçrama": largest_jump(fuzzy),
                "Keskin en büyük sıçrama": largest_jump(sharp),
                "Ağırlıklı en büyük sıçrama": largest_jump(weighted),
            }
        )
    axes[0].legend(frameon=False, loc="lower left")
    path = _save(fig, "deney_sicrama.png")

    report.section(
        "D1 – Sıçrama: keskin eşikte puan zıplıyor mu?",
        "Diğer girdiler sabitken tek bir girdi küçük adımlarla taranır. Keskin "
        "kural sistemi aynı kural tablolarını kullanır; tek fark, her değerin tek "
        "bir terime tam atanmasıdır.",
    )
    report.figure(path, "Tek girdi taranırken üç yöntemin puanı")
    report.table(pd.DataFrame(rows))
    report.text(
        "Keskin sistemde puan, terim sınırında bir adımda onlarca puan zıplar: "
        "yaşı bir gün büyük olan oyuncu bambaşka bir kategoriye düşer. Bulanık "
        "sistemde değişim süreklidir."
    )


def d2_surfaces(evaluator: TransferEvaluator, report: Report) -> None:
    # Bakış açısı her yüzeyin "iyi" köşesini görünür kılacak şekilde seçildi; tek bir
    # açıda finansal yüzey (maliyet ekseni ters yönde iyi) düz görünüyordu.
    azimuths = (-130, 40, -130)
    fig = plt.figure(figsize=(14, 4.4))
    for index, (table, azimuth) in enumerate(zip(ALL_RULES, azimuths, strict=True), start=1):
        subsystem = SubSystem(table, evaluator.defuzzify_method)
        x = np.linspace(table.rows.low, table.rows.high, 31)
        y = np.linspace(table.columns.low, table.columns.high, 31)
        grid_x, grid_y = np.meshgrid(x, y)
        z = np.vectorize(lambda a, b, sub=subsystem: sub.compute(float(a), float(b)))(
            grid_x, grid_y
        )
        ax = fig.add_subplot(1, 3, index, projection="3d")
        ax.plot_surface(grid_x, grid_y, z, cmap="Blues", vmin=-30, vmax=100, linewidth=0)
        ax.set_xlabel(table.rows.name, color=TEXT)
        ax.set_ylabel(table.columns.name, color=TEXT)
        ax.set_zlabel(table.output.name, color=TEXT)
        ax.set_zlim(0, 100)
        ax.view_init(elev=28, azim=azimuth)
    path = _save(fig, "deney_yuzeyler.png")
    report.section(
        "D2 – Karar yüzeyleri",
        "Her alt sistemin iki girdisine karşı çıktısı. Yüzeyler basamaksız ve "
        "her iki eksende de beklenen yönde artıyor/azalıyor (monotonluk testlerle de "
        "doğrulanıyor).",
    )
    report.figure(path, "Sportif değer, finansal uygunluk ve son puan yüzeyleri")


def d3_resolution(scored: pd.DataFrame, report: Report) -> None:
    frame = pd.DataFrame(
        {
            "Yöntem": ["Bulanık", "Keskin kurallar", "Ağırlıklı ortalama"],
            "Farklı puan sayısı": [
                scored[c].round(2).nunique()
                for c in ("fuzzy_score", "crisp_score", "weighted_score")
            ],
            "En kalabalık puandaki oyuncu": [
                int(scored[c].round(2).value_counts().iloc[0])
                for c in ("fuzzy_score", "crisp_score", "weighted_score")
            ],
        }
    )
    report.section(
        "D3 – Ayırt etme çözünürlüğü",
        f"{len(scored)} gerçek transfer puanlandı. Kıyaslama ekranının amacı "
        '"hangi oyuncu daha iyi?" sorusunu cevaplamak; çok sayıda oyuncu aynı '
        "puanı alırsa bu soru cevapsız kalır.",
    )
    report.table(frame)
    report.text(
        "**Yorum.** Keskin sistem 562 oyuncuya sadece birkaç farklı puan verebiliyor; "
        "oyuncuların büyük kısmı birbirinden ayırt edilemiyor. Bulanık sistem çok daha "
        'ince ayırıyor, ama o da bazı noktalarda "plato" yapıyor: tek bir kural tam '
        '(derece 1) ateşlendiğinde puan o terimin merkezine oturur (ör. "iyi" → 72,5, '
        '"orta" → 50). Bu, Mamdani sistemlerinin bilinen bir özelliği. Ağırlıklı '
        "ortalama en ince ayrımı yapar ama sıralamayı kriterler arası etkileşim olmadan "
        "üretir: yüksek performans az dakikayı sabit oranda telafi eder."
    )


def d4_noise(data: pd.DataFrame, evaluator: TransferEvaluator, report: Report) -> None:
    rng = np.random.default_rng(7)
    crisp = CrispEvaluator()
    draws = 10
    fuzzy_delta, crisp_delta, fuzzy_band, crisp_band = [], [], [], []
    for _, row in data.iterrows():
        base = _inputs(row)
        fuzzy_base, crisp_base = evaluator.score(base), crisp.score(base)
        for _ in range(draws):
            noisy = FuzzyInputs(
                performance=PERFORMANCE.clip(base.performance + rng.uniform(-3, 3)),
                consistency=CONSISTENCY.clip(base.consistency + rng.uniform(-3, 3)),
                cost=COST.clip(base.cost * rng.uniform(0.95, 1.05)),
                age=AGE.clip(base.age + rng.uniform(-0.5, 0.5)),
            )
            f, c = evaluator.score(noisy), crisp.score(noisy)
            fuzzy_delta.append(abs(f - fuzzy_base))
            crisp_delta.append(abs(c - crisp_base))
            fuzzy_band.append(band(f) != band(fuzzy_base))
            crisp_band.append(band(c) != band(crisp_base))
    fd, cd = np.array(fuzzy_delta), np.array(crisp_delta)
    frame = pd.DataFrame(
        {
            "Ölçü": [
                "Ortalama |Δpuan|",
                "|Δpuan| > 10 olan deneme (%)",
                "Tavsiye bandı değişen deneme (%)",
            ],
            "Bulanık": [fd.mean(), 100 * (fd > 10).mean(), 100 * np.mean(fuzzy_band)],
            "Keskin kurallar": [cd.mean(), 100 * (cd > 10).mean(), 100 * np.mean(crisp_band)],
        }
    )
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.2))
    for ax, (_, row) in zip(axes, frame.iterrows(), strict=True):
        bars = ax.bar(
            ["Bulanık", "Keskin"],
            [row["Bulanık"], row["Keskin kurallar"]],
            color=[FUZZY_COLOUR, CRISP_COLOUR],
            width=0.55,
        )
        ax.bar_label(bars, fmt="%.1f", color=TEXT, padding=2)
        ax.set_title(row["Ölçü"], color=TEXT, fontsize=10)
        _style(ax)
        ax.set_ylim(0, max(row["Bulanık"], row["Keskin kurallar"]) * 1.25)
    path = _save(fig, "deney_gurultu.png")
    report.section(
        "D4 – Ölçüm hatasına dayanıklılık",
        f"Her transferin girdileri {draws} kez küçük bir hatayla bozuldu "
        "(performans ve istikrar ±3 puan, maliyet ±%5, yaş ±0,5 yıl) ve puan "
        "yeniden hesaplandı. Scout verisindeki küçük hatalar kararı değiştirmemeli. "
        "Adil olsun diye iki yöntemde de tavsiye sadece puan bantlarından "
        "(≥70 al, ≥45 izle, altı uzak dur) okundu.",
    )
    report.figure(path, "Küçük girdi hatalarının puana ve tavsiyeye etkisi")
    report.table(frame)


def d5_validation(scored: pd.DataFrame, report: Report) -> pd.DataFrame:
    known = scored[scored["first_season_share"].notna()]
    played = known[known["first_season_share"] >= PLAYED_SHARE]
    benched = known[known["first_season_share"] < BENCHED_SHARE]
    candidates = [
        ("Bulanık sportif değer", "fuzzy_sporting"),
        ("Keskin sportif değer", "crisp_sporting"),
        ("Ağırlıklı sportif değer", "weighted_sporting"),
        ("Sadece performans", "performance"),
        ("Sadece istikrar", "consistency"),
        ("Bulanık son puan", "fuzzy_score"),
        ("Keskin son puan", "crisp_score"),
        ("Ağırlıklı son puan", "weighted_score"),
    ]
    rows = []
    for name, column in candidates:
        result = auc_with_interval(
            played[column].to_numpy(np.float64), benched[column].to_numpy(np.float64)
        )
        rows.append(
            {
                "Ölçü": name,
                "AUC": result.auc,
                "%95 alt": result.low,
                "%95 üst": result.high,
                "p": result.p_value,
            }
        )
    frame = pd.DataFrame(rows)

    fig, ax = plt.subplots(figsize=(8, 4))
    ordered = frame.iloc[::-1]
    errors = [ordered["AUC"] - ordered["%95 alt"], ordered["%95 üst"] - ordered["AUC"]]
    ax.barh(ordered["Ölçü"], ordered["AUC"] - 0.5, left=0.5, color=FUZZY_COLOUR, height=0.55)
    ax.errorbar(ordered["AUC"], ordered["Ölçü"], xerr=errors, fmt="none", ecolor=TEXT, capsize=3)
    ax.axvline(0.5, color=MUTED, linewidth=1)
    ax.text(0.502, len(ordered) - 0.4, "yazı-tura", color=MUTED, fontsize=9)
    ax.set_xlim(0.4, 0.7)
    ax.set_xlabel("AUC (oynadı ↔ oynamadı), %95 güven aralığıyla", color=TEXT)
    _style(ax)
    path = _save(fig, "deney_dogrulama.png")

    cost_corr = spearmanr(known["cost"], known["first_season_share"]).statistic
    report.section(
        "D5 – Gerçek veriyle doğrulama: forma şansı",
        f"Soru: transfer anındaki puan, oyuncunun yeni kulübünde düzenli oynayıp "
        f'oynamadığını ayırabiliyor mu? "Oynadı" = ilk sezon lig dakikalarının '
        f'≥%{PLAYED_SHARE:.0f}\'i ({len(played)} transfer), "oynamadı" = '
        f"<%{BENCHED_SHARE:.0f} ({len(benched)} transfer). AUC 0,5 = ayırt edemiyor.",
    )
    report.figure(path, "Hangi ölçü, yeni kulüpte oynayanı oynamayandan ayırıyor?")
    report.table(frame)
    report.text(
        "**Yorum.** Sportif değer forma şansını anlamlı şekilde ayırıyor (p < 0,01), "
        "ama bulanık, keskin ve ağırlıklı versiyonların güven aralıkları üst üste "
        "biniyor: öngörü gücü çıkarım yönteminden değil, girdilerden (özellikle "
        "istikrardan) geliyor. Son puan ise forma şansını öngörmüyor, çünkü başka "
        "bir şeyi ölçüyor (paranın karşılığı). Pahalı oyuncular daha çok oynuyor "
        f"(maliyet ile ilk sezon oynama oranı arasında Spearman = {cost_corr:.2f}), "
        "sistem ise pahalılığı cezalandırıyor."
    )
    return frame


def d6_spike(scored: pd.DataFrame, report: Report) -> None:
    known = scored[scored["first_season_share"].notna() & (scored["performance"] >= 55)]
    flagged = known[known["spike_risk"] >= DEFAULT_THRESHOLDS.spike_risk]
    others = known[known["spike_risk"] < DEFAULT_THRESHOLDS.spike_risk]
    test = mannwhitneyu(
        flagged["first_season_share"], others["first_season_share"], alternative="less"
    )
    fig, ax = plt.subplots(figsize=(6, 3.6))
    box = ax.boxplot(
        [flagged["first_season_share"], others["first_season_share"]],
        tick_labels=[f"Riskli işaretli\n(n={len(flagged)})", f"İşaretsiz\n(n={len(others)})"],
        widths=0.5,
        patch_artist=True,
        medianprops={"color": TEXT, "linewidth": 2},
    )
    for patch, colour in zip(box["boxes"], [CRISP_COLOUR, FUZZY_COLOUR], strict=True):
        patch.set_facecolor(colour)
        patch.set_alpha(0.6)
    ax.set_ylabel("Yeni kulüpte ilk sezon oynama oranı (%)", color=TEXT)
    _style(ax)
    path = _save(fig, "deney_parlama.png")
    report.section(
        'D6 – "Kısa vadeli parlama" işareti',
        "Sadece performansı iyi olan (≥55) transferler alındı. Risk işareti, iyi "
        "performansın az dakikayla geldiği oyuncuları ayırıyor mu?",
    )
    report.figure(path, "Riskli işaretli iyi oyuncular yeni kulüpte daha az oynuyor mu?")
    report.table(
        pd.DataFrame(
            {
                "Grup": ["Riskli işaretli", "İşaretsiz"],
                "Transfer": [len(flagged), len(others)],
                "Medyan oynama (%)": [
                    flagged["first_season_share"].median(),
                    others["first_season_share"].median(),
                ],
            }
        )
    )
    verdict = (
        "Fark istatistiksel olarak anlamlı."
        if test.pvalue < 0.05
        else "Fark beklenen yönde ama istatistiksel olarak anlamlı değil: işaretli "
        'grup küçük olduğu için bu veriyle kanıtlanamıyor. Raporda "eğilim" '
        'olarak yazılmalı, "kanıtlandı" denmemeli.'
    )
    report.text(
        f"Tek yönlü Mann-Whitney testi (işaretliler daha az oynar): p = {test.pvalue:.3f}. "
        + verdict
    )


def d7_recommendations(scored: pd.DataFrame, report: Report) -> None:
    known = scored[scored["outcome"] != Outcome.NO_DATA.value]
    table = pd.crosstab(known["recommendation"], known["outcome"])
    share = (100 * table.div(table.sum(axis=1), axis=0)).round(1)
    share.insert(0, "Transfer", table.sum(axis=1))
    share = share.reset_index().rename(columns={"recommendation": "Tavsiye"})
    report.section(
        "D7 – Tavsiye ↔ transfer sonrası etiket",
        "Satırlar sistemin transfer anındaki tavsiyesi, sütunlar transferden sonra "
        "olan (yüzde). Etiket tanımı: ADR 0002.",
    )
    report.table(share)
    report.text(
        "**Yorum.** Tavsiyeler ile sonuç etiketi arasında belirgin bir ilişki yok. "
        "Bunun iki nedeni var: (1) etiketin değer bileşeni piyasanın zaten "
        "fiyatladığı bilgiye dayanıyor; yaşa göre düzeltilmiş değer değişimini "
        "hiçbir girdi öngörmüyor (D5'teki son puan satırları). (2) Performans "
        "ölçüsü sadece gol ve asiste dayanıyor. Bu, sistemin kendisinden çok "
        "açık verinin sınırıdır ve Sonuç bölümünde açıkça yazılmalıdır."
    )


def d8_defuzzification(scored: pd.DataFrame, report: Report) -> None:
    known = scored[scored["first_season_share"].notna()]
    played = known["first_season_share"] >= PLAYED_SHARE
    benched = known["first_season_share"] < BENCHED_SHARE
    ages = np.arange(AGE.low, 36.0, 0.05)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    styles = {"centroid": "-", "bisector": "--", "mom": ":"}
    colours = {"centroid": FUZZY_COLOUR, "bisector": CRISP_COLOUR, "mom": WEIGHTED_COLOUR}
    rows = []
    for method in ("centroid", "bisector", "mom"):
        evaluator = TransferEvaluator(defuzzify_method=method)
        started = time.perf_counter()
        sporting = []
        finals = []
        for _, row in known.iterrows():
            result = evaluator.evaluate(_inputs(row), top_rules=0)
            sporting.append(result.sporting_value)
            finals.append(result.score)
        elapsed = (time.perf_counter() - started) / len(known) * 1000
        sporting_arr = np.array(sporting)
        validation = auc_with_interval(
            sporting_arr[played.to_numpy()], sporting_arr[benched.to_numpy()]
        )
        sweep = np.array(
            [
                evaluator.score(FuzzyInputs(performance=70, consistency=70, cost=50, age=float(a)))
                for a in ages
            ]
        )
        ax.plot(
            ages, sweep, color=colours[method], linestyle=styles[method], linewidth=2, label=method
        )
        rows.append(
            {
                "Yöntem": method,
                "Sportif değer AUC": validation.auc,
                "Farklı son puan sayısı": int(pd.Series(finals).round(2).nunique()),
                "Yaş taramasında en büyük sıçrama": largest_jump(sweep),
                "ms / değerlendirme": elapsed,
            }
        )
    ax.set_xlabel("Yaş (performans 70, istikrar 70, maliyet %50)", color=TEXT)
    ax.set_ylabel("Transfer Uygunluk Puanı", color=TEXT)
    ax.set_ylim(0, 100)
    ax.legend(frameon=False)
    _style(ax)
    path = _save(fig, "deney_durulastirma.png")
    report.section(
        "D8 – Durulaştırma yöntemleri",
        "centroid = ağırlık merkezi, bisector = alanı ikiye bölen nokta, "
        "mom = en yüksek üyeliklerin ortalaması (mean of maximum).",
    )
    report.figure(path, "Aynı yaş taraması, üç durulaştırma yöntemi")
    report.table(pd.DataFrame(rows))
    report.text(
        "**Yorum.** mom en hızlısı ama çıktısı basamaklı: sadece en güçlü kurala "
        "bakar, diğer kuralları yok sayar. Bu yüzden keskin sisteme yaklaşır. "
        "centroid bütün ateşlenen kuralları hesaba katar ve en düzgün eğriyi verir; "
        "bu yüzden varsayılan olarak seçildi."
    )


def d9_sensitivity(scored: pd.DataFrame, evaluator: TransferEvaluator, report: Report) -> None:
    order = [
        r
        for r in (
            "Kesinlikle Al",
            "Fırsat Transferi",
            "İzlemeye Devam Et",
            "Riskli – Acele Etme",
            "Uzak Dur",
        )
    ]
    budget_rows = []
    for share in (0.05, 0.10, 0.20):
        recommendations = []
        for _, row in scored.iterrows():
            inputs = _inputs(row)
            adjusted = FuzzyInputs(
                performance=inputs.performance,
                consistency=inputs.consistency,
                cost=inputs.cost * BUDGET_SHARE_USED / share,
                age=inputs.age,
            )
            recommendations.append(evaluator.evaluate(adjusted, top_rules=0).recommendation.value)
        counts = pd.Series(recommendations).value_counts()
        budget_rows.append(
            {"Bütçe = kadro değerinin": f"%{share * 100:.0f}"}
            | {name: int(counts.get(name, 0)) for name in order}
        )
    report.section(
        "D9 – Duyarlılık analizi",
        "**a) Bütçe varsayımı.** Gerçek bütçe verisi olmadığı için bütçe, alıcı "
        "kulübün kadro değerinin bir oranı kabul edildi (varsayılan %10). Oran "
        "değişince tavsiyelerin dağılımı:",
    )
    report.table(pd.DataFrame(budget_rows))

    threshold_rows = []
    base = scored["recommendation"]
    for points in (-5, -2, 2, 5):
        thresholds = DEFAULT_THRESHOLDS.shifted(points)
        changed = [
            recommend(
                score=row["fuzzy_score"],
                sporting_value=row["fuzzy_sporting"],
                financial_fit=row["fuzzy_financial"],
                spike_risk=row["spike_risk"],
                thresholds=thresholds,
            ).value
            != base.iloc[i]
            for i, (_, row) in enumerate(scored.iterrows())
        ]
        threshold_rows.append(
            {
                "Eşik kayması (puan)": f"{points:+d}",
                "Tavsiyesi değişen (%)": 100 * float(np.mean(changed)),
            }
        )
    report.text(
        "**b) Tavsiye eşikleri.** Bütün puan eşikleri (al 70, fırsat 55, izle 45) "
        "aynı miktarda kaydırıldığında tavsiyesi değişen transferlerin oranı:"
    )
    report.table(pd.DataFrame(threshold_rows))
    report.text(
        "**Yorum.** Bütçe varsayımı tavsiyeleri belirgin şekilde etkiliyor: bütçe "
        'küçüldükçe "Kesinlikle Al" azalıyor, "Uzak Dur" artıyor. Bu beklenen bir '
        "davranış (aynı oyuncu fakir kulüp için pahalıdır) ama sonuçların bu varsayıma "
        "bağlı olduğu raporda belirtilmelidir. Eşik duyarlılığı asimetrik: eşikleri "
        '+5 kaydırmak tavsiyelerin yaklaşık dörtte birini değiştiriyor, çünkü "al" '
        "eşiği (70), sık görülen 72,5 platosunun hemen altında (D3). Eşikleri plato "
        "değerlerinin tam ortasına koymak sistemi daha kararlı yapar; bu, gelecek "
        "çalışma olarak not edilebilir."
    )


def d10_cases(scored: pd.DataFrame, evaluator: TransferEvaluator, report: Report) -> None:
    report.section(
        "D10 – Vaka incelemeleri",
        "Bilinen transferler, transfer anındaki verilerle değerlendirildi. "
        '"Neden?" satırı her katmanda en güçlü ateşlenen kuraldır.',
    )
    for player, club in CASES:
        match = scored[(scored["player_name"] == player) & (scored["to_club_name"] == club)]
        if match.empty:
            continue
        row = match.iloc[0]
        result = evaluator.evaluate(_inputs(row))
        reasons = "; ".join(
            result.explanation[table.output.name][0].describe(table)
            for table in ALL_RULES
            if result.explanation[table.output.name]
        )
        share = row["first_season_share"]
        report.text(
            f"**{player} → {club}** ({str(row['transfer_date'])[:10]}, "
            f"{row['transfer_fee'] / 1e6:.0f} M€, {row['age']:.0f} yaş)  \n"
            f"Girdiler: performans {row['performance']:.0f}, istikrar {row['consistency']:.0f}, "
            f"maliyet %{row['cost']:.0f}  \n"
            f"Sistem: puan **{result.score:.0f}** → **{result.recommendation.value}** "
            f"(sportif {result.sporting_value:.0f}, finansal {result.financial_fit:.0f}, "
            f"parlama riski {result.spike_risk:.2f})  \n"
            f"Neden: {reasons}  \n"
            f"Gerçekte: ilk sezon oynama %{share:.0f}, yaşa göre değer oranı "
            f"{row['value_vs_age']:.2f} → **{row['outcome']}**"
        )
    report.text(
        "**Yorum.** Haaland'da sistem doğru. Lukaku–Chelsea ve Jahanbakhsh–Brighton'da "
        "sistem, sportif değer yüksek olmasına rağmen fiyat yüzünden temkinli kaldı ve "
        "iki transfer de başarısız oldu. Sancho'da sistem yanıldı: sportif değer ve "
        "yaş umut vericiydi, ama oyuncu uyum sağlayamadı. Bu, verideki girdilerle "
        'görülemeyen bir şey. Lukaku–Inter\'de sistem "Uzak Dur" dedi ama transfer '
        "başarılı oldu: o yaz Inter için maliyet bütçe varsayımının %150'si "
        "görünüyor, gerçek bütçe ise bilinmiyor (D9). Sané, bütün sezonu sakatlıkla "
        'geçirdiği için performans ve istikrar 0 göründü. Sistem "veri yok" ile '
        '"kötü"yü ayırt edemiyor; sakatlık geçmişi gelecek çalışma için açık bir girdi.'
    )


def d11_three_year_performance(
    scored: pd.DataFrame, evaluator: TransferEvaluator, report: Report
) -> None:
    """Ek analiz (ADR 0005): tek değişiklik performansın 3 yıldan hesaplanması.

    Kurallar sonuç görülmeden önce sabitlendi: tek deneme, başka pencere ya da
    ağırlık denenmez, istikrar/maliyet/yaş/kurallar/eşikler aynı kalır.
    """
    rows = []
    variants = [
        ("1 yıllık performans (sistem)", "performance"),
        ("3 yıllık performans", "performance_3y"),
    ]
    known = scored[scored["first_season_share"].notna()]
    played = known["first_season_share"] >= PLAYED_SHARE
    benched = known["first_season_share"] < BENCHED_SHARE
    decided = scored["outcome"].isin([Outcome.SUCCESS.value, Outcome.FAILURE.value])
    for name, column in variants:
        results = [
            evaluator.evaluate(
                FuzzyInputs(
                    performance=float(row[column]),
                    consistency=float(row["consistency"]),
                    cost=float(row["cost"]),
                    age=float(row["age"]),
                ),
                top_rules=0,
            )
            for _, row in scored.iterrows()
        ]
        sporting = pd.Series([r.sporting_value for r in results], index=scored.index)
        recommendation = pd.Series([r.recommendation.value for r in results], index=scored.index)
        sporting_values = sporting.to_numpy(dtype=np.float64)
        position = {label: i for i, label in enumerate(scored.index)}
        played_rows = [position[label] for label in known.index[played.to_numpy()]]
        benched_rows = [position[label] for label in known.index[benched.to_numpy()]]
        played_values: FloatArray = np.asarray(sporting_values[played_rows], dtype=np.float64)
        benched_values: FloatArray = np.asarray(sporting_values[benched_rows], dtype=np.float64)
        validation = auc_with_interval(played_values, benched_values)
        buy = decided & (recommendation == "Kesinlikle Al")
        rest = decided & (recommendation != "Kesinlikle Al")
        failure = scored["outcome"] == Outcome.FAILURE.value
        table = [
            [int((buy & failure).sum()), int((buy & ~failure).sum())],
            [int((rest & failure).sum()), int((rest & ~failure).sum())],
        ]
        rows.append(
            {
                "Performans girdisi": name,
                "Sportif değer AUC": validation.auc,
                "AUC %95 aralık": f"{validation.low:.3f}–{validation.high:.3f}",
                "Kesinlikle Al sayısı": int((recommendation == "Kesinlikle Al").sum()),
                "Kesinlikle Al başarısızlık (%)": 100 * table[0][0] / max(1, sum(table[0])),
                "Diğerleri başarısızlık (%)": 100 * table[1][0] / max(1, sum(table[1])),
                "Fisher p": float(fisher_exact(table).pvalue),
            }
        )
    report.section(
        "D11 – Ek analiz: 3 yıllık performans",
        "**Bu analiz sonuçlar görüldükten sonra tasarlandı** (ADR 0005). D7'de "
        '"Kesinlikle Al" denen transferlerin daha sık başarısız olduğu görüldü; olası '
        "neden, tek sezonluk performansın oyuncuyu kariyer zirvesinde öne çıkarmasıydı "
        "(ortalamaya dönüş). Deneyden önce sabitlenen kural: yalnızca performans "
        "girdisi transferden önceki 3 yılın toplam (gol + asist) / 90 değerinden "
        "hesaplanır; istikrar, maliyet, yaş, kurallar ve eşikler aynı kalır; tek "
        "deneme yapılır ve sonuç ne olursa olsun raporlanır. Başarısızlık oranları "
        "yalnızca Başarılı ve Başarısız etiketli transferler üzerinden hesaplandı.",
    )
    report.table(pd.DataFrame(rows))


def d12_machine_learning(scored: pd.DataFrame, report: Report) -> None:
    """Makine öğrenmesi kıyası (ADR 0006). Tasarım sonuçlardan önce sabitlendi."""
    fuzzy_columns = (
        ("Bulanık son puan", "fuzzy_score"),
        ("Bulanık sportif değer", "fuzzy_sporting"),
        ("Ağırlıklı son puan", "weighted_score"),
    )
    success = scored["outcome"] == Outcome.SUCCESS.value
    failure = scored["outcome"] == Outcome.FAILURE.value
    share = scored["first_season_share"]
    comparisons = [
        compare_on_target(
            "Hedef 1 – transfer başarılı mı? (Başarılı ↔ Başarısız)",
            scored,
            success,
            failure,
            fuzzy_columns,
        ),
        compare_on_target(
            "Hedef 2 – yeni kulüpte oynadı mı? (≥%50 ↔ <%30 dakika)",
            scored,
            share >= PLAYED_SHARE,
            share < BENCHED_SHARE,
            fuzzy_columns,
        ),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharex=True)
    for ax, comparison in zip(axes, comparisons, strict=True):
        frame = pd.DataFrame(comparison.rows).iloc[::-1]
        ax.barh(frame["Yöntem"], frame["AUC"] - 0.5, left=0.5, color=FUZZY_COLOUR, height=0.55)
        ax.axvline(0.5, color=MUTED, linewidth=1)
        ax.set_title(comparison.title.split(" (")[0], color=TEXT, fontsize=10)
        ax.set_xlim(0.4, 0.75)
        ax.set_xlabel("AUC", color=TEXT)
        _style(ax)
    path = _save(fig, "deney_makine_ogrenmesi.png")

    report.section(
        "D12 – Makine öğrenmesi kıyası",
        "**Tasarım sonuçlardan önce sabitlendi** (ADR 0006). Soru: bulanık sistem yerine "
        "makine öğrenmesi kullansaydık hedefleri daha iyi öngörür müydük? Kurallar: "
        "aynı dört girdi; iki basit model (lojistik regresyon, rastgele orman); "
        "hiperparametre ayarı yok; 5 parçalı, 20 tekrarlı çapraz doğrulama (model her "
        "oyuncuyu hiç görmeden tahmin eder); tek deneme, sonuç ne olursa olsun raporlanır. "
        "Bulanık ve ağırlıklı ölçüler eğitim gerektirmediği için aynı oyuncular üzerinde "
        "doğrudan sınanır. AUC 0,5 = yazı-tura.",
    )
    report.figure(path, "Bulanık ölçüler ve makine öğrenmesi modelleri, iki hedefte")
    for comparison in comparisons:
        report.text(
            f"**{comparison.title}** – {comparison.positives} olumlu, "
            f"{comparison.negatives} olumsuz örnek."
        )
        report.table(pd.DataFrame(comparison.rows))
    labels = success[success | failure].to_numpy().astype(np.float64)
    weights = logistic_weights(scored[success | failure], labels)
    report.text(
        "Lojistik modelin (Hedef 1, tüm veriyle) standartlaştırılmış ağırlıkları; "
        "yalnızca yorum içindir:"
    )
    report.table(weights)


# -------------------------------------------------------------------------- ana


def main() -> None:
    source = PROCESSED_DIR / "transfers.csv"
    if not source.exists():
        raise SystemExit(f"{source} yok. Önce: uv run transfer-fuzzy-build-data")
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    data = pd.read_csv(source)
    evaluator = TransferEvaluator()
    scored = score_dataset(data, evaluator)
    report = Report()
    report.text(
        f"Veri: {len(scored)} transfer (`data/processed/transfers.csv`). "
        "Kıyas yöntemleri: aynı kural tablolarının keskin versiyonu ve önceden "
        "seçilmiş ağırlıklarla ağırlıklı ortalama (`experiments/baselines.py`)."
    )

    steps: list[tuple[str, Callable[[], object]]] = [
        ("D1 sıçrama", lambda: d1_cliffs(evaluator, report)),
        ("D2 yüzeyler", lambda: d2_surfaces(evaluator, report)),
        ("D3 çözünürlük", lambda: d3_resolution(scored, report)),
        ("D4 gürültü", lambda: d4_noise(data, evaluator, report)),
        ("D5 doğrulama", lambda: d5_validation(scored, report)),
        ("D6 parlama", lambda: d6_spike(scored, report)),
        ("D7 tavsiye", lambda: d7_recommendations(scored, report)),
        ("D8 durulaştırma", lambda: d8_defuzzification(scored, report)),
        ("D9 duyarlılık", lambda: d9_sensitivity(scored, evaluator, report)),
        ("D10 vakalar", lambda: d10_cases(scored, evaluator, report)),
        ("D11 3 yıl", lambda: d11_three_year_performance(scored, evaluator, report)),
        ("D12 makine öğr.", lambda: d12_machine_learning(scored, report)),
    ]
    for name, step in steps:
        step_started = time.perf_counter()
        step()
        print(f"  {name:16} {time.perf_counter() - step_started:5.1f} sn")

    report.write(RESULTS_FILE)
    print(f"\nSonuçlar: {RESULTS_FILE}")
    print(f"Grafikler: {FIGURE_DIR}")
    print(f"Toplam: {time.perf_counter() - started:.0f} sn")


if __name__ == "__main__":
    main()
