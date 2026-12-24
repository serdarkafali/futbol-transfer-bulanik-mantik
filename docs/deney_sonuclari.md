# Deney Sonuçları

Bu dosya `uv run transfer-fuzzy-experiments` komutuyla otomatik üretilir; elle düzenlemeyin.

Veri: 562 transfer (`data/processed/transfers.csv`). Kıyas yöntemleri: aynı kural tablolarının keskin versiyonu ve önceden seçilmiş ağırlıklarla ağırlıklı ortalama (`experiments/baselines.py`).

## D1 – Sıçrama: keskin eşikte puan zıplıyor mu?

Diğer girdiler sabitken tek bir girdi küçük adımlarla taranır. Keskin kural sistemi aynı kural tablolarını kullanır; tek fark, her değerin tek bir terime tam atanmasıdır.

![Tek girdi taranırken üç yöntemin puanı](figures/deney_sicrama.png)

*Tek girdi taranırken üç yöntemin puanı*

| Tarama | Adım | Bulanık en büyük sıçrama | Keskin en büyük sıçrama | Ağırlıklı en büyük sıçrama |
|---|---|---|---|---|
| yaş | 0.050 | 1.055 | 22.5 | 0.075 |
| performans | 0.250 | 2.799 | 40.8 | 0.088 |

Keskin sistemde puan, terim sınırında bir adımda onlarca puan zıplar: yaşı bir gün büyük olan oyuncu bambaşka bir kategoriye düşer. Bulanık sistemde değişim süreklidir.

## D2 – Karar yüzeyleri

Her alt sistemin iki girdisine karşı çıktısı. Yüzeyler basamaksız ve her iki eksende de beklenen yönde artıyor/azalıyor (monotonluk testlerle de doğrulanıyor).

![Sportif değer, finansal uygunluk ve son puan yüzeyleri](figures/deney_yuzeyler.png)

*Sportif değer, finansal uygunluk ve son puan yüzeyleri*

## D3 – Ayırt etme çözünürlüğü

562 gerçek transfer puanlandı. Kıyaslama ekranının amacı "hangi oyuncu daha iyi?" sorusunu cevaplamak; çok sayıda oyuncu aynı puanı alırsa bu soru cevapsız kalır.

| Yöntem | Farklı puan sayısı | En kalabalık puandaki oyuncu |
|---|---|---|
| Bulanık | 255 | 101 |
| Keskin kurallar | 5 | 184 |
| Ağırlıklı ortalama | 534 | 3 |

**Yorum.** Keskin sistem 562 oyuncuya sadece birkaç farklı puan verebiliyor; oyuncuların büyük kısmı birbirinden ayırt edilemiyor. Bulanık sistem çok daha ince ayırıyor, ama o da bazı noktalarda "plato" yapıyor: tek bir kural tam (derece 1) ateşlendiğinde puan o terimin merkezine oturur (ör. "iyi" → 72,5, "orta" → 50). Bu, Mamdani sistemlerinin bilinen bir özelliği. Ağırlıklı ortalama en ince ayrımı yapar ama sıralamayı kriterler arası etkileşim olmadan üretir: yüksek performans az dakikayı sabit oranda telafi eder.

## D4 – Ölçüm hatasına dayanıklılık

Her transferin girdileri 10 kez küçük bir hatayla bozuldu (performans ve istikrar ±3 puan, maliyet ±%5, yaş ±0,5 yıl) ve puan yeniden hesaplandı. Scout verisindeki küçük hatalar kararı değiştirmemeli. Adil olsun diye iki yöntemde de tavsiye sadece puan bantlarından (≥70 al, ≥45 izle, altı uzak dur) okundu.

![Küçük girdi hatalarının puana ve tavsiyeye etkisi](figures/deney_gurultu.png)

*Küçük girdi hatalarının puana ve tavsiyeye etkisi*

| Ölçü | Bulanık | Keskin kurallar |
|---|---|---|
| Ortalama |Δpuan| | 1.560 | 2.008 |
| |Δpuan| > 10 olan deneme (%) | 1.512 | 8.915 |
| Tavsiye bandı değişen deneme (%) | 4.911 | 6.833 |

## D5 – Gerçek veriyle doğrulama: forma şansı

Soru: transfer anındaki puan, oyuncunun yeni kulübünde düzenli oynayıp oynamadığını ayırabiliyor mu? "Oynadı" = ilk sezon lig dakikalarının ≥%50'i (262 transfer), "oynamadı" = <%30 (170 transfer). AUC 0,5 = ayırt edemiyor.

![Hangi ölçü, yeni kulüpte oynayanı oynamayandan ayırıyor?](figures/deney_dogrulama.png)

*Hangi ölçü, yeni kulüpte oynayanı oynamayandan ayırıyor?*

| Ölçü | AUC | %95 alt | %95 üst | p |
|---|---|---|---|---|
| Bulanık sportif değer | 0.581 | 0.528 | 0.634 | 0.004 |
| Keskin sportif değer | 0.580 | 0.527 | 0.633 | 0.003 |
| Ağırlıklı sportif değer | 0.595 | 0.543 | 0.648 | 0.001 |
| Sadece performans | 0.561 | 0.507 | 0.616 | 0.031 |
| Sadece istikrar | 0.594 | 0.537 | 0.645 | 0.001 |
| Bulanık son puan | 0.500 | 0.447 | 0.557 | 0.992 |
| Keskin son puan | 0.506 | 0.455 | 0.559 | 0.836 |
| Ağırlıklı son puan | 0.464 | 0.408 | 0.522 | 0.203 |

**Yorum.** Sportif değer forma şansını anlamlı şekilde ayırıyor (p < 0,01), ama bulanık, keskin ve ağırlıklı versiyonların güven aralıkları üst üste biniyor: öngörü gücü çıkarım yönteminden değil, girdilerden (özellikle istikrardan) geliyor. Son puan ise forma şansını öngörmüyor, çünkü başka bir şeyi ölçüyor (paranın karşılığı). Pahalı oyuncular daha çok oynuyor (maliyet ile ilk sezon oynama oranı arasında Spearman = 0.27), sistem ise pahalılığı cezalandırıyor.

## D6 – "Kısa vadeli parlama" işareti

Sadece performansı iyi olan (≥55) transferler alındı. Risk işareti, iyi performansın az dakikayla geldiği oyuncuları ayırıyor mu?

![Riskli işaretli iyi oyuncular yeni kulüpte daha az oynuyor mu?](figures/deney_parlama.png)

*Riskli işaretli iyi oyuncular yeni kulüpte daha az oynuyor mu?*

| Grup | Transfer | Medyan oynama (%) |
|---|---|---|
| Riskli işaretli | 32 | 40.2 |
| İşaretsiz | 253 | 51.1 |

Tek yönlü Mann-Whitney testi (işaretliler daha az oynar): p = 0.217. Fark beklenen yönde ama istatistiksel olarak anlamlı değil: işaretli grup küçük olduğu için bu veriyle kanıtlanamıyor. Raporda "eğilim" olarak yazılmalı, "kanıtlandı" denmemeli.

## D7 – Tavsiye ↔ transfer sonrası etiket

Satırlar sistemin transfer anındaki tavsiyesi, sütunlar transferden sonra olan (yüzde). Etiket tanımı: ADR 0002.

| Tavsiye | Transfer | Başarılı | Başarısız | Belirsiz | Uyumsuz ama iyi oyuncu |
|---|---|---|---|---|---|
| Fırsat Transferi | 26 | 30.8 | 19.2 | 26.9 | 23.1 |
| Kesinlikle Al | 107 | 29.0 | 37.4 | 25.2 | 8.400 |
| Riskli – Acele Etme | 32 | 40.6 | 34.4 | 12.5 | 12.5 |
| Uzak Dur | 242 | 35.1 | 30.2 | 22.7 | 12.0 |
| İzlemeye Devam Et | 150 | 40.0 | 26.7 | 24.0 | 9.300 |

**Yorum.** Tavsiyeler ile sonuç etiketi arasında belirgin bir ilişki yok. Bunun iki nedeni var: (1) etiketin değer bileşeni piyasanın zaten fiyatladığı bilgiye dayanıyor; yaşa göre düzeltilmiş değer değişimini hiçbir girdi öngörmüyor (D5'teki son puan satırları). (2) Performans ölçüsü sadece gol ve asiste dayanıyor. Bu, sistemin kendisinden çok açık verinin sınırıdır ve Sonuç bölümünde açıkça yazılmalıdır.

## D8 – Durulaştırma yöntemleri

centroid = ağırlık merkezi, bisector = alanı ikiye bölen nokta, mom = en yüksek üyeliklerin ortalaması (mean of maximum).

![Aynı yaş taraması, üç durulaştırma yöntemi](figures/deney_durulastirma.png)

*Aynı yaş taraması, üç durulaştırma yöntemi*

| Yöntem | Sportif değer AUC | Farklı son puan sayısı | Yaş taramasında en büyük sıçrama | ms / değerlendirme |
|---|---|---|---|---|
| centroid | 0.581 | 252 | 1.055 | 1.834 |
| bisector | 0.580 | 212 | 3.084 | 1.995 |
| mom | 0.571 | 11 | 22.5 | 1.720 |

**Yorum.** mom en hızlısı ama çıktısı basamaklı: sadece en güçlü kurala bakar, diğer kuralları yok sayar. Bu yüzden keskin sisteme yaklaşır. centroid bütün ateşlenen kuralları hesaba katar ve en düzgün eğriyi verir; bu yüzden varsayılan olarak seçildi.

## D9 – Duyarlılık analizi

**a) Bütçe varsayımı.** Gerçek bütçe verisi olmadığı için bütçe, alıcı kulübün kadro değerinin bir oranı kabul edildi (varsayılan %10). Oran değişince tavsiyelerin dağılımı:

| Bütçe = kadro değerinin | Kesinlikle Al | Fırsat Transferi | İzlemeye Devam Et | Riskli – Acele Etme | Uzak Dur |
|---|---|---|---|---|---|
| %5 | 66 | 5 | 171 | 32 | 288 |
| %10 | 108 | 26 | 151 | 32 | 245 |
| %20 | 135 | 64 | 123 | 32 | 208 |

**b) Tavsiye eşikleri.** Bütün puan eşikleri (al 70, fırsat 55, izle 45) aynı miktarda kaydırıldığında tavsiyesi değişen transferlerin oranı:

| Eşik kayması (puan) | Tavsiyesi değişen (%) |
|---|---|
| -5 | 7.295 |
| -2 | 1.957 |
| +2 | 1.601 |
| +5 | 24.2 |

**Yorum.** Bütçe varsayımı tavsiyeleri belirgin şekilde etkiliyor: bütçe küçüldükçe "Kesinlikle Al" azalıyor, "Uzak Dur" artıyor. Bu beklenen bir davranış (aynı oyuncu fakir kulüp için pahalıdır) ama sonuçların bu varsayıma bağlı olduğu raporda belirtilmelidir. Eşik duyarlılığı asimetrik: eşikleri +5 kaydırmak tavsiyelerin yaklaşık dörtte birini değiştiriyor, çünkü "al" eşiği (70), sık görülen 72,5 platosunun hemen altında (D3). Eşikleri plato değerlerinin tam ortasına koymak sistemi daha kararlı yapar; bu, gelecek çalışma olarak not edilebilir.

## D10 – Vaka incelemeleri

Bilinen transferler, transfer anındaki verilerle değerlendirildi. "Neden?" satırı her katmanda en güçlü ateşlenen kuraldır.

**Erling Haaland → Man City** (2022-07-01, 60 M€, 22 yaş)  
Girdiler: performans 94, istikrar 63, maliyet %64  
Sistem: puan **73** → **Kesinlikle Al** (sportif 72, finansal 72, parlama riski 0.00)  
Neden: EĞER performans 'çok iyi' VE istikrar 'orta' İSE sportif değer 'yüksek' (derece 0.70); EĞER maliyet 'orta' VE yaş 'genç' İSE finansal uygunluk 'yüksek' (derece 0.64); EĞER sportif değer 'yüksek' VE finansal uygunluk 'yüksek' İSE transfer uygunluğu 'iyi' (derece 1.00)  
Gerçekte: ilk sezon oynama %81, yaşa göre değer oranı 1.08 → **Başarılı**

**Jadon Sancho → Man Utd** (2021-07-23, 85 M€, 21 yaş)  
Girdiler: performans 91, istikrar 68, maliyet %115  
Sistem: puan **73** → **Kesinlikle Al** (sportif 75, finansal 50, parlama riski 0.00)  
Neden: EĞER performans 'çok iyi' VE istikrar 'orta' İSE sportif değer 'yüksek' (derece 0.49); EĞER maliyet 'yüksek' VE yaş 'genç' İSE finansal uygunluk 'orta' (derece 0.92); EĞER sportif değer 'yüksek' VE finansal uygunluk 'orta' İSE transfer uygunluğu 'iyi' (derece 0.87)  
Gerçekte: ilk sezon oynama %56, yaşa göre değer oranı 0.41 → **Başarısız**

**Romelu Lukaku → Chelsea** (2021-08-12, 113 M€, 28 yaş)  
Girdiler: performans 91, istikrar 84, maliyet %132  
Sistem: puan **50** → **İzlemeye Devam Et** (sportif 91, finansal 27, parlama riski 0.00)  
Neden: EĞER performans 'çok iyi' VE istikrar 'yüksek' İSE sportif değer 'çok yüksek' (derece 0.97); EĞER maliyet 'yüksek' VE yaş 'olgun' İSE finansal uygunluk 'düşük' (derece 0.61); EĞER sportif değer 'çok yüksek' VE finansal uygunluk 'düşük' İSE transfer uygunluğu 'orta' (derece 0.95)  
Gerçekte: ilk sezon oynama %45, yaşa göre değer oranı 0.57 → **Başarısız**

**Romelu Lukaku → Inter** (2019-08-08, 74 M€, 26 yaş)  
Girdiler: performans 59, istikrar 62, maliyet %153  
Sistem: puan **33** → **Uzak Dur** (sportif 58, finansal 28, parlama riski 0.00)  
Neden: EĞER performans 'orta' VE istikrar 'orta' İSE sportif değer 'orta' (derece 0.57); EĞER maliyet 'yüksek' VE yaş 'olgun' İSE finansal uygunluk 'düşük' (derece 0.94); EĞER sportif değer 'orta' VE finansal uygunluk 'düşük' İSE transfer uygunluğu 'zayıf' (derece 0.48)  
Gerçekte: ilk sezon oynama %87, yaşa göre değer oranı 1.54 → **Başarılı**

**Alireza Jahanbakhsh → Brighton** (2018-07-25, 22 M€, 25 yaş)  
Girdiler: performans 81, istikrar 93, maliyet %285  
Sistem: puan **50** → **İzlemeye Devam Et** (sportif 78, finansal 28, parlama riski 0.00)  
Neden: EĞER performans 'iyi' VE istikrar 'yüksek' İSE sportif değer 'yüksek' (derece 0.47); EĞER maliyet 'yüksek' VE yaş 'olgun' İSE finansal uygunluk 'düşük' (derece 0.66); EĞER sportif değer 'yüksek' VE finansal uygunluk 'düşük' İSE transfer uygunluğu 'orta' (derece 0.67)  
Gerçekte: ilk sezon oynama %30, yaşa göre değer oranı 0.36 → **Başarısız**

**Leroy Sané → Bayern Munich** (2020-07-15, 49 M€, 25 yaş)  
Girdiler: performans 2, istikrar 0, maliyet %60  
Sistem: puan **11** → **Uzak Dur** (sportif 9, finansal 55, parlama riski 0.00)  
Neden: EĞER performans 'düşük' VE istikrar 'düşük' İSE sportif değer 'çok düşük' (derece 1.00); EĞER maliyet 'orta' VE yaş 'olgun' İSE finansal uygunluk 'orta' (derece 0.56); EĞER sportif değer 'çok düşük' VE finansal uygunluk 'orta' İSE transfer uygunluğu 'uzak dur' (derece 0.64)  
Gerçekte: ilk sezon oynama %59, yaşa göre değer oranı 0.75 → **Belirsiz**

**Yorum.** Haaland'da sistem doğru. Lukaku–Chelsea ve Jahanbakhsh–Brighton'da sistem, sportif değer yüksek olmasına rağmen fiyat yüzünden temkinli kaldı ve iki transfer de başarısız oldu. Sancho'da sistem yanıldı: sportif değer ve yaş umut vericiydi, ama oyuncu uyum sağlayamadı. Bu, verideki girdilerle görülemeyen bir şey. Lukaku–Inter'de sistem "Uzak Dur" dedi ama transfer başarılı oldu: o yaz Inter için maliyet bütçe varsayımının %150'si görünüyor, gerçek bütçe ise bilinmiyor (D9). Sané, bütün sezonu sakatlıkla geçirdiği için performans ve istikrar 0 göründü. Sistem "veri yok" ile "kötü"yü ayırt edemiyor; sakatlık geçmişi gelecek çalışma için açık bir girdi.

## D11 – Ek analiz: 3 yıllık performans

**Bu analiz sonuçlar görüldükten sonra tasarlandı** (ADR 0005). D7'de "Kesinlikle Al" denen transferlerin daha sık başarısız olduğu görüldü; olası neden, tek sezonluk performansın oyuncuyu kariyer zirvesinde öne çıkarmasıydı (ortalamaya dönüş). Deneyden önce sabitlenen kural: yalnızca performans girdisi transferden önceki 3 yılın toplam (gol + asist) / 90 değerinden hesaplanır; istikrar, maliyet, yaş, kurallar ve eşikler aynı kalır; tek deneme yapılır ve sonuç ne olursa olsun raporlanır. Başarısızlık oranları yalnızca Başarılı ve Başarısız etiketli transferler üzerinden hesaplandı.

| Performans girdisi | Sportif değer AUC | AUC %95 aralık | Kesinlikle Al sayısı | Kesinlikle Al başarısızlık (%) | Diğerleri başarısızlık (%) | Fisher p |
|---|---|---|---|---|---|---|
| 1 yıllık performans (sistem) | 0.581 | 0.528–0.634 | 108 | 56.3 | 43.7 | 0.064 |
| 3 yıllık performans | 0.606 | 0.551–0.662 | 90 | 56.1 | 44.3 | 0.113 |

## D12 – Makine öğrenmesi kıyası

**Tasarım sonuçlardan önce sabitlendi** (ADR 0006). Soru: bulanık sistem yerine makine öğrenmesi kullansaydık hedefleri daha iyi öngörür müydük? Kurallar: aynı dört girdi; iki basit model (lojistik regresyon, rastgele orman); hiperparametre ayarı yok; 5 parçalı, 20 tekrarlı çapraz doğrulama (model her oyuncuyu hiç görmeden tahmin eder); tek deneme, sonuç ne olursa olsun raporlanır. Bulanık ve ağırlıklı ölçüler eğitim gerektirmediği için aynı oyuncular üzerinde doğrudan sınanır. AUC 0,5 = yazı-tura.

![Bulanık ölçüler ve makine öğrenmesi modelleri, iki hedefte](figures/deney_makine_ogrenmesi.png)

*Bulanık ölçüler ve makine öğrenmesi modelleri, iki hedefte*

**Hedef 1 – transfer başarılı mı? (Başarılı ↔ Başarısız)** – 197 olumlu, 169 olumsuz örnek.

| Yöntem | Nasıl sınandı | AUC | %95 aralık | p | Bölmeye göre AUC aralığı |
|---|---|---|---|---|---|
| Bulanık son puan | kurallar (eğitimsiz) | 0.477 | 0.418–0.539 | 0.449 | – |
| Bulanık sportif değer | kurallar (eğitimsiz) | 0.505 | 0.445–0.567 | 0.859 | – |
| Ağırlıklı son puan | kurallar (eğitimsiz) | 0.460 | 0.401–0.517 | 0.182 | – |
| Lojistik regresyon | çapraz doğrulama | 0.588 | 0.530–0.647 | 0.004 | 0.553–0.600 |
| Rastgele orman | çapraz doğrulama | 0.581 | 0.521–0.640 | 0.007 | 0.537–0.606 |

**Hedef 2 – yeni kulüpte oynadı mı? (≥%50 ↔ <%30 dakika)** – 262 olumlu, 170 olumsuz örnek.

| Yöntem | Nasıl sınandı | AUC | %95 aralık | p | Bölmeye göre AUC aralığı |
|---|---|---|---|---|---|
| Bulanık son puan | kurallar (eğitimsiz) | 0.500 | 0.447–0.557 | 0.992 | – |
| Bulanık sportif değer | kurallar (eğitimsiz) | 0.581 | 0.528–0.634 | 0.004 | – |
| Ağırlıklı son puan | kurallar (eğitimsiz) | 0.464 | 0.408–0.522 | 0.203 | – |
| Lojistik regresyon | çapraz doğrulama | 0.702 | 0.654–0.753 | 0.000 | 0.694–0.706 |
| Rastgele orman | çapraz doğrulama | 0.686 | 0.637–0.737 | 0.000 | 0.661–0.703 |

Lojistik modelin (Hedef 1, tüm veriyle) standartlaştırılmış ağırlıkları; yalnızca yorum içindir:

| Girdi | Ağırlık |
|---|---|
| performance | -0.079 |
| consistency | 0.154 |
| cost | 0.422 |
| age | 0.223 |
