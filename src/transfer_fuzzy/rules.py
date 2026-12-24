"""Uzman kural tabanı: üç alt sistemin kural tabloları.

Her tablo "satır terimi × sütun terimi → çıktı terimi" biçimindedir.
Tablodaki her hücre bir kuraldır, örneğin:

    EĞER performans "çok iyi" VE istikrar "düşük" İSE sportif değer "orta"

Tablolar sözlük olarak yazıldı ki rapora birebir aktarılabilsin ve
eksik bir hücre testte hemen yakalansın.
"""

from __future__ import annotations

from dataclasses import dataclass

from transfer_fuzzy.variables import (
    AGE,
    CONSISTENCY,
    COST,
    FINANCIAL_FIT,
    PERFORMANCE,
    SPORTING_VALUE,
    SUITABILITY,
    Variable,
)


@dataclass(frozen=True, kw_only=True)
class RuleTable:
    """İki girdili bir alt sistemin tam kural tablosu."""

    rows: Variable
    columns: Variable
    output: Variable
    cells: dict[tuple[str, str], str]
    notes: dict[tuple[str, str], str]

    def __post_init__(self) -> None:
        expected = {(r, c) for r in self.rows.term_names for c in self.columns.term_names}
        missing = expected - self.cells.keys()
        extra = self.cells.keys() - expected
        if missing or extra:
            raise ValueError(f"{self.output.name}: eksik {sorted(missing)}, fazla {sorted(extra)}")
        unknown = set(self.cells.values()) - set(self.output.term_names)
        if unknown:
            raise ValueError(f"{self.output.name}: bilinmeyen çıktı terimi {sorted(unknown)}")

    def __len__(self) -> int:
        return len(self.cells)


def _table(rows: Variable, columns: Variable, grid: list[list[str]]) -> dict[tuple[str, str], str]:
    """Okunaklı bir 2B listeyi (satır, sütun) → terim sözlüğüne çevirir."""
    return {
        (row, column): grid[i][j]
        for i, row in enumerate(rows.term_names)
        for j, column in enumerate(columns.term_names)
    }


# ------------------------------------------------------------------
# 1a) Sportif Değer = f(performans, istikrar)
#
#                 istikrar: düşük       orta          yüksek
SPORTING_RULES = RuleTable(
    rows=PERFORMANCE,
    columns=CONSISTENCY,
    output=SPORTING_VALUE,
    cells=_table(
        PERFORMANCE,
        CONSISTENCY,
        [
            ["çok düşük", "çok düşük", "düşük"],  # performans düşük
            ["düşük", "orta", "orta"],  # performans orta
            ["orta", "yüksek", "yüksek"],  # performans iyi
            ["orta", "yüksek", "çok yüksek"],  # performans çok iyi
        ],
    ),
    notes={
        ("çok iyi", "düşük"): "Kısa vadeli parlama: az oynanmış çok iyi performans "
        "kanıt sayılmaz, değer 'orta' ile sınırlanır.",
        ("düşük", "yüksek"): "Sürekli oynayan ama zayıf oyuncu: istikrar tek başına değer üretmez.",
    },
)

# ------------------------------------------------------------------
# 1b) Finansal Uygunluk = f(maliyet, yaş)
#
#                 yaş:      genç          olgun        ileri
FINANCIAL_RULES = RuleTable(
    rows=COST,
    columns=AGE,
    output=FINANCIAL_FIT,
    cells=_table(
        COST,
        AGE,
        [
            ["çok yüksek", "yüksek", "orta"],  # maliyet düşük
            ["yüksek", "orta", "düşük"],  # maliyet orta
            ["orta", "düşük", "çok düşük"],  # maliyet yüksek
        ],
    ),
    notes={
        ("yüksek", "genç"): "Pahalı ama genç: yeniden satış değeri korunur, risk 'orta'.",
        ("yüksek", "ileri"): "Pahalı ve yaşlı yıldız: değeri düşecek, para geri dönmez.",
    },
)

# ------------------------------------------------------------------
# 2) Transfer Uygunluğu = f(sportif değer, finansal uygunluk)
#
#            finansal: çok düşük   düşük      orta      yüksek      çok yüksek
SUITABILITY_RULES = RuleTable(
    rows=SPORTING_VALUE,
    columns=FINANCIAL_FIT,
    output=SUITABILITY,
    cells=_table(
        SPORTING_VALUE,
        FINANCIAL_FIT,
        [
            ["uzak dur", "uzak dur", "uzak dur", "zayıf", "zayıf"],  # sportif çok düşük
            ["uzak dur", "uzak dur", "zayıf", "zayıf", "orta"],  # sportif düşük
            ["uzak dur", "zayıf", "orta", "orta", "iyi"],  # sportif orta
            ["zayıf", "orta", "iyi", "iyi", "mükemmel"],  # sportif yüksek
            ["zayıf", "orta", "iyi", "mükemmel", "mükemmel"],  # sportif çok yüksek
        ],
    ),
    notes={
        ("çok yüksek", "çok düşük"): "Çok iyi ama karşılanamaz oyuncu: sportif değer "
        "parayı kurtarmaz.",
        ("orta", "çok yüksek"): "Fırsat transferi: ortalamanın üstü oyuncu, çok uygun koşullar.",
    },
)

ALL_RULES: tuple[RuleTable, ...] = (SPORTING_RULES, FINANCIAL_RULES, SUITABILITY_RULES)

# "Kısa vadeli parlama" riskini ölçen kural. Ateşlenme derecesi (0–1),
# ayrı bir risk göstergesi olarak raporlanır.
SHORT_TERM_SPIKE = (("performans", "çok iyi"), ("istikrar", "düşük"))
