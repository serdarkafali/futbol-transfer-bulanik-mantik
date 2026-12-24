# ADR 0006 – Makine öğrenmesi kıyası (D12)

- **Durum:** Kabul edildi (sistem değişmedi; sonuç raporlandı, rapordaki gerekçe düzeltildi)
- **Tarih:** 2026-12-23

## Bağlam

Raporun "Niçin bulanık mantık?" bölümü makine öğrenmesinin neden seçilmediğini
şöyle açıklıyordu: "başarılı transfer" için ne yeterli sayıda ne de tartışmasız
bir etiket var (562 transferin yalnızca 197'si "başarılı"), ayrıca bir modelin
kararı kulüp yönetimine gerekçesiyle sunulamaz. Bu cümleler **ölçülmeden**, yalnızca
akıl yürütmeyle yazılmıştı. Hoca "denediniz mi?" diye sorarsa cevap yoktu.

## Karar

Makine öğrenmesi gerçekten denendi. Kurallar **sonuç görülmeden önce** sabitlendi:

| | Tanım |
|---|---|
| Girdiler | Bulanık sistemle aynı dört girdi: performans, istikrar, maliyet, yaş |
| Modeller | Lojistik regresyon (standartlaştırılmış girdiler) ve rastgele orman (300 ağaç, yaprakta en az 5 örnek) |
| Ayar | Yok. Hiperparametre aranmadı (küçük veride arama aşırı uydurma getirir) |
| Sınama | 5 parçalı, 20 tekrarlı çapraz doğrulama: her oyuncunun tahmini onu hiç görmemiş modelden gelir |
| Hedef 1 | Başarılı (197) ↔ Başarısız (169) |
| Hedef 2 | Yeni kulüpte oynadı (≥%50 dakika, 262) ↔ oynamadı (<%30, 170); D5 ile aynı gruplar |
| Kural | Tek deneme. İki hedef ve iki model de raporlanır, seçme yapılmaz. |

Bulanık ve ağırlıklı ölçüler eğitim gerektirmediği için aynı oyuncularda doğrudan
sınandı. Kod: `experiments/ml_baseline.py`, `experiments/run.py` (D12),
testler: `tests/test_ml_baseline.py` (yapay veride sinyali bulur, sinyal yokken
AUC ≈ 0,5 verir).

## Sonuç

| Hedef | Bulanık son puan | Bulanık sportif değer | Lojistik regresyon | Rastgele orman |
|---|---|---|---|---|
| 1 – başarılı mı? | 0,477 | 0,505 | **0,588** (0,530–0,647) | 0,581 (0,521–0,640) |
| 2 – oynadı mı? | 0,500 | 0,581 | **0,702** (0,654–0,753) | 0,686 (0,637–0,737) |

Lojistik modelin Hedef 1 ağırlıkları (standartlaştırılmış): maliyet +0,42, yaş
+0,22, istikrar +0,15, performans −0,08.

## Yorum (dürüst okuma)

1. **Makine öğrenmesi iki hedefte de bulanık sistemden daha iyi öngördü.** Hedef 2'de
   fark belirgin (0,70'e karşı 0,58, güven aralıkları neredeyse ayrık). Hedef 1'de
   fark küçük ve aralıklar kısmen üst üste biniyor. Ama iki modelde de sinyal zayıf
   (AUC ≈ 0,6): 366 etiketle bile iyi bir öngörücü kurulamıyor.
2. **Raporda yazılan iki gerekçe düzeltildi.** (a) "Etiket yetersiz" yalnızca
   kısmen doğru: yetersiz değil, zayıf sinyal veriyor. (b) "Model gerekçe sunamaz"
   fazla kesindi: lojistik regresyonun ağırlıkları var. Ancak bunlar sayısal
   ağırlıklardır, uzmanın kullandığı kurallar değil.
3. **İki yaklaşım farklı şey yapıyor.** Model, geçmiş piyasada ne olduğunu öğreniyor
   (pahalı ve istikrarlı oyuncular daha çok oynuyor ve değerini koruyor). Bulanık
   sistem ise karar vericinin tercihini kodluyor (paranın karşılığı). Model
   "pahalı oyuncu iyidir" öğreniyor; bütçesi sınırlı bir kulüp bununla bir şey
   yapamaz. Bu bir kanıt değil, yorumdur: ağırlıklar nedensellik göstermez.
4. **Ölçülmeyenler:** makine öğrenmesi modellerinin girdi gürültüsüne dayanıklılığı
   (D4) ve sıçrama davranışı bu çalışmada ölçülmedi. Lojistik regresyon doğası
   gereği pürüzsüzdür, yani "eşikte sıçrama yok" avantajı yalnızca keskin kurallara
   ve ağaç tabanlı modellere karşıdır.
5. **Sistem değiştirilmedi.** Sonuç görüldükten sonra bulanık sistemi modele
   benzetmek, sonuca göre ayar yapmak olurdu (aşırı uyum).

## Sonuçları

Bulanık sistemin savunulabilir değeri öngörü doğruluğu değil, **okunabilir kurallar,
kuralları uzmanın kontrol etmesi, bütçe gibi tercihleri doğrudan kodlayabilmesi
ve kademeli geçiş**tir. Gelecek çalışma: modelin öğrendiği ilişkileri bulanık
kurallarla birleştirmek (ör. üyelik fonksiyonlarını veriden öğrenen ANFIS) ve
ayrı, yeni bir veriyle sınamak.
