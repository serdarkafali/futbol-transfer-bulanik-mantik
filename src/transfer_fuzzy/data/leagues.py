"""Lig gücü katsayıları: veriden türetilir, elle uydurulmaz.

Ölçü: ligde sahaya çıkan oyuncuların, oynadıkları dakikayla ağırlıklandırılmış
ortalama piyasa değeri. Sadece "oynayan" oyuncular sayılır; kadroda bekleyen
gençler ve yedekler ölçüyü bozmasın diye. (Basit medyan değer denendi ve
Meksika ligini İtalya'nın önüne koydu, bu yüzden bırakıldı.)

Değer → katsayı dönüşümü logaritmiktir: 24 M€ ile 12 M€ arasındaki fark,
2 M€ ile 1 M€ arasındaki farkla aynı oranda sayılır. En güçlü lig 1,00,
en zayıf lig MIN_COEFFICIENT alır.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date

import duckdb

MIN_COEFFICIENT = 0.70

LEAGUE_NAMES: dict[str, str] = {
    "GB1": "Premier League",
    "ES1": "La Liga",
    "L1": "Bundesliga",
    "IT1": "Serie A",
    "FR1": "Ligue 1",
    "PO1": "Liga Portugal",
    "NL1": "Eredivisie",
    "RU1": "Rusya Premier Ligi",
    "BE1": "Belçika Pro Lig",
    "TR1": "Süper Lig",
    "UKR1": "Ukrayna Premier Ligi",
    "SC1": "İskoçya Premiership",
    "GR1": "Yunanistan Süper Ligi",
    "DK1": "Danimarka Superliga",
}


def league_strength(con: duckdb.DuckDBPyConnection, start: date, end: date) -> dict[str, float]:
    """Her lig için dakika ağırlıklı ortalama piyasa değeri (€).

    Her maç kaydı, oyuncunun o tarihteki son piyasa değeriyle eşleştirilir
    (ASOF JOIN: "bu tarihten önceki en yakın kayıt").
    """
    rows = con.execute(
        """
        WITH a AS (
            SELECT player_id, date, competition_id, minutes_played
            FROM appearances
            WHERE competition_id IN (SELECT competition_id FROM leagues)
              AND date BETWEEN ? AND ? AND minutes_played > 0
        )
        SELECT a.competition_id,
               sum(v.market_value_in_eur * a.minutes_played) / sum(a.minutes_played)
        FROM a ASOF JOIN player_valuations v
          ON a.player_id = v.player_id AND a.date >= v.date
        GROUP BY 1
        """,
        [start, end],
    ).fetchall()
    return {str(league): float(value) for league, value in rows if value}


def coefficients(strength: Mapping[str, float]) -> dict[str, float]:
    """Lig değerlerini MIN_COEFFICIENT–1,00 arasına logaritmik olarak yerleştirir."""
    if not strength:
        raise ValueError("lig verisi boş")
    if any(value <= 0 for value in strength.values()):
        raise ValueError("lig değerleri pozitif olmalı")
    top = math.log(max(strength.values()))
    bottom = math.log(min(strength.values()))
    if top == bottom:
        return dict.fromkeys(strength, 1.0)
    span = 1.0 - MIN_COEFFICIENT
    return {
        league: round(MIN_COEFFICIENT + span * (math.log(value) - bottom) / (top - bottom), 3)
        for league, value in strength.items()
    }
