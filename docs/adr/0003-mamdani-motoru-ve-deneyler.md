# ADR 0003 – Kendi Mamdani motoru ve deney tasarımı

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-13

## Bağlam

Faz 1'de alt sistemler scikit-fuzzy'nin `ControlSystem` sınıfıyla kurulmuştu.
Faz 3'te deneyler on binlerce değerlendirme gerektirdi (ölçüm hatası denemesi
tek başına 5.600 + 5.600 değerlendirme). Ölçülen süre rastgele girdilerde
değerlendirme başına yaklaşık 8 ms çıktı. Faz 1'de ölçülen 1,5 ms yanıltıcıydı,
çünkü aynı girdiler tekrarlanmış ve kütüphanenin önbelleğinden okunmuştu.
`ControlSystem` her hesapta genel amaçlı bir kural grafiğini dolaşıyor.

## Karar

**1. Mamdani adımları `SubSystem.compute()` içinde açıkça yazıldı:**
bulanıklaştırma → kural ateşleme (VE = min) → kesme (min) → birleştirme (max)
→ durulaştırma. Durulaştırma ve ara hesaplar için scikit-fuzzy'nin kendi
fonksiyonları (`defuzz`, `interp_universe`, `interp_membership`) kullanılır.

- Kütüphanenin yaptığı gibi, kesme çizgisinin üyelik eğrisini kestiği tam
  noktalar ızgaraya eklenir. İlk denemede bu adım yoktu ve sonuçlar 0,01 kadar
  sapıyordu.
- Eşdeğerlik testi (`tests/test_system.py`), üç alt sistem × üç durulaştırma
  yöntemi × 150 rastgele girdi için sonucu scikit-fuzzy `ControlSystem` ile
  karşılaştırır. centroid ve bisector'da fark 10⁻⁶'nın altında. mom'da 0,5'e
  kadar fark olabilir: mom "en yüksek değerdeki noktaların ortalaması"dır ve
  kesişim noktası, kayan nokta hassasiyetine göre bu ortalamaya girer ya da girmez.
- Kazanç: değerlendirme başına yaklaşık 0,9 ms (9 kat). Bütün deneyler
  110 saniyeden 25 saniyeye indi. Arayüz (Faz 4) de bundan yararlanır.
- Ek kazanç: Mamdani'nin adımları kodda tek tek görünüyor. Rapordaki
  "Bulanık Mantık Tasarımı" bölümünde doğrudan kullanılabilir.
- `networkx` artık sadece testteki referans sistem için gerekiyor, bu yüzden
  geliştirme bağımlılıklarına taşındı.

**2. Kıyas yöntemleri (`experiments/baselines.py`):**

| Yöntem | Tanım | Neden |
|---|---|---|
| Keskin kurallar | Aynı 46 kural ve aynı terimler. Her girdi en yüksek üyelikli terime tam atanır, kural sonucu terimin merkezidir. | İki sistem arasındaki tek fark bulanıklık olsun diye. "if-else ile de yapılırdı" itirazının sayısal cevabı budur. |
| Ağırlıklı ortalama | Girdiler 0–1'e çevrilir, ağırlıklar 0,35 / 0,20 / 0,30 / 0,15. | En yaygın basit yöntem. Ağırlıklar veriye bakmadan seçildi, sonuçlara göre ayarlanmadı. |

**3. Doğrulama iki ayrı soruya göre yapılır** (ADR 0002'deki ilk bulgu nedeniyle):

- Sportif değer ↔ yeni kulüpte oynama süresi (AUC, bootstrap ile %95 güven
  aralığı, Mann-Whitney p değeri)
- Son puan ve tavsiye ↔ transfer sonrası etiket

**4. Ölçülen ama sonuca göre değiştirilmeyen şeyler:** Eşikler, ağırlıklar ve
üyelik fonksiyonları deney sonuçlarına bakılarak ayarlanmadı. Ayarlansaydı aynı
veriyle hem ayar hem test yapılmış olurdu (aşırı uyum, overfitting) ve sonuçlar
gerçeğinden iyi görünürdü.

## Sonuçlar

Ayrıntılı tablolar ve grafikler: [deney_sonuclari.md](../deney_sonuclari.md).

- **Öngörü gücü:** Bulanık, keskin ve ağırlıklı sportif değerin güven
  aralıkları üst üste biniyor (AUC ≈ 0,58–0,60). Öngörü gücü girdilerden geliyor,
  çıkarım yönteminden değil.
- **Bulanık sistemin ölçülebilir üstünlükleri:**
  - Sıçrama yok: keskin sistem tek adımda 22–41 puan zıplıyor, bulanık en fazla 1–3 puan.
  - Ayırt etme: keskin sistem 562 oyuncuya 5 farklı puan verebiliyor, bulanık 255.
  - Ölçüm hatasına dayanıklılık: küçük bir girdi hatası puanı 10'dan fazla
    değiştiriyor mu? Keskinde denemelerin %8,9'unda, bulanıkta %1,5'inde.
  - Açıklanabilirlik: her kararın arkasındaki kurallar gösterilebiliyor.
- **Bilinen zayıflıklar:**
  - Platolar: tek bir kural tam ateşlendiğinde puan o terimin merkezine
    oturuyor. 101 oyuncu aynı puanı aldı.
  - Tavsiye eşikleri plato değerlerine yakın: eşikleri +5 kaydırmak tavsiyelerin
    %24'ünü değiştiriyor.
  - Parlama risk işareti beklenen yönde ama istatistiksel olarak anlamlı değil
    (p = 0,22, n = 32).
