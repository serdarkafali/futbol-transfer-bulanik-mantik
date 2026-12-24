# Futbol Transferleri İçin Bulanık Mantık Tabanlı Karar Destek Sistemi

[![CI](https://github.com/serdarkafali/futbol-transfer-bulanik-mantik/actions/workflows/ci.yml/badge.svg)](https://github.com/serdarkafali/futbol-transfer-bulanik-mantik/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![Testler](https://img.shields.io/badge/testler-101%20başarılı-brightgreen)
[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-lightgrey)](LICENSE)

Bir oyuncunun **performans, istikrar, maliyet ve yaş** bilgisini hiyerarşik bir
**Mamdani bulanık çıkarım sisteminden** geçirerek 0–100 arası bir
**Transfer Uygunluk Puanı**, bir tavsiye ve kararın hangi kurallardan geldiğini
gösteren bir açıklama üreten karar destek sistemi. Sistem 562 gerçek transfer
üzerinde denendi; aynı kuralların keskin (if-else) versiyonu, ağırlıklı ortalama
ve makine öğrenmesi modelleriyle karşılaştırıldı.

> Gazi Üniversitesi Teknoloji Fakültesi, Bilgisayar Mühendisliği Bölümü,
> BMT-412 Bulanık Mantık dersi dönem projesi (Aralık 2026).
> Proje raporu: [PDF](rapor/Bulanik_Mantik_Proje_Raporu.pdf) · [Word](rapor/Bulanik_Mantik_Proje_Raporu.docx)

![Arayüz: oyuncu değerlendirme ekranı](docs/figures/arayuz_degerlendir.png)

## Problem

Kulüpler transfer yaparken iki yaygın hata yapar:

1. **Kısa vadeli parlamaya aldanmak:** Az dakikayla gelen birkaç maçlık iyi formu
   sezon geneli sanmak.
2. **Fiyat–performans dengesini kuramamak:** Pahalı ve yaşlı bir yıldız ile
   uygun maliyetli, istikrarlı bir oyuncuyu sağlıklı kıyaslayamamak.

Bu kararlar "oyuncu oldukça iyi ama biraz pahalı" gibi keskin sınırı olmayan
yargılara dayanır. Bulanık mantık bu yargıları uzman diliyle yazılmış kurallara
çevirir, eşiklerde sıçrama yapmaz ve kararın gerekçesini gösterir.

## Sistem

```
performans ─┐
            ├─► [1a] sportif değer ──────┐   12 kural
istikrar ───┘                             │
                                          ├─► [2] Transfer Uygunluk Puanı ─► tavsiye
maliyet ────┐                             │       25 kural
            ├─► [1b] finansal uygunluk ──┘   9 kural
yaş ────────┘
                 + "kısa vadeli parlama" risk göstergesi
```

- **Hiyerarşik yapı:** Dört girdi için tek tabloda 108 kural gerekirdi; üç alt
  sistemle 46 kural yetiyor ve her alt sistem tek bir soruyu cevaplıyor.
- **Mamdani çıkarımı:** VE = min, kesme = min, birleştirme = max, durulaştırma =
  ağırlık merkezi. Beş adım kendi motorumuzda açıkça kodlandı ve scikit-fuzzy ile
  aynı sonucu verdiği testle doğrulandı (değerlendirme başına 8 ms yerine 0,9 ms).
- **Tavsiyeler:** Kesinlikle Al · Fırsat Transferi · İzlemeye Devam Et ·
  Riskli – Acele Etme · Uzak Dur.

![Üç alt sistemin karar yüzeyleri](docs/figures/deney_yuzeyler.png)

## Sonuçlar

| Ölçü | Bulanık | Keskin kurallar |
|---|---|---|
| Tek adımda en büyük puan sıçraması | 1–3 | 22–41 |
| 562 oyuncuya verilen farklı puan sayısı | 255 | 5 |
| Küçük ölçüm hatasında puanın 10'dan fazla değiştiği deneme | %1,5 | %8,9 |
| Yeni kulüpte forma şansını ayırma (sportif değer, AUC) | 0,58 | 0,58 |

![Tek girdi taranırken üç yöntemin puanı](docs/figures/deney_sicrama.png)

- Bulanık sistemin üstünlüğü **tahmin isabetinde değil**, kararın kararlılığında,
  çözünürlüğünde ve açıklanabilirliğindedir. Öngörü gücü yöntemden çok girdilerden
  (en çok istikrardan) gelir.
- **Ek analiz** ([ADR 0005](docs/adr/0005-uc-yillik-performans-ek-analizi.md)):
  Performansı 3 yıldan hesaplamak "Kesinlikle Al" tavsiyesinin başarısızlık oranını
  düşürmedi; forma şansını ayırma gücünü biraz artırdı (AUC 0,58 → 0,61).
- **Makine öğrenmesi kıyası** ([ADR 0006](docs/adr/0006-makine-ogrenmesi-kiyasi.md)):
  Aynı girdilerle ayarsız lojistik regresyon ve rastgele orman, çapraz doğrulamada
  bulanık sistemden daha iyi öngördü (AUC 0,70'e karşı 0,58), ama sinyal yine zayıf.
- Hiçbir eşik, ağırlık ya da üyelik fonksiyonu deney sonuçlarına göre ayarlanmadı.

Bütün deneylerin ayrıntılı sonuçları: [docs/deney_sonuclari.md](docs/deney_sonuclari.md).

## Hızlı başlangıç

[uv](https://docs.astral.sh/uv/) gerekir. İşlenmiş veri seti depoda olduğu için
ham veriyi indirmeden her şey çalışır.

```bash
git clone https://github.com/serdarkafali/futbol-transfer-bulanik-mantik.git
cd futbol-transfer-bulanik-mantik
uv sync

uv run transfer-fuzzy-demo          # beş örnek senaryoyu değerlendir
uv run transfer-fuzzy-ui            # arayüz: http://localhost:8501
uv run transfer-fuzzy-experiments   # bütün deneyler → docs/ (~5 dk)
uv run pytest                       # 101 test
uv run ruff check . && uv run mypy  # kod kalitesi
```

### Veriyi baştan üretmek (isteğe bağlı)

Kaggle'daki [davidcariboo/player-scores](https://www.kaggle.com/datasets/davidcariboo/player-scores)
veri setini (Transfermarkt kaynaklı, CC0) indirip `data/raw/` klasörüne açın ve
`uv run transfer-fuzzy-build-data` çalıştırın. Komut `data/processed/` altındaki
iki dosyayı yeniden üretir: 562 transferin girdileri ve sonuç etiketleri
(`transfers.csv`) ile veriden hesaplanan lig katsayıları (`league_coefficients.csv`).
Veri hazırlama kararları: [ADR 0002](docs/adr/0002-veri-seti.md).

## Arayüz

Streamlit ile yapılan arayüzde dört sayfa var ([ADR 0004](docs/adr/0004-arayuz.md)):

- **Oyuncu Değerlendir:** Scout bilgileri ya da doğrudan dört girdi → tavsiye,
  puanlar, ateşlenen kurallar ve adım adım Mamdani çıkarımı
- **Kıyasla:** 2–4 oyuncu yan yana, puan ve milyon euro başına puan
- **Gerçek Transferler:** 562 transferin puanı, tavsiyesi ve gerçekte ne olduğu
- **Deney Sonuçları:** Bütün deneylerin tablo ve grafikleri

## Proje yapısı

```
src/transfer_fuzzy/
├── variables.py      # değişkenler ve üyelik fonksiyonları (tek tanım yeri)
├── rules.py          # üç kural tablosu (46 kural)
├── system.py         # hiyerarşik Mamdani motoru ve açıklama
├── decision.py       # parlama riski ve puan → tavsiye
├── inputs.py         # ham oyuncu bilgisi → dört girdi (lig katsayısı, dakika ve bütçe oranı)
├── cli.py, examples.py, plots.py
├── data/             # DuckDB veri hattı ve sonuç etiketleri
├── experiments/      # kıyas yöntemleri, ölçüler, D1–D12 deneyleri
└── ui/               # Streamlit arayüzü
tests/                # 101 test
docs/adr/             # mimari karar kayıtları (ADR 0001–0006)
docs/figures/         # üretilen grafikler
data/processed/       # işlenmiş veri seti (562 transfer)
rapor/                # proje raporu (PDF ve Word)
```

## Mimari kararlar

| ADR | Konu |
|---|---|
| [0001](docs/adr/0001-hiyerarsik-mamdani.md) | Neden hiyerarşik Mamdani (Sugeno, ağırlıklı ortalama, keskin kurallar, ML yerine) |
| [0002](docs/adr/0002-veri-seti.md) | Veri seti, zaman pencereleri, lig katsayıları, gerçek oyuncularla bulunan veri hataları |
| [0003](docs/adr/0003-mamdani-motoru-ve-deneyler.md) | Kendi Mamdani motoru ve deney tasarımı |
| [0004](docs/adr/0004-arayuz.md) | Arayüz için Streamlit |
| [0005](docs/adr/0005-uc-yillik-performans-ek-analizi.md) | Ek analiz: 3 yıllık performans |
| [0006](docs/adr/0006-makine-ogrenmesi-kiyasi.md) | Makine öğrenmesi kıyası |

## Sınırlar

- Açık veride yalnızca gol ve asist olduğu için gerçek veriyle deney hücum
  oyuncularıyla sınırlı kaldı.
- Kulüp bütçeleri ve maaşlar açık veride yok; bütçe kadro değerinin %10'u kabul
  edildi ve tavsiyeler bu varsayıma duyarlı.
- Takım uyumu ve sakatlık geçmişi modelde yok.

## Lisans

Kod [MIT lisansı](LICENSE) ile açıktır. Veri, Transfermarkt kaynaklı
[transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets)
projesinden (CC0) türetilmiştir.

**Serdar Kafalı** · [github.com/serdarkafali](https://github.com/serdarkafali)
