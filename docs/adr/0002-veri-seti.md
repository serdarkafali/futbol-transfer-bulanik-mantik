# ADR 0002 – Deney veri seti: kaynak, girdiler ve sonuç etiketi

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-13

## Bağlam

Sistemi gerçek transferler üzerinde denemek için transfer anındaki dört girdiye
ve transferden sonra ne olduğuna ihtiyaç var. Kulüplerin bütçeleri, oyuncu
maaşları ve ayrıntılı maç istatistikleri açık veri olarak yok.

## Karar

**Kaynak:** Kaggle "davidcariboo/player-scores" (Transfermarkt kaynaklı, 12
tablo). Ham dosyalar `data/raw/` klasöründe durur ve git'e gönderilmez. İşleme
DuckDB ile yapılır: 1,9 milyon maç kaydı saniyeler içinde birleştirilir.

**Örneklem:** 2018-06 – 2022-09 arası, en az 1 M€ bonservisli, hücum oyuncusu
(forvet, kanat, ofansif orta saha) transferleri. Son tarih, 4 yıllık sonuç
penceresi veri setinin bitişine (2026-06) sığsın diye seçildi. Satıcı ve alıcı
kulübün veri setindeki 14 ligden birinde olması gerekir.

**Elenenler (her biri gerçek bir örnekle bulundu):**

| Durum | Örnek | Neden elenir |
|---|---|---|
| Aradan geçen transfer: oyuncu 60 gün içinde alıcı kulüpten tekrar ayrılıyor | Jović, Benfica → Frankfurt ve aynı gün Frankfurt → Real Madrid | Oyuncu o kulübe hiç gitmedi; "oynamadı → başarısız" yanlış olur |
| Transferden önceki yıl kapsanmayan bir kulüpte (ör. alt ligde kiralık) | Gibbs-White, 2021-22'de Sheffield United'da kiralık (Championship) | Performans ve istikrar eksik veriden hesaplanır |
| Alıcı kulüp kapsanan liglerin dışında | Suudi Arabistan, Çin ve MLS kulüpleri | Kadro değeri eksik çıkıyor, maliyet oranı %18.000'e kadar şişiyordu |

**Girdiler:**

| Girdi | Hesap |
|---|---|
| Performans | Transferden önceki 365 günde (gol + asist) / 90 dakika. Aynı mevki grubundaki oyuncu-sezonlara göre yüzdelik (en az 900 dakika oynamış olanlar). Ardından lig katsayısıyla çarpılır. |
| İstikrar | Aynı dönemde lig dakikası / (en çok oynadığı kulübün lig maç sayısı × 90) |
| Maliyet | Bonservis / (alıcı kulübün kadro değeri × 0,10) |
| Yaş | Transfer tarihindeki yaş |

- **Kiralık oyuncular:** Transfer öncesine satıcı kulübe göre değil, oyuncunun
  gerçekten oynadığı kulüplere göre bakılır. Örnek: Mbappé 2017-18'i PSG'de
  kiralık geçirdi, kaydı ise 2018'de Monaco → PSG. Satıcı kulübe bakıldığında
  performansı 0,5 çıkıyordu, düzeltmeden sonra 80.
- **Lig katsayısı:** Ligde oynayan oyuncuların dakika ağırlıklı ortalama piyasa
  değeri, logaritmik ölçekle 0,70–1,00 aralığına yerleştirilir. Basit medyan
  değer denendi ve bırakıldı: kadrodaki gençleri ve yedekleri de saydığı için
  Meksika ligini İtalya'nın önüne koyuyordu.
- **Bütçe:** Gerçek bütçe verisi yok. Varsayım: bir transfere ayrılabilecek para,
  kadro değerinin %10'u. %20 alındığında maliyet medyanı %22 çıkıyor ve neredeyse
  bütün transferler "düşük" kümesine düşüyordu. %10'da medyan %47 oluyor.
  Deneylerde %5 / %10 / %20 ile duyarlılık testi yapılacak.

**Sonuç etiketi (sadece doğrulama için, sisteme girdi değildir):**

- İlk sezon dakika oranı (alıcı kulüpte, lig)
- 2 yıl sonraki değer oranı, **yaşa göre düzeltilmiş**: aynı yaş bandındaki
  transferlerin medyan oranına bölünür
- Alıcı kulüp dışında 1–4 yıl içinde ulaştığı en yüksek değer (yaşa göre düzeltilmiş)

Bunlardan Başarılı / Başarısız / Uyumsuz ama iyi oyuncu / Belirsiz / Veri yok
etiketleri üretilir (eşikler: `data/outcomes.py`).

## Neden yaşa göre düzeltme?

İlk denemede ham değer oranı kullanıldı. Bu oran en çok yaşla ilişkili çıktı
(Spearman −0,38): 29 yaş üstü oyuncunun değeri iki yılda tipik olarak %57 düşüyor.
Sonuç olarak düzenli oynayan her yaşlı oyuncu "başarısız" etiketi alıyordu
(Griezmann, Barcelona: %79 süre, başarısız). Düzeltmeden sonra yaşla ilişki
−0,03'e indi.

| Yaş bandı | Tipik 2 yıllık değer oranı |
|---|---|
| ≤ 21 | 1,55 |
| 22–23 | 1,11 |
| 24–25 | 1,00 |
| 26–27 | 0,87 |
| 28–29 | 0,70 |
| 30+ | 0,43 |

## Veri boşluğu

Veri setinde bazı oyuncu-sezonlar tamamen eksik. Örneğin Pépé'nin 2019-20
Arsenal sezonunda hiçbir maç kaydı yok. Bir yıl boyunca hiçbir turnuvada kaydı
olmayan oyuncunun dakikası 0 değil, "bilinmiyor" sayılır ve etiketi "Veri yok"
olur.

## Sonuçlar

- 562 transfer (forvet 266, kanat 212, ofansif orta saha 84).
- Etiketler: 197 Başarılı, 169 Başarısız, 129 Belirsiz, 62 Uyumsuz ama iyi,
  5 Veri yok.
- Performans sadece gol ve asiste dayanıyor. Bu yüzden gerçek veriyle deney
  hücum oyuncularıyla sınırlı; sistemin kendisi bütün mevkilere açık.
- Maaş verisi yok; maliyet sadece bonservis.
- **İlk bulgu (Faz 3'te ayrıntılı incelenecek):** Sportif değer alt sistemi, yeni
  kulüpte forma şansını anlamlı şekilde ayırıyor (oynadı / oynamadı, AUC 0,58,
  p = 0,004). Yaşa göre düzeltilmiş değer değişimini ise hiçbir girdi öngörmüyor.
  Son puan "başarılı mı?" sorusunu öngörmüyor, çünkü "paranın karşılığını"
  ölçüyor: pahalı oyuncular daha çok oynuyor ama sistem pahalıyı cezalandırıyor.
  Deneyler bu yüzden iki ayrı soruya göre kurulacak.
