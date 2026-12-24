"""Transfer veri setini kurar: her satır bir transfer, transfer anındaki
dört bulanık girdi ve transferden sonra ne olduğu.

Zaman pencereleri (d = transfer tarihi):

    [d-365, d)      transfer ÖNCESİ: satıcı kulüpteki lig maçları → performans, istikrar
    [d, d+365)      1. sezon: alıcı kulüpte dakika oranı → sonuç etiketi
    d+730           2 yıl sonraki piyasa değeri → sonuç etiketi
    [d+365, d+1460] başka kulüpteyken ulaştığı en yüksek değer → "uyumsuz ama iyi"

Sisteme sadece ilk pencere girer. Diğerleri yalnızca doğrulama içindir.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import duckdb
import numpy as np
import pandas as pd

from transfer_fuzzy.data.leagues import coefficients, league_strength
from transfer_fuzzy.data.outcomes import expected_value_ratio, label_outcome

MINUTES_PER_MATCH = 90

# Transfermarkt alt mevkileri → karşılaştırma grubu. Performans yüzdeliği
# her oyuncu kendi grubundaki oyunculara göre hesaplanır.
POSITION_GROUPS: dict[str, str] = {
    "Centre-Forward": "Forvet",
    "Second Striker": "Forvet",
    "Left Winger": "Kanat",
    "Right Winger": "Kanat",
    "Attacking Midfield": "Ofansif orta saha",
}


@dataclass(frozen=True, kw_only=True)
class BuildConfig:
    """Veri setinin bütün ayarları tek yerde (rapora da buradan yazılır)."""

    first_transfer: date = date(2018, 6, 1)
    # Son transfer: 4 yıllık sonuç penceresinin veri setinin bitişine (2026-06)
    # sığması için 2022 yazı.
    last_transfer: date = date(2022, 9, 30)
    min_fee_eur: float = 1_000_000
    # Bu kadar gün içinde alıcı kulüpten yeniden ayrılan oyuncu "aradan geçmiş" sayılır.
    pass_through_days: int = 60
    # Bütçe verisi yok. Varsayım: bir transfer için ayrılabilecek para,
    # alıcı kulübün kadro değerinin bu oranı kadardır.
    budget_share: float = 0.10
    # Yüzdelik için referans: bu tarihler arasındaki lig sezonları.
    reference_start: date = date(2017, 7, 1)
    reference_end: date = date(2022, 6, 30)
    reference_min_minutes: int = 900  # en az 10 tam maç oynamış oyuncular
    # Lig gücü ölçüm dönemi.
    strength_start: date = date(2018, 7, 1)
    strength_end: date = date(2024, 6, 30)


def build(con: duckdb.DuckDBPyConnection, config: BuildConfig) -> pd.DataFrame:
    """Bütün adımları sırayla çalıştırır ve işlenmiş veri setini döndürür."""
    _create_candidates(con, config)
    pre = _before_transfer(con)
    long_run = _three_years(con)
    first = _first_season(con)
    values = _valuations(con)
    squads = _buyer_squad_values(con)
    candidates = con.execute("SELECT * FROM candidates").df()

    data = (
        candidates.merge(pre.add_prefix("pre_"), left_on="transfer_id", right_on="pre_transfer_id")
        .merge(
            first.add_prefix("first_"),
            left_on="transfer_id",
            right_on="first_transfer_id",
            how="left",
        )
        .merge(values, on="transfer_id", how="left")
        .merge(squads, on="transfer_id", how="left")
        .merge(
            long_run.add_prefix("y3_"), left_on="transfer_id", right_on="y3_transfer_id", how="left"
        )
        .drop(columns=["pre_transfer_id", "first_transfer_id", "y3_transfer_id"])
    )
    # Alıcı kulüp kapsanan liglerden birinde olmalı: yoksa ne ilk sezon dakikası
    # ne de güvenilir bir kadro değeri hesaplanabiliyor.
    data = data[(data["pre_minutes"] > 0) & data["first_team_games"].notna()].copy()

    strength = league_strength(con, config.strength_start, config.strength_end)
    league_coefficient = coefficients(strength)
    reference = reference_rates(con, config)

    data["position_group"] = data["sub_position"].map(POSITION_GROUPS)
    data["pre_rate_per90"] = (
        (data["pre_goals"] + data["pre_assists"]) * MINUTES_PER_MATCH / data["pre_minutes"]
    )
    data["performance_percentile"] = [
        percentile(rate, reference[group])
        for rate, group in zip(data["pre_rate_per90"], data["position_group"], strict=True)
    ]
    data["league_coefficient"] = data["pre_league"].map(league_coefficient)
    data = data[data["league_coefficient"].notna()].copy()

    # Ek analiz (ADR 0005): 3 yıllık performans. Sisteme girmez; deneyde ayrıca kıyaslanır.
    data["y3_rate_per90"] = (
        (data["y3_goals"] + data["y3_assists"]) * MINUTES_PER_MATCH / data["y3_minutes"]
    )
    data["performance_percentile_3y"] = [
        percentile(rate, reference[group])
        for rate, group in zip(data["y3_rate_per90"], data["position_group"], strict=True)
    ]
    y3_coefficient = data["y3_league"].map(league_coefficient).fillna(data["league_coefficient"])
    data["performance_3y"] = data["performance_percentile_3y"] * y3_coefficient

    # Sistemin dört girdisi
    data["performance"] = data["performance_percentile"] * data["league_coefficient"]
    data["consistency"] = minutes_share(data["pre_minutes"], data["pre_team_games"])
    data["budget_eur"] = config.budget_share * data["buyer_squad_value"]
    data["cost"] = 100 * data["transfer_fee"] / data["budget_eur"]
    # age zaten candidates içinde

    # Doğrulama sütunları
    data["first_season_share"] = minutes_share(
        data["first_minutes"], data["first_team_games"]
    ).where(data["first_any_appearances"] > 0)  # hiç kayıt yoksa: veri boşluğu, 0 değil
    known_value = data["value_at_transfer"].where(data["value_at_transfer"] > 0)
    data["value_ratio"] = data["value_after_two_years"] / known_value
    expected = expected_value_ratio(data["age"], data["value_ratio"])
    data["value_vs_age"] = data["value_ratio"] / expected
    data["peak_elsewhere_vs_age"] = data["peak_value_elsewhere"] / known_value / expected
    data["outcome"] = [
        label_outcome(
            first_season_share=_none_if_nan(share),
            value_vs_age=_none_if_nan(value),
            peak_elsewhere_vs_age=_none_if_nan(peak),
        ).value
        for share, value, peak in zip(
            data["first_season_share"],
            data["value_vs_age"],
            data["peak_elsewhere_vs_age"],
            strict=True,
        )
    ]
    data = data[data["cost"].notna() & np.isfinite(data["cost"])]
    result: pd.DataFrame = data[OUTPUT_COLUMNS]
    return result.sort_values("transfer_date").reset_index(drop=True)


OUTPUT_COLUMNS = [
    "transfer_id",
    "transfer_date",
    "player_id",
    "player_name",
    "sub_position",
    "position_group",
    "age",
    "from_club_name",
    "to_club_name",
    "pre_league",
    "league_coefficient",
    "transfer_fee",
    "value_at_transfer",
    "buyer_squad_value",
    "budget_eur",
    "pre_minutes",
    "pre_team_games",
    "pre_goals",
    "pre_assists",
    "pre_rate_per90",
    "performance_percentile",
    "y3_minutes",
    "y3_rate_per90",
    "performance_3y",
    # --- sistemin girdileri
    "performance",
    "consistency",
    "cost",
    # --- doğrulama
    "first_league",
    "first_minutes",
    "first_team_games",
    "first_any_appearances",
    "first_season_share",
    "value_after_two_years",
    "value_ratio",
    "value_vs_age",
    "peak_value_elsewhere",
    "peak_elsewhere_vs_age",
    "outcome",
]


# ------------------------------------------------------------ saf yardımcılar


def percentile(value: float, reference: np.ndarray) -> float:
    """value, sıralı referans dizisinin yüzde kaçından büyük ya da ona eşit? (0–100)"""
    if len(reference) == 0:
        raise ValueError("referans grubu boş")
    return float(100.0 * np.searchsorted(reference, value, side="right") / len(reference))


def minutes_share(minutes: pd.Series, team_games: pd.Series) -> pd.Series:
    """Oynanan dakikanın mümkün dakikaya oranı (%), 100 ile sınırlı."""
    possible = team_games * MINUTES_PER_MATCH
    share = (100 * minutes / possible.where(possible > 0)).clip(upper=100)
    return share


def _none_if_nan(value: float) -> float | None:
    """pandas'ın NaN'ını Python'un None'ına çevirir (label_outcome None bekler)."""
    return None if pd.isna(value) else float(value)


# --------------------------------------------------------------- SQL adımları


def _create_candidates(con: duckdb.DuckDBPyConnection, config: BuildConfig) -> None:
    """Aday transferler: tarih aralığında, bonservisli, hücum oyuncusu."""
    con.execute(
        f"""
        CREATE OR REPLACE TABLE candidates AS
        SELECT row_number() OVER (ORDER BY tr.transfer_date, tr.player_id) AS transfer_id,
               tr.player_id, tr.player_name, tr.transfer_date,
               tr.from_club_id, tr.from_club_name, tr.to_club_id, tr.to_club_name,
               tr.transfer_fee,
               tr.market_value_in_eur AS value_at_transfer,
               p.sub_position,
               date_diff('day', p.date_of_birth::DATE, tr.transfer_date) / 365.25 AS age
        FROM (
            -- Aynı oyuncu + aynı gün için birden fazla kayıt varsa en yüksek bonservisi tut.
            SELECT * FROM transfers
            QUALIFY row_number() OVER (
                PARTITION BY player_id, transfer_date ORDER BY transfer_fee DESC) = 1
        ) tr
        JOIN players p USING (player_id)
        WHERE tr.transfer_fee >= ?
          AND tr.transfer_date BETWEEN ? AND ?
          AND p.date_of_birth IS NOT NULL
          AND p.sub_position IN ({", ".join("?" for _ in POSITION_GROUPS)})
        """,
        [config.min_fee_eur, config.first_transfer, config.last_transfer, *POSITION_GROUPS],
    )
    # 1) Aradan geçen transferler: oyuncu alıcı kulüpten kısa sürede yeniden
    #    ayrıldıysa (ör. opsiyon kullanılıp aynı gün başka kulübe satış), o
    #    kulüpte "oynamadı" sonucu yanıltıcı olur.
    con.execute(
        """
        DELETE FROM candidates c WHERE EXISTS (
            SELECT 1 FROM transfers t
            WHERE t.player_id = c.player_id AND t.from_club_id = c.to_club_id
              AND t.transfer_date >= c.transfer_date
              AND t.transfer_date < c.transfer_date + to_days(?)
        )
        """,
        [config.pass_through_days],
    )
    # 2) Transferden önceki yıl, o yıl kapsanan bir ligde OYNAMAYAN bir kulüpte
    #    geçtiyse (ör. alt ligde kiralık), performans ve istikrar eksik veriden
    #    hesaplanır. Kulübün o yılki ligine bakılır: Sheffield United 2019–21'de
    #    Premier League'deydi, 2021-22'de değildi.
    con.execute(
        f"""
        DELETE FROM candidates c WHERE EXISTS (
            SELECT 1 FROM transfers t
            WHERE t.player_id = c.player_id
              AND t.transfer_date >= c.transfer_date - to_days(365)
              AND t.transfer_date < c.transfer_date
              AND (NOT {_plays_covered_league("t.to_club_id")}
                   OR NOT {_plays_covered_league("t.from_club_id")})
        )
        """
    )


def _plays_covered_league(club: str) -> str:
    """SQL koşulu: kulüp, transferden önceki 365 günde kapsanan bir ligde maç oynadı."""
    return f"""EXISTS (
        SELECT 1 FROM games g
        WHERE g.competition_id IN (SELECT competition_id FROM leagues)
          AND (g.home_club_id = {club} OR g.away_club_id = {club})
          AND {_window("g", -365, 0)})"""


def _before_transfer(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Transferden önceki 365 günde oyuncunun lig dakikası, golü, asisti.

    Satıcı kulübe değil oyuncunun gerçekten oynadığı kulüplere bakılır:
    kiralıkta başka kulüpte oynayan bir oyuncu (ör. 2017-18'de PSG'de kiralık
    oynayıp 2018'de Monaco'dan satın alınan oyuncu) yoksa "hiç oynamamış" görünür.
    İstikrar için takım maç sayısı, en çok dakika aldığı kulübün lig maçlarıdır.
    """
    return con.execute(
        f"""
        WITH per_club AS (
            SELECT c.transfer_id, a.player_club_id AS club_id, a.competition_id AS league,
                   sum(a.minutes_played) AS minutes, sum(a.goals) AS goals,
                   sum(a.assists) AS assists
            FROM candidates c
            JOIN appearances a ON a.player_id = c.player_id
             AND a.competition_id IN (SELECT competition_id FROM leagues)
             AND {_window("a", -365, 0)}
            GROUP BY 1, 2, 3
        ),
        main AS (
            SELECT transfer_id,
                   arg_max(club_id, minutes) AS club_id,
                   arg_max(league, minutes) AS league,
                   sum(minutes) AS minutes, sum(goals) AS goals, sum(assists) AS assists
            FROM per_club GROUP BY 1
        )
        SELECT main.transfer_id, main.league, main.minutes, main.goals, main.assists,
               count(g.game_id) AS team_games
        FROM main
        JOIN candidates c USING (transfer_id)
        JOIN games g ON g.competition_id = main.league
         AND (g.home_club_id = main.club_id OR g.away_club_id = main.club_id)
         AND {_window("g", -365, 0)}
        GROUP BY ALL
        """
    ).df()


def _three_years(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Transferden önceki 3 yılda (1095 gün) oyuncunun toplam lig dakikası, golü, asisti.

    Ek analiz için (ADR 0005): tek sezonluk performans, oyuncuyu kariyerinin
    zirvesindeyken öne çıkarıyordu (ortalamaya dönüş). 3 yılın toplamından
    hesaplanan oran daha kararlıdır. Lig, en çok dakika alınan lig olarak seçilir.
    """
    return con.execute(
        f"""
        WITH per_league AS (
            SELECT c.transfer_id, a.competition_id AS league,
                   sum(a.minutes_played) AS minutes, sum(a.goals) AS goals,
                   sum(a.assists) AS assists
            FROM candidates c
            JOIN appearances a ON a.player_id = c.player_id
             AND a.competition_id IN (SELECT competition_id FROM leagues)
             AND {_window("a", -1095, 0)}
            GROUP BY 1, 2
        )
        SELECT transfer_id, arg_max(league, minutes) AS league,
               sum(minutes) AS minutes, sum(goals) AS goals, sum(assists) AS assists
        FROM per_league GROUP BY 1
        HAVING sum(minutes) > 0
        """
    ).df()


def _first_season(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Transferden sonraki 365 günde alıcı kulübün lig maçları ve oyuncunun dakikası.

    Takım maçlarından başlanır (LEFT JOIN): yedek kulübesinde bekleyen oyuncu
    0 dakikayla görünür, satır kaybolmaz. any_appearances, oyuncunun o yıl
    herhangi bir turnuvada kaydı olup olmadığını sayar; hiç yoksa bu bir veri
    boşluğudur (bazı oyuncu-sezonlar veri setinde eksik).
    """
    return con.execute(
        f"""
        WITH team AS (
            SELECT c.transfer_id, mode(g.competition_id) AS league, count(*) AS team_games
            FROM candidates c
            JOIN games g ON (g.home_club_id = c.to_club_id OR g.away_club_id = c.to_club_id)
             AND g.competition_id IN (SELECT competition_id FROM leagues)
             AND {_window("g", 0, 365)}
            GROUP BY 1
        ),
        player AS (
            SELECT c.transfer_id,
                   sum(a.minutes_played) FILTER (
                       WHERE a.player_club_id = c.to_club_id
                         AND a.competition_id IN (SELECT competition_id FROM leagues)
                   ) AS minutes,
                   count(*) AS any_appearances
            FROM candidates c
            JOIN appearances a ON a.player_id = c.player_id AND {_window("a", 0, 365)}
            GROUP BY 1
        )
        SELECT team.transfer_id, team.league, team.team_games,
               coalesce(player.minutes, 0) AS minutes,
               coalesce(player.any_appearances, 0) AS any_appearances
        FROM team LEFT JOIN player USING (transfer_id)
        """
    ).df()


def _window(alias: str, start_days: int, end_days: int) -> str:
    """SQL koşulu: alias.date, transfer tarihine göre [start, end) gün aralığında."""
    return (
        f"{alias}.date >= c.transfer_date + to_days({int(start_days)}) "
        f"AND {alias}.date < c.transfer_date + to_days({int(end_days)})"
    )


def _valuations(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """2 yıl sonraki değer ve alıcı kulüp dışındaki en yüksek değer."""
    return con.execute(
        """
        SELECT c.transfer_id,
               arg_max(v.market_value_in_eur, v.date) FILTER (
                   WHERE v.date <= c.transfer_date + INTERVAL 730 DAY
                     AND v.date > c.transfer_date + INTERVAL 365 DAY
               ) AS value_after_two_years,
               max(v.market_value_in_eur) FILTER (
                   WHERE v.date BETWEEN c.transfer_date + INTERVAL 365 DAY
                                    AND c.transfer_date + INTERVAL 1460 DAY
                     AND v.current_club_id <> c.to_club_id
               ) AS peak_value_elsewhere
        FROM candidates c
        JOIN player_valuations v ON v.player_id = c.player_id
        GROUP BY 1
        """
    ).df()


def _buyer_squad_values(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Alıcı kulübün transfer anındaki kadro değeri.

    Kulüpte bulunmuş her oyuncunun son 12 aydaki EN SON değer kaydına bakılır;
    o kayıtta hâlâ bu kulübün oyuncusuysa değeri toplama eklenir.
    """
    return con.execute(
        """
        WITH club_players AS (
            SELECT DISTINCT current_club_id AS club_id, player_id FROM player_valuations
        ),
        latest AS (
            SELECT c.transfer_id, c.to_club_id, v.player_id,
                   arg_max(v.current_club_id, v.date) AS club_then,
                   arg_max(v.market_value_in_eur, v.date) AS value
            FROM candidates c
            JOIN club_players cp ON cp.club_id = c.to_club_id
            JOIN player_valuations v ON v.player_id = cp.player_id
             AND v.date >= c.transfer_date - INTERVAL 365 DAY AND v.date < c.transfer_date
            GROUP BY c.transfer_id, c.to_club_id, v.player_id
        )
        SELECT transfer_id, sum(value) FILTER (WHERE club_then = to_club_id) AS buyer_squad_value
        FROM latest GROUP BY 1
        """
    ).df()


def reference_rates(con: duckdb.DuckDBPyConnection, config: BuildConfig) -> dict[str, np.ndarray]:
    """Her mevki grubu için oyuncu-sezon (gol + asist) / 90 değerleri, sıralı.

    Sadece en az reference_min_minutes oynamış oyuncu-sezonlar alınır; az
    oynayanların oranı gürültülü olduğu için karşılaştırma ölçeğini bozmasın.
    """
    frame = con.execute(
        f"""
        SELECT p.sub_position,
               (sum(a.goals) + sum(a.assists)) * {MINUTES_PER_MATCH} / sum(a.minutes_played)
                   AS rate
        FROM appearances a
        JOIN games g USING (game_id)
        JOIN players p USING (player_id)
        WHERE a.competition_id IN (SELECT competition_id FROM leagues)
          AND a.date BETWEEN ? AND ?
        GROUP BY a.player_id, g.season, a.competition_id, p.sub_position
        HAVING sum(a.minutes_played) >= ?
        """,
        [config.reference_start, config.reference_end, config.reference_min_minutes],
    ).df()
    frame["group"] = frame["sub_position"].map(POSITION_GROUPS)
    return {
        str(group): np.sort(rows["rate"].to_numpy(dtype=np.float64))
        for group, rows in frame.dropna(subset=["group"]).groupby("group")
    }
