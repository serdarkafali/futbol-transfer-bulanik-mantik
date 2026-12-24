"""Senaryo oyuncuları.

DİKKAT: Bunlar gerçek oyuncu değildir. Proje önerisindeki durumları
(kısa vadeli parlama, fırsat transferi, pahalı yaşlı yıldız...) göstermek
için uydurulmuş örneklerdir. Gerçek veriyle deneyler Faz 2'de yapılacak.
"""

from __future__ import annotations

from transfer_fuzzy.inputs import ClubContext, PlayerProfile

EXAMPLE_CLUB = ClubContext(transfer_budget_m=40.0)

EXAMPLE_PLAYERS: tuple[PlayerProfile, ...] = (
    PlayerProfile(
        name="Senaryo A – Son maçlarda parlayan forvet",
        position="Forvet",
        league="Eredivisie",
        age=23,
        performance_percentile=97,
        minutes_played=270,  # 3 maç
        team_matches=34,
        transfer_fee_m=12,
        annual_wage_m=1.5,
        contract_years=4,
    ),
    PlayerProfile(
        name="Senaryo B – Genç ve ucuz kanat",
        position="Kanat",
        league="Liga Portugal",
        age=21,
        performance_percentile=80,
        minutes_played=2350,
        team_matches=34,
        transfer_fee_m=4,
        annual_wage_m=0.6,
        contract_years=4,
    ),
    PlayerProfile(
        name="Senaryo C – Pahalı, yaşlı yıldız",
        position="Forvet",
        league="Premier League",
        age=33,
        performance_percentile=92,
        minutes_played=2700,
        team_matches=38,
        transfer_fee_m=25,
        annual_wage_m=9,
        contract_years=3,
    ),
    PlayerProfile(
        name="Senaryo D – İstikrarlı, iyi orta saha",
        position="Orta saha",
        league="La Liga",
        age=26,
        performance_percentile=88,
        minutes_played=3050,
        team_matches=38,
        transfer_fee_m=14,
        annual_wage_m=2,
        contract_years=4,
    ),
    PlayerProfile(
        name="Senaryo E – Ucuz ama zayıf stoper",
        position="Stoper",
        league="Süper Lig",
        age=27,
        performance_percentile=30,
        minutes_played=2900,
        team_matches=34,
        transfer_fee_m=1,
        annual_wage_m=0.5,
        contract_years=2,
    ),
)
