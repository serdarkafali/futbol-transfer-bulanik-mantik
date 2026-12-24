# ADR 0004 – Arayüz: Streamlit

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-13

## Bağlam

Proje önerisinde bir "Sonuç ve Kıyaslama Ekranı" vardı: oyuncunun puanı,
tavsiyesi ve adayların yan yana kıyası. Arayüz hocaya canlı olarak
gösterilecek; ayrıca bulanık mantığın nasıl çalıştığını görsel olarak
anlatmalı.

## Karar

Arayüz **Streamlit** ile yazıldı (`src/transfer_fuzzy/ui/`). Grafikler
**Altair** ile çiziliyor; fareyle üzerine gelince değerler görünüyor.

| Sayfa | İçerik |
|---|---|
| Oyuncu Değerlendir | Scout bilgileri (lig, yüzdelik, dakika, bonservis, maaş, bütçe) ya da doğrudan dört girdi → tavsiye, puan, ara çıktılar, en güçlü kurallar, **adım adım Mamdani** (her alt sistemde bulanıklaştırma, kesilmiş kümelerin birleşimi ve ağırlık merkezi) |
| Kıyasla | 2–4 oyuncu (senaryolar + 562 gerçek transfer) yan yana; puan ve **puan / milyon €** (paranın karşılığı) |
| Gerçek Transferler | Filtrelenebilir tablo: sistemin transfer anındaki kararı ve sonrasında gerçekte olan |
| Deney Sonuçları | `docs/deney_sonuclari.md` ve grafikleri |

**Alternatifler:**

| Seçenek | Neden seçilmedi |
|---|---|
| FastAPI + HTML şablonları | Daha fazla kod (rota, şablon, JavaScript grafik). Bu proje bir ders projesi ve tek kullanıcılı; sunucu tarafı karmaşıklığı fayda getirmiyor. |
| Masaüstü (Tkinter / PyQt) | Grafik ve tablo için çok el işi gerekir; görünüm eski kalır. |
| Jupyter notebook | Sunum için uygun, ama bir "uygulama" gibi kullanılamaz; girdiler değişince her şey yeniden çalıştırılmalı. |

Streamlit, Python kodunu doğrudan bir web sayfasına çeviriyor: girdi
değişince sayfa kendini yeniden hesaplıyor. Sistemin 0,9 ms'lik
değerlendirme hızı (ADR 0003) sayesinde bu gecikme hissedilmiyor.

## Sonuçlar

- Çalıştırma: `uv run transfer-fuzzy-ui` (tarayıcıda `http://localhost:8501` açılır).
- Mamdani'nin adımlarının gösterimi için `SubSystem.infer()` eklendi: ara
  sonuçları (kesme yükseklikleri, birleştirilmiş küme, sonuç) döndürür.
  `compute()` artık bunun sadece sonucunu veriyor.
- Gerçek veri sayfaları `data/processed/transfers.csv` dosyasını okur. Dosya
  yoksa hata vermez, nasıl üretileceğini söyler.
- Testler (`tests/test_ui.py`) Streamlit'in `AppTest` aracıyla sayfaları
  tarayıcısız çalıştırır. Görünüm ayrıca gerçek tarayıcıda ekran
  görüntüsüyle kontrol edildi: kesilen yazılar, yuvarlanmamış sayılar ve sığmayan
  sütunlar bu kontrolde bulunup düzeltildi.
