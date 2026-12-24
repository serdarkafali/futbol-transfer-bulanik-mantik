# ADR 0001 – Hiyerarşik Mamdani çıkarım sistemi

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-13

## Bağlam

Sistemin dört girdisi var: performans, istikrar, maliyet ve yaş. Çıktısı ise
0–100 arası bir Transfer Uygunluk Puanı ve sözel bir tavsiye. Kurallar
uzman bilgisinden yazılacak ve hocaya, kulüp yöneticisine okunabilir olmalı.

## Karar

1. **Mamdani** çıkarımı kullanılır: VE = min, birleştirme = max,
   durulaştırma = ağırlık merkezi (centroid).
2. Sistem **iki katmanlı (hiyerarşik)** kurulur:
   - 1a: performans + istikrar → **sportif değer** (4 × 3 = 12 kural)
   - 1b: maliyet + yaş → **finansal uygunluk** (3 × 3 = 9 kural)
   - 2: sportif değer + finansal uygunluk → **transfer uygunluğu** (5 × 5 = 25 kural)
   - Toplam **46 kural**.
3. Ara çıktılar durulaştırılıp sayı olarak bir sonraki katmana verilir.
4. "Kısa vadeli parlama" riski ayrı bir göstergedir: *performans (iyi VEYA çok iyi)
   VE istikrar düşük* kuralının ateşlenme derecesi. 0,5 ve üstü tavsiyeyi
   "Riskli – Acele Etme" yapar.
5. Tek keskin adım en sondadır: puan, tavsiye bantlarına ayrılır.
6. Ham bilgiler sisteme girmeden önce ortak birime çevrilir: performans yüzdelik
   ve lig katsayısıyla düzeltilir, istikrar dakika oranıdır, maliyet bütçeye
   oranlanır.

## Neden

| Seçenek | Neden seçilmedi / seçildi |
|---|---|
| **Tek katmanlı (düz) sistem** | 4 × 3 × 3 × 3 = **108 kural**. Her terim eklemek kural sayısını katlar ve uzmanın 108 hücreyi tutarlı doldurması zordur. Hiyerarşi 46 kurala iner ve her tablo tek bir soruyu cevaplar ("oyuncu iyi mi?", "para mantıklı mı?"). |
| **Sugeno** | Çıktısı formül veya sabit olduğu için hızlıdır ve veriyle ayarlamaya (ANFIS) uygundur. Ama kuralların sonucu sözel değildir ("orta" yerine "0,4·x + 12"). Ders projesinde açıklanabilirlik öncelikli olduğu için Mamdani seçildi. Sugeno/ANFIS gelecek çalışma olarak kalır. |
| **Ağırlıklı ortalama** | Kriterler arasındaki etkileşimi yakalayamaz: yüksek performans az maçı telafi eder. Deneylerde kıyas yöntemi (baseline) olarak kullanılacak. |
| **Keskin if-else kuralları** | Etkileşimi yakalar, ama eşikte sıçrama yapar (25,9 yaş "genç", 26,0 yaş değil). Deneylerde ikinci kıyas yöntemi olacak. |
| **Makine öğrenmesi** | Etiketli "başarılı transfer" verisi az ve tanımı tartışmalı. Kararın gerekçesi gösterilemez. |

**Yaşın finansal dalda olması:** Yaş burada yeniden satış değeri ve sözleşme
riskini temsil eder. Yaşın sportif etkisi (fiziksel düşüş) zaten mevcut
performans verisinin içindedir.

**Riskin ayrı gösterge olması:** Risk yalnızca puanı düşürerek ifade edilseydi,
"orta puanlı ve güvenli" oyuncu ile "orta puanlı ama belirsiz" oyuncu ayırt
edilemezdi. Yöneticiye ikisi farklı şey söyler.

## Sonuçlar

- Ara katmanda durulaştırma yapmak bilgi kaybettirir (bulanık küme yerine
  tek sayı aktarılır). Bu, hiyerarşik bulanık sistemlerde bilinen bir
  ödünleşimdir; kazanç, kural sayısının ve tasarımın sadeleşmesidir.
- Tavsiye bantlarının sınırları (70 / 55 / 45) keskindir. Deneysel bölümde
  duyarlılık analizi ile incelenecektir.
- Lig katsayıları şimdilik örnek değerlerdir (bkz. Faz 2).
- Durulaştırma yöntemi parametredir (`centroid`, `bisector`, `mom`...), bu
  sayede deneylerde karşılaştırılabilir.
