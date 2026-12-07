# BIST100 Hisse Yön Tahmin Uygulaması

Borsa İstanbul (BIST 100) hisseleri için Yahoo Finance (`yfinance`) üzerinden günlük piyasa
verilerini çeken, teknik göstergeleri hesaplayan ve **Random Forest** sınıflandırıcısı ile bir
sonraki işlem gününün yönünü (`Up` / `Down` / `Neutral`) tahmin eden web uygulaması.

> **Yasal Uyarı:** Bu proje yalnızca eğitim amaçlıdır. Yatırım tavsiyesi değildir.

## Özellikler

- **BIST 100 veri yapısı:** `XU100.IS` endeksi ve 100 hisse senedi desteklenir. Semboller
  arayüzde `.IS` olmadan gösterilir (`THYAO`); veritabanı ve API tarafında kanonik sembol
  (`THYAO.IS`) korunur.
- **Kullanıcı hesapları:** Flask oturum yönetimi ve `werkzeug.security` şifre hashleme ile
  kayıt/giriş. Her kullanıcının kendi takip listesi (watchlist) vardır.
- **Artımlı veri senkronizasyonu:** Günlük OHLCV verileri tekrarlı kayıt oluşmadan
  PostgreSQL'e yazılır. İlk senkronizasyon 10 yıllık geçmişi indirir; sonraki çalışmalar
  son 7 günü tekrar çekip `UPSERT` ile günceller.
- **Makine öğrenmesi:** Kronolojik `%80 eğitim / %20 test` ayrımıyla
  `RandomForestClassifier` eğitilir. Arayüzde ana metrik **F1 score**'dur; accuracy,
  precision ve recall veritabanında saklanır.
- **Veri bütünlüğü:** Birincil anahtarlar, yabancı anahtarlar, benzersizlik ve `CHECK`
  kısıtlarıyla korunur. Watchlist sembolleri `assets` tablosuna, tahminler ise model
  koşularına bileşik yabancı anahtarla bağlıdır.
- **Grafik ve tahmin geçmişi:** Son 365 işlem gününün kapanış grafiği sunucuda matplotlib
  ile üretilir; hisse arama ve geçmiş tahminler tek ekranda gösterilir. Geçmiş tablosunda
  `Actual Close` sütunu yer alır; doğru tahminler yeşil, yanlış tahminler kırmızı işaretlenir.

## Teknolojiler

| Katman | Teknoloji |
| :--- | :--- |
| Backend | Python 3.11, Flask, Gunicorn, matplotlib |
| Veritabanı | PostgreSQL 16 |
| Makine Öğrenmesi | scikit-learn, pandas, NumPy, yfinance |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Altyapı | Docker, Docker Compose |

## Proje Yapısı

```text
├── backend/
│   ├── app.py                 # Flask rotaları ve REST API
│   ├── auth.py                # Oturum ve watchlist işlemleri
│   ├── config.py              # Ortam değişkenleri
│   ├── db.py                  # PostgreSQL bağlantısı ve şema başlatma
│   ├── data_loader.py         # yfinance veri çekme ve UPSERT
│   ├── market_universe.py     # BIST 100 sembol listesi
│   ├── market_calendar.py     # Sonraki işlem günü hesabı
│   ├── ml_pipeline.py         # Özellikler, model eğitimi ve tahmin
│   ├── chart.py               # matplotlib ile fiyat grafiği
│   ├── templates/             # HTML şablonları
│   ├── static/                # CSS ve JavaScript
│   └── tests/                 # pytest testleri
├── database/
│   ├── schema.sql             # Tablolar, indeksler ve kısıtlar
│   └── seed.sql               # Başlangıç varlık kayıtları
├── docs/
│   ├── report.md              # Proje raporu
│   ├── postman_collection.json
│   ├── api_testing.md
│   └── diagrams/              # Mermaid kaynakları ve PNG çıktıları
├── docker-compose.yml
├── .env.example
└── README.md
```

## Kurulum

Docker dışında Python veya PostgreSQL kurmanıza gerek yoktur.

1. **Projeyi indirin ve ortam dosyasını oluşturun:**
   ```bash
   git clone https://github.com/MucahidMertYurtseven/market-forecast-ml.git
   cd market-forecast-ml
   cp .env.example .env
   ```

2. **Konteynerleri başlatın:**
   ```bash
   docker compose up -d --build
   ```
   İlk açılışta tablolar oluşturulur, BIST100 sembolleri `assets` tablosuna eklenir ve
   demo hesabı tanımlanır.

3. **Tarayıcıdan giriş yapın:** <http://localhost:5000>
   - Kullanıcı adı: `demo`
   - Şifre: `demo123`

4. **Tahmin üretin:** Bir sembol seçip **Sync & forecast** butonuna basın. İlk senkronizasyon
   geçmiş veriyi indirdiği için 20–60 saniye sürebilir.

## Testler

```bash
docker compose run --rm flask_app pytest -q
```

Testler; giriş/kayıt, takip listesi, sembol doğrulama, hedef tarih hesabı, özellik
mühendisliği, JSON serileştirme ve veritabanı kısıtlarını kapsar. Veritabanı testleri
transaction açıp `ROLLBACK` yaptığı için geliştirme verisini değiştirmez.

API isteklerini Postman ile denemek için
[`docs/postman_collection.json`](docs/postman_collection.json) dosyasını içe aktarın.
Ayrıntılar: [`docs/api_testing.md`](docs/api_testing.md).

## Dokümantasyon

- [Proje raporu](docs/report.md)
- [Mimari diyagram](docs/diagrams/architecture.png)
- [ER diyagramı](docs/diagrams/er_diagram.png)
- [Uçtan uca iş akışı](docs/diagrams/workflow.png)

## Demo ve Yayın

- **GitHub:** <https://github.com/MucahidMertYurtseven/market-forecast-ml>
- **Demo videosu:** yayınlandığında buraya eklenecek.
- **Medium yazısı:** yayınlandığında buraya eklenecek.
