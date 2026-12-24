"""Transferin "sonrasında ne oldu?" etiketi (geriye dönük doğrulama için).

Bu bilgi transfer anında bilinmez, bu yüzden sisteme GİRDİ olarak verilmez.
Sadece deneylerde, sistemin transfer anında verdiği puanı gerçekte olanla
karşılaştırmak için kullanılır.

Değer değişimi YAŞA GÖRE DÜZELTİLİR. Ham değer oranı (2 yıl sonraki değer /
transferdeki değer) en çok yaşla ilişkiliydi (Spearman −0,38): 29 yaşından
büyük bir oyuncunun değeri iki yılda tipik olarak yarıdan aşağı iner. Ham oranla
etiketlenince düzenli oynayan her yaşlı oyuncu "başarısız" çıkıyordu. Bu yüzden
oran, aynı yaş bandındaki transferlerin tipik (medyan) oranına bölünür:
1,0 = "bu yaş için normal", 1,5 = "yaşıtlarından belirgin iyi".

Etiketler:
- Başarılı: yeni kulüpte ilk sezon düzenli oynadı ve değerini yaşıtları kadar korudu.
- Başarısız: yeni kulüpte oynamadı ya da değeri yaşıtlarına göre belirgin düştü;
  başka kulüpte de toparlanmadı.
- Uyumsuz ama iyi oyuncu: yeni kulüpte tutmadı, ama başka bir kulüpte
  (yaşıtlarına göre) transferdeki değerine geri çıktı. Oyuncu kötü değil, uyum sorunu.
- Belirsiz: ikisinin arası.
- Veri yok: karar için gereken bilgi veri setinde yok (doğrulamada kullanılmaz).
"""

from __future__ import annotations

from enum import Enum

import pandas as pd

SUCCESS_MIN_SHARE = 50.0  # ilk sezon dakika oranı (%)
SUCCESS_MIN_VALUE = 0.8  # yaşa göre düzeltilmiş değer oranı
FAILURE_MAX_SHARE = 30.0
FAILURE_MAX_VALUE = 0.6
MISFIT_MIN_PEAK = 1.0

AGE_BANDS = (0, 21, 23, 25, 27, 29, 99)


class Outcome(Enum):
    SUCCESS = "Başarılı"
    FAILURE = "Başarısız"
    MISFIT = "Uyumsuz ama iyi oyuncu"
    UNCLEAR = "Belirsiz"
    NO_DATA = "Veri yok"


def expected_value_ratio(age: pd.Series, value_ratio: pd.Series) -> pd.Series:
    """Her satır için, kendi yaş bandındaki transferlerin medyan değer oranı."""
    band = pd.cut(age, AGE_BANDS, right=True)
    medians = value_ratio.groupby(band, observed=True).median()
    return band.map(medians).astype(float)


def label_outcome(
    *,
    first_season_share: float | None,
    value_vs_age: float | None,
    peak_elsewhere_vs_age: float | None,
) -> Outcome:
    """Transfer sonrası veriden etiketi seçer.

    value_vs_age: 2 yıl sonraki değer oranı / yaş bandının tipik oranı.
    peak_elsewhere_vs_age: alıcı kulüp DIŞINDA 1–4 yıl içinde ulaştığı en yüksek
    değerin oranı / yaş bandının tipik oranı (başka kulübe gitmediyse None).
    """
    if first_season_share is None or value_vs_age is None:
        return Outcome.NO_DATA
    if first_season_share >= SUCCESS_MIN_SHARE and value_vs_age >= SUCCESS_MIN_VALUE:
        return Outcome.SUCCESS
    failed = first_season_share < FAILURE_MAX_SHARE or value_vs_age < FAILURE_MAX_VALUE
    if not failed:
        return Outcome.UNCLEAR
    if peak_elsewhere_vs_age is not None and peak_elsewhere_vs_age >= MISFIT_MIN_PEAK:
        return Outcome.MISFIT
    return Outcome.FAILURE
