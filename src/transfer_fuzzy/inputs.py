"""Ham oyuncu bilgisini bulanık sistemin dört girdisine çevirir.

Scout'un elindeki bilgi (dakika, bonservis, maaş, lig...) doğrudan sisteme
verilmez; önce birimleri ortak hale getirilir. Böylece Hollanda liginden
bir oyuncu ile Premier League'den bir oyuncu aynı ölçekte kıyaslanır.
"""

from __future__ import annotations

from dataclasses import dataclass

from transfer_fuzzy.system import FuzzyInputs

MINUTES_PER_MATCH = 90

# Lig gücü katsayıları (1.00 = en güçlü lig). Uydurma değil: veri setinden
# `uv run transfer-fuzzy-build-data` ile hesaplandı (data/leagues.py; 2018-07 –
# 2024-06 arası, dakika ağırlıklı piyasa değeri, logaritmik ölçek). Çıktı:
# data/processed/league_coefficients.csv
LEAGUE_COEFFICIENTS: dict[str, float] = {
    "Premier League": 1.000,
    "La Liga": 0.946,
    "Bundesliga": 0.942,
    "Serie A": 0.941,
    "Ligue 1": 0.913,
    "Liga Portugal": 0.822,
    "Eredivisie": 0.816,
    "Rusya Premier Ligi": 0.811,
    "Belçika Pro Lig": 0.790,
    "Süper Lig": 0.783,
    "Ukrayna Premier Ligi": 0.724,
    "İskoçya Premiership": 0.721,
    "Yunanistan Süper Ligi": 0.716,
    "Danimarka Superliga": 0.700,
}


@dataclass(frozen=True, kw_only=True)
class PlayerProfile:
    """Scout'un girdiği ham bilgiler."""

    name: str
    position: str
    league: str
    age: float
    performance_percentile: float  # mevkisindeki oyunculara göre 0–100
    minutes_played: int
    team_matches: int  # takımının o sezon oynadığı maç sayısı
    transfer_fee_m: float  # bonservis, milyon €
    annual_wage_m: float  # yıllık maaş, milyon €
    contract_years: int


@dataclass(frozen=True, kw_only=True)
class ClubContext:
    """Değerlendirmeyi yapan kulübün durumu."""

    transfer_budget_m: float  # bu transfer için ayrılabilecek toplam para, milyon €


def adjusted_performance(percentile: float, league: str) -> float:
    """Yüzdelik performansı lig gücüyle düzeltir (0–100 arasında kalır)."""
    if not 0 <= percentile <= 100:
        raise ValueError("performans yüzdeliği 0–100 arasında olmalı")
    try:
        coefficient = LEAGUE_COEFFICIENTS[league]
    except KeyError:
        raise ValueError(f"lig katsayısı tanımlı değil: {league}") from None
    return percentile * coefficient


def consistency(minutes_played: int, team_matches: int) -> float:
    """Oynanan dakikanın mümkün dakikaya oranı (%)."""
    if team_matches <= 0:
        raise ValueError("takımın maç sayısı pozitif olmalı")
    if minutes_played < 0:
        raise ValueError("dakika negatif olamaz")
    possible = team_matches * MINUTES_PER_MATCH
    return min(100.0, 100.0 * minutes_played / possible)


def total_cost_m(profile: PlayerProfile) -> float:
    """Toplam maliyet = bonservis + sözleşme boyunca ödenecek maaş (milyon €)."""
    return profile.transfer_fee_m + profile.annual_wage_m * profile.contract_years


def cost_ratio(profile: PlayerProfile, club: ClubContext) -> float:
    """Toplam maliyetin kulübün bütçesine oranı (%). 100'ü aşabilir."""
    if club.transfer_budget_m <= 0:
        raise ValueError("bütçe pozitif olmalı")
    return 100.0 * total_cost_m(profile) / club.transfer_budget_m


def to_fuzzy_inputs(profile: PlayerProfile, club: ClubContext) -> FuzzyInputs:
    """Ham profili sistemin dört girdisine çevirir."""
    return FuzzyInputs(
        performance=adjusted_performance(profile.performance_percentile, profile.league),
        consistency=consistency(profile.minutes_played, profile.team_matches),
        cost=cost_ratio(profile, club),
        age=profile.age,
    )
