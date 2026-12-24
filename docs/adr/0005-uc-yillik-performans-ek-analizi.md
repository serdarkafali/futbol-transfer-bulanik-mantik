# ADR 0005 – Ek analiz: 3 yıllık performans

- **Durum:** Kabul edildi (sistem değişmedi; sonuç raporlandı)
- **Tarih:** 2026-12-13

## Bağlam

Deney D7'de "Kesinlikle Al" denen transferlerin, diğer tavsiyelere göre daha sık
başarısız olduğu görüldü. Sadece Başarılı ve Başarısız etiketli transferler
sayıldığında oranlar %56'ya karşı %44 (Fisher p = 0,064).

"Kesinlikle Al" denen oyuncuların transfer öncesi performansı çok daha yüksekti
(medyan 76'ya karşı 50), ama yeni kulüpte daha fazla oynamamışlardı (medyan
%54'e karşı %56). Olası açıklama **ortalamaya dönüş**: tek sezonluk performans,
oyuncuyu kariyerinin zirvesindeyken öne çıkarıyor, oyuncu ertesi sezon normal
seviyesine dönüyor.

## Karar

Bu açıklama **sonuçlar görüldükten sonra** ortaya çıktı. Aynı veriyle hem fikir
üretip hem test edince sonuç olduğundan iyi görünür (aşırı uyum). Bu yüzden
analiz, sonucu görmeden önce sabitlenen kurallarla **tek bir deneme** olarak yapıldı:

| | Tanım |
|---|---|
| Değişiklik | Performans, transferden önceki 3 yılın (1095 gün) toplam (gol + asist) / toplam dakika × 90 değerinden hesaplanır. Yüzdelik aynı referans grubuna göre alınır. Lig katsayısı, 3 yılda en çok dakika alınan lige göre belirlenir. |
| Değişmeyenler | İstikrar (1 yıl), maliyet, yaş, 46 kural, eşikler, üyelik fonksiyonları |
| Hipotez 1 | "Kesinlikle Al"ın başarısızlık oranı diğer tavsiyelerden yüksek olmayacak. |
| Hipotez 2 | Sportif değerin forma şansını ayırma gücü (AUC) artacak. |
| Kural | Başka pencere (2 sezon gibi) ya da ağırlık denenmez. Sonuç ne olursa olsun raporlanır. |

Kod: `data/transfers.py` (`_three_years`, `performance_3y` sütunu),
`experiments/run.py` (D11). Sistemin kendisi 1 yıllık performansla çalışmaya
devam eder.

## Sonuç

| Performans girdisi | Sportif değer AUC (%95 aralık) | Kesinlikle Al sayısı | Kesinlikle Al başarısızlık | Diğerleri başarısızlık | Fisher p |
|---|---|---|---|---|---|
| 1 yıllık (sistem) | 0,581 (0,528–0,634) | 108 | %56 | %44 | 0,064 |
| 3 yıllık | 0,606 (0,551–0,662) | 90 | %56 | %44 | 0,113 |

- **Hipotez 1 reddedildi.** "Kesinlikle Al"ın başarısızlık oranı değişmedi
  (%56). Yani bu tavsiyenin başarısızlığını tek sezonluk zirve açıklamıyor;
  açıklama yanlıştı ya da tek başına yetmiyor.
- **Hipotez 2 küçük ölçüde destekleniyor.** Sportif değerin forma şansını
  ayırma gücü 0,581'den 0,606'ya çıktı, ama güven aralıkları büyük ölçüde üst
  üste biniyor; fark kesin değil.

**Yorum.** "Kesinlikle Al"ın başarısızlıklarının çoğunda (40 transferin 26'sı)
piyasa değeri yaşıtlarına göre belirgin düştü. Değer değişimini hiçbir girdi
öngöremiyor (D5): piyasa, oyuncunun iyi olduğunu zaten fiyata yansıtıyor. Son
puan "paranın karşılığını" ölçüyor, transfer sonrası etiket ise "başarı"yı; bu
ikisi farklı sorular. Sistemin başarıyla ilgili doğrulanabilen tek iddiası,
sportif değerin forma şansını anlamlı biçimde ayırt etmesidir.

**Neden sistem 3 yıllık performansa geçirilmedi?** İyileşme küçük ve kesin
değil. Ayrıca bu iyileşme, sonuçlara bakılarak bulunmuş bir değişiklikten
geliyor. Geçiş, yeni ve ayrı bir veriyle (örneğin 2023 sonrası transferler,
sonuçları belli olduğunda) doğrulandıktan sonra yapılmalıdır. Bu, gelecek
çalışma olarak not edildi.
