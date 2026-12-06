# BIST100 Hisse Yön Tahmin Uygulaması

Borsa İstanbul (BIST 100) hisseleri için Yahoo Finance (`yfinance`) üzerinden günlük piyasa verilerini çeken, teknik indikatörleri hesaplayarak **Random Forest** sınıflandırıcısı ile bir sonraki işlem gününün fiyat yönünü (`Up` / `Down` / `Neutral`) tahmin eden web tabanlı analiz uygulamasıdır.

> **Yasal Uyarı:** Bu proje yalnızca eğitim ve portfolyo amaçlıdır. Yatırım tavsiyesi değildir; tahminler gerçek alım-satım kararları için kullanılmamalıdır.

## Temel Özellikler

- **BIST 100 Odaklı Veri Yapısı:** `XU100.IS` endeksi ve BIST 100 kapsamında yer alan 100 hisse senedi (toplam 101 sembol) desteklenir.
- **Kullanıcı Hesapları ve Kişisel Takip Listesi (Watchlist):** Flask oturum yönetimi (`session`) ve `werkzeug.security` şifre hashleme ile kayıt/giriş sistemi bulunur. Her kullanıcı kendi takip listesini PostgreSQL üzerinde saklayabilir.
- **Artımlı Günlük Veri Senkronizasyonu:** Günlük (`1d`) açılış, en yüksek, en düşük, kapanış ve hacim (OHLCV) verileri çekilerek tekrarlı kayıt oluşmadan veritabanına kaydedilir.
- **Makine Öğrenmesi Modeli:** Geçmişten geleceğe veri sızıntısı (data leakage) olmayacak şekilde kronolojik `%80 eğitim / %20 test` ayrımıyla `RandomForestClassifier` eğitilir. Modelin güven oranı (`Confidence`) `%55` ve altındaysa tahmin kararsız bölge olarak `Neutral` etiketiyle gösterilir.
- **Etkileşimli Grafik ve Tahmin Geçmişi:** Son 365 işlem gününe ait kapanış fiyat grafiği, hisse arama/filtreleme ve geçmiş tahmin kayıtları tek ekranda sunulur.

## Kullanılan Teknolojiler

| Katman | Teknoloji |
| :--- | :--- |
| **Backend** | Python 3.11, Flask, Gunicorn |
| **Veritabanı** | PostgreSQL 16 |
| **Makine Öğrenmesi & Veri** | scikit-learn, pandas, NumPy, yfinance |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript, Chart.js |
| **Altyapı** | Docker, Docker Compose |

## Proje Yapısı

```text
├── backend/
│   ├── app.py                 # Flask rotaları ve REST API uçları
│   ├── auth.py                # Oturum yönetimi ve kullanıcı watchlist işlemleri
│   ├── config.py              # Ortam değişkenleri ve uygulama ayarları
│   ├── db.py                  # PostgreSQL bağlantı ve şema başlatma yardımcıları
│   ├── data_loader.py         # Yahoo Finance veri çekme ve güncelleme modülü
│   ├── market_universe.py     # BIST 100 sembol ve şirket listesi
│   ├── market_calendar.py     # Bir sonraki işlem günü (hafta içi) hesaplaması
│   ├── ml_pipeline.py         # Teknik indikatörler, model eğitimi ve tahmin
│   ├── templates/             # Giriş, kayıt ve ana panel HTML şablonları
│   ├── static/                # CSS ve JavaScript dosyaları
│   └── tests/                 # Pytest birim testleri
├── database/
│   ├── schema.sql             # Veritabanı tabloları, indeksler ve kısıtlar
│   └── seed.sql               # Başlangıç BIST 100 varlık kayıtları
├── docker-compose.yml         # Uygulama ve PostgreSQL servis tanımları
├── .env.example               # Örnek ortam değişkenleri şablonu
└── README.md
```

## Kurulum ve Çalıştırma

1. **Projeyi indirin ve ortam dosyasını oluşturun:**
   ```bash
   git clone [https://github.com/MucahidMertYUrtseven/market-forecast-ml.git](https://github.com/MucahidMertYUrtseven/market-forecast-ml.git)
   cd market-forecast-ml
   cp .env.example .env
