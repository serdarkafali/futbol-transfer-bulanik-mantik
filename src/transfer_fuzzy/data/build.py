"""Komut: ham veriden deney veri setini üretir.

Çalıştırma:  uv run transfer-fuzzy-build-data
Çıktılar:    data/processed/transfers.csv
             data/processed/league_coefficients.csv
"""

from __future__ import annotations

import time

import pandas as pd

from transfer_fuzzy.data.leagues import LEAGUE_NAMES, coefficients, league_strength
from transfer_fuzzy.data.sources import PROCESSED_DIR, RAW_DIR, connect
from transfer_fuzzy.data.transfers import BuildConfig, build


def main() -> None:
    config = BuildConfig()
    started = time.perf_counter()
    print(f"Ham veri okunuyor: {RAW_DIR}")
    con = connect(RAW_DIR)
    print(f"  yüklendi ({time.perf_counter() - started:.0f} sn)")

    data = build(con, config)
    strength = league_strength(con, config.strength_start, config.strength_end)
    league_table = pd.DataFrame(
        {
            "league_id": list(strength),
            "league": [LEAGUE_NAMES.get(league, league) for league in strength],
            "weighted_market_value_eur": list(strength.values()),
            "coefficient": list(coefficients(strength).values()),
        }
    ).sort_values("coefficient", ascending=False)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    data.to_csv(PROCESSED_DIR / "transfers.csv", index=False)
    league_table.to_csv(PROCESSED_DIR / "league_coefficients.csv", index=False)

    print(f"\n{len(data)} transfer yazıldı → {PROCESSED_DIR / 'transfers.csv'}")
    print(f"Süre: {time.perf_counter() - started:.0f} sn\n")
    print(summary(data))


def summary(data: pd.DataFrame) -> str:
    """Rapor için kısa veri özeti."""
    lines = ["Mevki grupları:", data["position_group"].value_counts().to_string(), ""]
    lines += ["Sonuç etiketleri:", data["outcome"].value_counts().to_string(), ""]
    inputs = data[["performance", "consistency", "cost", "age"]].describe().round(1)
    lines += ["Girdi dağılımları:", inputs.to_string()]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
