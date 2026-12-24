"""Veri hattının testleri: gerçek veriye değil, elle kurulmuş küçük bir veri setine.

Sahte dünya (2 lig, her ligde 2 kulüp, her hafta bir maç):

    NL1: kulüp 1, kulüp 4        GB1: kulüp 2, kulüp 3        kulüp 9: hiçbir ligde değil

Oyuncular, veri hattının yakalaması gereken durumları temsil eder:
    101 normal transfer           1 → 2
    102 kiralık                   4'ün oyuncusu, 1'de kiralık oynadı; 4 → 3 satıldı
    103 aradan geçen transfer     4 → 2 ve aynı gün 2 → 3
    104 kapsam dışı kiralık       1 → 9 kiralık, geri döndü, 1 → 2 satıldı
    105 veri boşluğu              4 → 3, sonrasında hiç maç kaydı yok
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from transfer_fuzzy.data.leagues import coefficients
from transfer_fuzzy.data.outcomes import Outcome, expected_value_ratio, label_outcome
from transfer_fuzzy.data.sources import connect
from transfer_fuzzy.data.transfers import BuildConfig, build, minutes_share, percentile

TRANSFER_DAY = date(2020, 7, 1)
SEASON_2019 = [date(2019, 8, 3) + timedelta(weeks=w) for w in range(38)]
SEASON_2020 = [date(2020, 8, 1) + timedelta(weeks=w) for w in range(38)]
LEAGUE_OF = {1: "NL1", 4: "NL1", 2: "GB1", 3: "GB1"}


class World:
    """Sahte CSV dosyalarını kurar."""

    def __init__(self) -> None:
        self.games: list[dict[str, object]] = []
        self.appearances: list[dict[str, object]] = []
        self.valuations: list[dict[str, object]] = []
        self.transfers: list[dict[str, object]] = []
        self.players: list[dict[str, object]] = []
        self._game_ids: dict[tuple[str, date], int] = {}
        for days, season in ((SEASON_2019, 2019), (SEASON_2020, 2020)):
            for day in days:
                self._game("NL1", season, day, 1, 4)
                self._game("GB1", season, day, 2, 3)

    def _game(self, league: str, season: int, day: date, home: int, away: int) -> None:
        game_id = len(self.games) + 1
        self._game_ids[(league, day)] = game_id
        self.games.append(
            {
                "game_id": game_id,
                "competition_id": league,
                "season": season,
                "date": day,
                "home_club_id": home,
                "away_club_id": away,
            }
        )

    def player(self, player_id: int, position: str = "Centre-Forward") -> None:
        self.players.append(
            {
                "player_id": player_id,
                "name": f"Oyuncu {player_id}",
                "position": "Attack",
                "sub_position": position,
                "date_of_birth": "1997-01-01 00:00:00",
            }
        )

    def play(self, player_id: int, club: int, days: list[date], *, goals_every: int = 3) -> None:
        league = LEAGUE_OF[club]
        for i, day in enumerate(days):
            self.appearances.append(
                {
                    "appearance_id": f"{player_id}_{day}",
                    "game_id": self._game_ids[(league, day)],
                    "player_id": player_id,
                    "player_club_id": club,
                    "date": day,
                    "competition_id": league,
                    "goals": int(i % goals_every == 0),
                    "assists": 0,
                    "minutes_played": 90,
                }
            )

    def value(self, player_id: int, club: int, day: date, eur: float) -> None:
        self.valuations.append(
            {
                "player_id": player_id,
                "date": day,
                "market_value_in_eur": eur,
                "current_club_id": club,
            }
        )

    def transfer(self, player_id: int, day: date, src: int, dst: int, fee: float) -> None:
        self.transfers.append(
            {
                "player_id": player_id,
                "transfer_date": day,
                "from_club_id": src,
                "to_club_id": dst,
                "from_club_name": f"Kulüp {src}",
                "to_club_name": f"Kulüp {dst}",
                "transfer_fee": fee,
                "market_value_in_eur": 10_000_000.0,
                "player_name": f"Oyuncu {player_id}",
            }
        )

    def write(self, folder: Path) -> None:
        competitions = pd.DataFrame(
            [
                {"competition_id": "NL1", "name": "eredivisie", "type": "domestic_league"},
                {"competition_id": "GB1", "name": "premier-league", "type": "domestic_league"},
            ]
        )
        tables = {
            "competitions": competitions,
            "games": pd.DataFrame(self.games),
            "appearances": pd.DataFrame(self.appearances),
            "player_valuations": pd.DataFrame(self.valuations),
            "transfers": pd.DataFrame(self.transfers),
            "players": pd.DataFrame(self.players),
        }
        for name, table in tables.items():
            table.to_csv(folder / f"{name}.csv", index=False)


@pytest.fixture(scope="module")
def result(tmp_path_factory: pytest.TempPathFactory) -> pd.DataFrame:
    world = World()
    before, after = SEASON_2019, SEASON_2020

    # Alıcı kulüplerin kadroları: kulüp 2 → 100 M€, kulüp 3 → 50 M€
    for i in range(10):
        world.player(900 + i)
        world.value(900 + i, 2, date(2020, 3, 1), 10_000_000)
        world.value(950 + i, 3, date(2020, 3, 1), 5_000_000)
    # Lig gücü için: GB1 oyuncuları NL1 oyuncularından değerli
    world.play(900, 2, before)
    world.play(950, 3, before)
    world.value(900, 2, date(2019, 7, 1), 20_000_000)
    world.value(950, 3, date(2019, 7, 1), 20_000_000)

    # 101: normal transfer, 30 maç oynadı
    world.player(101)
    world.play(101, 1, before[:30])
    world.transfer(101, TRANSFER_DAY, 1, 2, 20_000_000)
    world.play(101, 2, after[:30])
    world.value(101, 1, date(2019, 7, 1), 2_000_000)
    world.value(101, 2, date(2022, 6, 1), 10_000_000)

    # 102: 4'ün oyuncusu, sezonu 1'de kiralık geçirdi, 4 → 3 satıldı
    world.player(102)
    world.play(102, 1, before[:19])
    world.transfer(102, TRANSFER_DAY, 4, 3, 5_000_000)
    world.play(102, 3, after[:5])
    world.value(102, 3, date(2022, 6, 1), 10_000_000)

    # 103: 4 → 2 opsiyon, aynı gün 2 → 3
    world.player(103)
    world.play(103, 4, before)
    world.transfer(103, TRANSFER_DAY, 4, 2, 3_000_000)
    world.transfer(103, TRANSFER_DAY, 2, 3, 10_000_000)
    world.play(103, 3, after)
    world.value(103, 3, date(2022, 6, 1), 10_000_000)

    # 104: 1 → 9 kiralık (kapsam dışı), geri dönüş, 1 → 2 satış
    world.player(104)
    world.play(104, 1, before[30:])  # kapsanan ligde birkaç maçı da var: elenme sebebi bu değil
    world.transfer(104, date(2019, 8, 1), 1, 9, 0)
    world.transfer(104, date(2020, 6, 30), 9, 1, 0)
    world.transfer(104, TRANSFER_DAY, 1, 2, 8_000_000)
    world.play(104, 2, after)

    # 105: 4 → 3, sonra hiç kayıt yok
    world.player(105)
    world.play(105, 4, before)
    world.transfer(105, TRANSFER_DAY, 4, 3, 4_000_000)
    world.value(105, 3, date(2022, 6, 1), 10_000_000)

    folder = tmp_path_factory.mktemp("raw")
    world.write(folder)
    return build(connect(folder), BuildConfig()).set_index("player_id")


def test_only_valid_transfers_remain(result: pd.DataFrame) -> None:
    assert sorted(result.index) == [101, 102, 103, 105]
    assert result.loc[103, "to_club_name"] == "Kulüp 3"  # aradan geçen 4 → 2 elendi


def test_consistency_is_minutes_over_team_games(result: pd.DataFrame) -> None:
    row = result.loc[101]
    assert row["pre_minutes"] == 30 * 90
    assert row["pre_team_games"] == 38
    assert row["consistency"] == pytest.approx(100 * 30 / 38)


def test_loan_season_counts_as_the_players_real_form(result: pd.DataFrame) -> None:
    # Satıcı kulüp 4 ama oyuncu sezonu kulüp 1'de kiralık oynadı
    assert result.loc[102, "pre_minutes"] == 19 * 90
    assert result.loc[102, "pre_league"] == "NL1"


def test_cost_is_fee_over_budget_share_of_buyer_squad(result: pd.DataFrame) -> None:
    row = result.loc[101]
    assert row["buyer_squad_value"] == pytest.approx(100_000_000)
    assert row["cost"] == pytest.approx(100 * 20_000_000 / (0.10 * 100_000_000))


def test_weaker_league_lowers_performance(result: pd.DataFrame) -> None:
    row = result.loc[101]
    assert row["league_coefficient"] == pytest.approx(0.70)  # NL1 bu dünyada en zayıf lig
    assert row["performance"] == pytest.approx(0.70 * row["performance_percentile"])


def test_first_season_and_data_gap(result: pd.DataFrame) -> None:
    assert result.loc[101, "first_season_share"] == pytest.approx(100 * 30 / 38)
    assert result.loc[102, "first_season_share"] == pytest.approx(100 * 5 / 38)
    assert pd.isna(result.loc[105, "first_season_share"])
    assert result.loc[105, "outcome"] == Outcome.NO_DATA.value


def test_missing_raw_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match=r"players\.csv"):
        connect(tmp_path)


# ------------------------------------------------------------- saf fonksiyonlar


def test_coefficients_are_log_scaled_between_bounds() -> None:
    result = coefficients({"A": 16.0, "B": 4.0, "C": 1.0})
    assert result == {"A": 1.0, "B": pytest.approx(0.85), "C": 0.7}


def test_percentile_counts_values_at_or_below() -> None:
    reference = np.array([0.1, 0.2, 0.3, 0.4])
    assert percentile(0.25, reference) == 50.0
    assert percentile(0.4, reference) == 100.0
    assert percentile(0.0, reference) == 0.0


def test_minutes_share_is_capped_and_handles_zero_games() -> None:
    share = minutes_share(pd.Series([900.0, 5000.0, 90.0]), pd.Series([20, 20, 0]))
    assert share.iloc[0] == pytest.approx(50.0)
    assert share.iloc[1] == 100.0
    assert np.isnan(share.iloc[2])


def test_expected_value_ratio_uses_the_age_band_median() -> None:
    ages = pd.Series([20.0, 20.5, 30.0, 31.0])
    ratios = pd.Series([1.4, 1.6, 0.4, 0.6])
    assert list(expected_value_ratio(ages, ratios)) == pytest.approx([1.5, 1.5, 0.5, 0.5])


@pytest.mark.parametrize(
    ("share", "value", "peak", "expected"),
    [
        (80, 1.0, None, Outcome.SUCCESS),
        (10, 1.0, None, Outcome.FAILURE),
        (80, 0.4, None, Outcome.FAILURE),
        (10, 0.5, 1.3, Outcome.MISFIT),
        (40, 0.9, None, Outcome.UNCLEAR),
        (None, 1.0, None, Outcome.NO_DATA),
    ],
)
def test_label_outcome(
    share: float | None, value: float, peak: float | None, expected: Outcome
) -> None:
    result = label_outcome(first_season_share=share, value_vs_age=value, peak_elsewhere_vs_age=peak)
    assert result is expected


def test_three_year_performance_uses_every_league_minute_of_three_years(
    result: pd.DataFrame,
) -> None:
    # Bu sahte dünyada transferden önceki 3 yılda sadece bir sezon var,
    # bu yüzden 3 yıllık pencere 1 yıllıkla aynı dakikaları görmeli.
    assert result.loc[101, "y3_minutes"] == 30 * 90
    assert result.loc[102, "y3_minutes"] == 19 * 90
    assert result.loc[101, "performance_3y"] == pytest.approx(result.loc[101, "performance"])
