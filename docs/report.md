# BIST100 Hisse Yön Tahmin Uygulaması

**Ders:** Veri Tabanı Yönetimi
**Proje Başlığı:** Veritabanı ve Makine Öğrenmesi Entegrasyonu ile BIST100 Yön Tahmini
**Ad Soyad:** ……………………………………………
**Numara:** ……………………………………………
**Tarih:** Aralık 2026

## Özet

Bu projede Borsa İstanbul (BIST 100) hisseleri için günlük fiyat yönü tahmini yapan bir
veritabanı–makine öğrenmesi uygulaması geliştirilmiştir. Yahoo Finance üzerinden çekilen
günlük OHLCV verileri PostgreSQL 16 veritabanına kaydedilmekte, model eğitimi için veriler
doğrudan SQL sorgularıyla veritabanından okunmaktadır. 10 teknik gösterge üzerinden
`RandomForestClassifier` eğitilmiş; accuracy, precision, recall ve F1-score değerleri
`model_runs` tablosuna yazılmıştır. Üretilen tahmin `predictions` tablosuna kaydedilmekte ve
Flask tabanlı web arayüzünde grafik, metrik ve geçmiş tahminler olarak gösterilmektedir.
Gerçekleşen fiyat bir sonraki senkronizasyonda tahmin kaydına işlenir; böylece geçmiş
tahminlerin doğru mu yanlış mı olduğu arayüzde görülebilir.

Veritabanı tarafında yalnızca tablo oluşturmakla kalınmamış; birincil anahtarlar, yabancı
anahtarlar, benzersizlik kısıtları, `CHECK` kısıtları ve indeksler tanımlanmıştır. BIST100
sembollerinin tamamı `assets` tablosunda tutulur; kullanıcı takip listesi `assets` tablosuna
yabancı anahtarla bağlıdır. Tahminlerin model koşularıyla tutarlı olması bileşik yabancı
anahtar ile garanti edilir. Gerçekleşen kapanış fiyatı da tahmin kaydında saklanır.

Test sonuçları günlük yön tahmininin rastgele tahmine yakın olduğunu göstermektedir
(accuracy yaklaşık %53, F1 yaklaşık %51). Projenin asıl amacı yüksek başarı elde etmek değil,
veritabanı ile makine öğrenmesi arasındaki iki yönlü veri akışını uçtan uca göstermektir.

## 1. Giriş

### 1.1 Problem Tanımı

Finansal piyasalarda fiyat hareketlerini tahmin etmek yaygın bir veri analitiği problemidir.
Bu projede şu soru ele alınmıştır: **Geçmiş fiyat ve hacim verilerinden yararlanarak bir
hissenin bir sonraki işlem gününde yukarı mı yoksa aşağı mı kapanacağı tahmin edilebilir mi?**

Yalnızca bir model eğitmek yerine verinin veritabanında nasıl saklandığı, model için nasıl
sorgulandığı ve model çıktısının tekrar veritabanına nasıl yazıldığı bir bütün olarak
gösterilmek istenmiştir.

### 1.2 Neden PostgreSQL?

- Fiyat verisi düzenli ve tekrarlayan bir yapıya sahiptir (her gün için bir satır).
- Aynı hisse ve tarih için ikinci kaydı engelleyen benzersizlik kısıtı gerekir.
- Tarih aralığı sorguları indekslerle hızlı çalışır.
- Tablolar arasında yabancı anahtar ilişkileri kurulabilir.
- `NUMERIC` tipiyle fiyat hassasiyeti korunur.
- `TIMESTAMPTZ` ile tüm zamanlar UTC olarak tutulur.

### 1.3 Teknik Soru

> "PostgreSQL üzerinde saklanan günlük OHLCV verisi ve teknik göstergeler kullanılarak
> eğitilen bir Random Forest sınıflandırıcısı, bir sonraki günün yönünü rastgele tahminden
> daha iyi tahmin edebilir mi?"

Bu soru raporun sonunda metrikler ve dürüst bir değerlendirmeyle cevaplanmaktadır.

## 2. Sistem Mimarisi

Uygulama üç katmandan oluşur:

1. **Sunum katmanı:** HTML/CSS/JavaScript arayüzü ve matplotlib ile üretilen fiyat grafiği.
2. **Uygulama katmanı:** Flask + Gunicorn REST API, kimlik doğrulama, veri çekme ve model
   eğitimi.
3. **Veri katmanı:** PostgreSQL 16 veritabanı.

![Sistem mimarisi](diagrams/architecture.png)

Diyagram kaynağı: [`diagrams/architecture.mmd`](diagrams/architecture.mmd)

### 2.1 Bileşenler

| Bileşen | Görevi | İletişim |
|---|---|---|
| Tarayıcı | Arayüz, grafik, form işlemleri | HTTP :5000 |
| Flask / Gunicorn | REST API, oturum yönetimi | HTTP, psycopg2 |
| PostgreSQL 16 | Kalıcı veri ve model metrikleri | TCP :5432 |
| Yahoo Finance | Günlük OHLCV kaynağı | HTTPS |

### 2.2 Veri Akışı

1. Kullanıcı giriş yapar ve oturum cookie'si oluşturulur.
2. Kullanıcı bir sembol seçer ve **Sync & forecast** butonuna basar.
3. `yfinance` üzerinden günlük veriler indirilir.
4. Veriler `ohlcv_data` tablosuna `INSERT ... ON CONFLICT` ile yazılır.
5. Daha önce yapılmış tahminlerin gerçekleşen getirisi ve kapanış fiyatı
   `actual_pct_change` / `actual_close` alanlarına doldurulur.
6. Veritabanından okunan geçmiş verilerle özellikler hesaplanır ve model eğitilir.
7. Metrikler `model_runs`, tahmin `predictions` tablosuna yazılır.
8. API grafik ve tahmin verilerini arayüze döndürür.

![Uçtan uca iş akışı](diagrams/workflow.png)

Diyagram kaynağı: [`diagrams/workflow.mmd`](diagrams/workflow.mmd)

Sistem Docker Compose ile **tek makinede** çalışır. İki servis vardır: `postgres_db` ve
`flask_app`. Bileşenler ayrı container'larda olduğu için mimari mantıksal olarak katmanlıdır.

## 3. Veritabanı Tasarımı

Veritabanı altı ilişkisel tablodan oluşur. Şema `database/schema.sql` dosyasında tanımlıdır
ve uygulama başlarken uygulanır. BIST100 sembollerinin tamamı `backend/market_universe.py`
içindeki listeden `assets` tablosuna eklenir.

![ER diyagramı](diagrams/er_diagram.png)

Diyagram kaynağı: [`diagrams/er_diagram.mmd`](diagrams/er_diagram.mmd)

### 3.1 Tablolar

| Tablo | Amaç | Önemli Alanlar |
|---|---|---|
| `assets` | Takip edilen semboller | `symbol` (benzersiz), `name`, `asset_type` |
| `ohlcv_data` | Günlük fiyat/hacim barları | `asset_id`, `timeframe`, `timestamp`, OHLCV |
| `model_runs` | Her eğitimin metrikleri | `accuracy`, `precision_score`, `recall_score`, `f1_score` |
| `predictions` | Üretilen tahminler | `base_timestamp`, `target_timestamp`, `predicted_direction`, `actual_close` |
| `users` | Kullanıcı hesapları | `username`, `password_hash` |
| `user_watchlist` | Kullanıcı takip listesi | `(user_id, symbol)` bileşik anahtar |

### 3.2 Kısıtlar ve İlişkiler

- Fiyatlar `NUMERIC(20, 8)`, metrikler `DOUBLE PRECISION` ile tutulur.
- Tüm zamanlar `TIMESTAMPTZ` ve UTC olarak saklanır.
- `assets.asset_type` yalnızca `stock` veya `index` olabilir.
- `ohlcv_data` üzerinde `(asset_id, timeframe, timestamp)` benzersizlik kısıtı vardır.
- `ohlcv_data` için `high >= low`, `high >= open`, `high >= close`, `low <= open`,
  `low <= close` kontrolleri vardır.
- `predictions` üzerinde `(asset_id, timeframe, base_timestamp)` benzersizdir.
- `predicted_direction` yalnızca 0 veya 1 olabilir; olasılıklar 0–1 aralığındadır.
- `model_runs` metrikleri 0–1 aralığında olmak zorundadır.
- `predictions` içindeki `(model_run_id, asset_id, timeframe)` üçlüsü,
  `model_runs(id, asset_id, timeframe)` üçlüsüne bileşik yabancı anahtarla bağlıdır.
  Böylece bir tahmin, başka bir hissenin model koşusuna bağlanamaz.
- `user_watchlist.symbol`, `assets(symbol)` alanına yabancı anahtarla bağlıdır.
  Geçersiz bir sembol veritabanı seviyesinde reddedilir.
- Bir `asset` → çok `ohlcv_data`, `model_runs` ve `predictions`.
- Bir `model_run` → çok `predictions`; bir `user` → çok `user_watchlist`.

### 3.3 İndeksler

| İndeks | Amaç |
|---|---|
| `ohlcv_bar_unique` (unique constraint indeksi) | Aynı barı engellemek ve son N günü hızlı okumak |
| `model_runs_identity_unique` | Bileşik yabancı anahtarın hedefi |
| `idx_model_runs_asset_timeframe_trained` | Bir hissenin son modelini bulmak |
| `idx_predictions_asset_timeframe_created` | Tahmin geçmişini listeleme |
| `idx_user_watchlist_user_created` | Takip listesini hızlı okumak |

`ohlcv_data` için ayrıca `(asset_id, timeframe, timestamp DESC)` indeksi **kullanılmaz**.
Çünkü `(asset_id, timeframe, timestamp)` benzersizlik kısıtı zaten bir B-tree indeksi
oluşturur; PostgreSQL bu indeksi geriye doğru tarayarak `ORDER BY timestamp DESC` sorgusunu
karşılayabilir. Gereksiz ikinci indeks yazma maliyetini artırırdı.

### 3.4 Normalizasyon

Tablolar büyük ölçüde **3. Normal Form (3NF)**'a uygundur: her tablonun birincil anahtarı
vardır, anahtar dışındaki alanlar anahtara bağlıdır ve hisse adı `ohlcv_data` içinde
tekrarlanmaz.

Bununla birlikte iki bilinçli tekrar vardır:

1. `predictions.asset_id` ve `predictions.timeframe`, `model_runs` içinde de bulunur.
   Bu tekrar, tahmin sorgularını hızlandırmak için tutulmuştur. Tutarlılık, bileşik yabancı
   anahtar ile garanti edilir.
2. `model_runs.feature_columns` ve `hyperparameters` alanları `JSONB` olarak saklanır.
   Bu alanlar deney metadata'sıdır; ilişkisel tabloya açmak sorguları gereksiz yere
   karmaşıklaştırırdı. Bu nedenle esneklik için `JSONB` tercih edilmiştir.

Bu nedenle raporda "her tablo kusursuz 3NF" demek yerine, "3NF'ye yakın; iki bilinçli
denormalizasyon var" demek daha doğrudur.

## 4. Veri Akışı ve Model Entegrasyonu

### 4.1 Verinin Saklanması ve Çekilmesi

Ham veri `ohlcv_data` tablosunda, her hisse ve tarih için tek satır olacak şekilde saklanır.
Sembol bilgisi `assets`, model metrikleri `model_runs`, tahminler `predictions` tablosundadır.
Model eğitimi için veri CSV'den değil, doğrudan SQL ile okunur:

```sql
SELECT timestamp, open, high, low, close, volume
FROM ohlcv_data
WHERE asset_id = %s AND timeframe = '1d'
ORDER BY timestamp ASC;
```

Bu sorgu `backend/data_loader.py` içindeki `load_ohlcv_frame()` fonksiyonunda çalıştırılır.
Veri çekilirken `auto_adjust=True` kullanılır; yani temettü ve bölünme düzeltmeleri fiyatlara
yansıtılır. Sonraki senkronizasyonlarda son 7 gün tekrar çekilir; böylece Yahoo Finance'in
geriye dönük bar düzeltmeleri de yakalanır.

### 4.2 `INSERT ... ON CONFLICT` (UPSERT) Nedir?

Aynı hisse, periyot ve tarih için ikinci bir satır eklenmemesi gerekir. Bunu
`ohlcv_bar_unique` benzersizlik kısıtı sağlar. Veri tekrar çekildiğinde ise şu sorgu
kullanılır:

```sql
INSERT INTO ohlcv_data (asset_id, timeframe, timestamp, open, high, low, close, volume)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (asset_id, timeframe, timestamp)
DO UPDATE SET
    open = EXCLUDED.open,
    high = EXCLUDED.high,
    low = EXCLUDED.low,
    close = EXCLUDED.close,
    volume = EXCLUDED.volume;
```

- `ON CONFLICT` → "çakışma olursa şunu yap".
- `DO UPDATE` → "varsa güncelle".
- `EXCLUDED` → "eklemeye çalıştığın yeni satır".
- Kısaca: **varsa güncelle, yoksa ekle**. Buna `UPSERT` denir.

`user_watchlist` tarafında ise `ON CONFLICT (user_id, symbol) DO NOTHING` kullanılır:
aynı hisse takip listesine ikinci kez eklenmez.

### 4.3 Veri Ön İşleme

Eksik OHLC satırları, sıfır/negatif kapanışlar ve yinelenen zaman damgaları temizlenir.
Hacim eksikse 0 kabul edilir. Günlük barlar borsanın yerel takvim tarihine göre `00:00 UTC`'ye
sabitlenir. Ardından 10 teknik gösterge hesaplanır ve ilk ısınma satırları atılır.

### 4.4 Algoritma, Eğitim ve Test

`RandomForestClassifier` (scikit-learn) kullanılmıştır. Veri kronolojik olarak **%80 eğitim /
%20 test** şeklinde ayrılır; karıştırma yapılmaz. Bu, gelecekten geçmişe veri sızıntısını
önler. Test kümesi üzerinde accuracy, precision, recall ve F1 hesaplanır. Canlı tahmin için
model tüm etiketli satırlar üzerinde yeniden eğitilir; raporlanan metrikler yine test
kümesinden gelir.

### 4.5 Çıktının Kaydedilmesi ve Gösterilmesi

Tahmin `predictions`, metrikler `model_runs` tablosuna yazılır. Flask API bu kayıtları okur;
arayüz son kapanış, yön, güven, F1 skoru, grafik ve geçmiş tahminleri gösterir. Bir sonraki
senkronizasyonda `backfill_actual_changes` her tahmin için base barını ve ondan sonraki ilk
barı SQL ile okur; gerçekleşen getiriyi Python'da hesaplayıp `actual_pct_change` ve
`actual_close` alanlarına yazar. Böylece geçmiş tahmin, OHLCV kaydı silinse bile gerçekleşen
fiyatı korur.

## 5. Uygulama ve Kurulum

### 5.1 Kurulum

Gereksinimler: Docker, Docker Compose, ilk veri çekimi için internet ve boş `5000` / `5432`
portları.

```bash
git clone https://github.com/MucahidMertYurtseven/market-forecast-ml.git
cd market-forecast-ml
cp .env.example .env
# .env içindeki DB_PASSWORD ve SECRET_KEY değerlerini düzenleyin
docker compose up -d --build
```

Uygulama başlarken şema uygulanır, BIST100 sembolleri `assets` tablosuna eklenir ve
`demo` / `demo123` hesabı oluşturulur. Ardından <http://localhost:5000> adresine gidilir.

### 5.2 Sürümler ve API

| Yazılım | Sürüm |
|---|---|
| Python | 3.11 |
| Flask | 3.x |
| PostgreSQL | 16 |
| scikit-learn | 1.5+ |
| matplotlib | 3.8+ |

| Metot | Uç Nokta | Açıklama |
|---|---|---|
| `POST` | `/login`, `/register`, `/logout` | Oturum işlemleri |
| `GET` | `/api/universe` | 101 sembol |
| `GET` / `POST` / `DELETE` | `/api/watchlist` | Takip listesi |
| `POST` | `/api/sync` | Veri çekme + eğitim + tahmin |
| `GET` | `/api/market-data/<symbol>` | OHLCV verisi |
| `GET` | `/api/chart/<symbol>` | matplotlib PNG grafiği |
| `GET` | `/api/predictions/<symbol>` | Tahmin, metrikler ve geçmiş |

### 5.3 Testler

```bash
docker compose run --rm flask_app pytest -q
```

Toplam **39 test** vardır. Testler dört gruba ayrılır:

| Test dosyası | Kapsam |
|---|---|
| `test_app.py` | Giriş/kayıt, watchlist API, serializer, grafik, JSON hata yanıtları |
| `test_database.py` | Benzersizlik, `ON CONFLICT`, FK, cascade, `CHECK`, backfill |
| `test_data_loader.py` | Sembol doğrulama, timeframe doğrulama |
| `test_ml_pipeline.py` | Feature üretimi, hedef değişken, RSI, neutral eşiği |
| `test_market_calendar.py` | Hafta sonu sonrası hedef tarih hesabı |
| `test_market_universe.py` | 100 hisse + endeks listesi ve metadata |

`test_database.py` testleri her testte transaction açar ve sonunda `ROLLBACK` yapar; yani
geliştirme veritabanındaki kayıtları kalıcı olarak değiştirmez. API istekleri ayrıca Postman
koleksiyonu ile elle denenebilir: [`postman_collection.json`](postman_collection.json).

## 6. Makine Öğrenmesi

### 6.1 Özellikler

Toplam **10 özellik** kullanılmıştır:

| Grup | Özellikler | Formül / açıklama |
|---|---|---|
| Geçmiş getiriler | `ret_1`, `ret_5`, `ret_10` | `close.pct_change(n)` |
| SMA oranları | `sma_5_ratio`, `sma_20_ratio` | `close / SMA(n) - 1` |
| RSI | `rsi_14` | 14 periyotluk Wilder RSI, 0–100 |
| MACD | `macd_hist_norm` | `(MACD - sinyal) / close` |
| Bollinger | `bb_percent` | `(close - alt bant) / (üst bant - alt bant)` |
| Volatilite | `atr_pct` | `ATR(14) / close` |
| Hacim | `volume_sma_20_ratio` | `volume / 20 günlük hacim ortalaması` |

Tüm göstergeler yalnızca geçmişe bakar; gelecekten veri sızıntısı yoktur. Özellik sayısını
10'da tuttum; amaç daha fazla gösterge eklemek yerine her özelliğin ne yaptığını açıklayabilmek
ve modeli gereksiz karmaşıklıktan uzak tutmaktır.

### 6.2 Hedef Değişken

```text
next_close        = close.shift(-1)
target_pct_change = next_close / close - 1
target_direction  = 1 if target_pct_change > 0 else 0
```

### 6.3 Model Parametreleri

```python
RandomForestClassifier(
    n_estimators=300,
    max_depth=8,
    min_samples_leaf=5,
    class_weight="balanced",
    random_state=42,
)
```

`n_estimators=300` daha stabil bir topluluk modeli verir; `max_depth=8` ve
`min_samples_leaf=5` aşırı öğrenmeyi sınırlar. `class_weight="balanced"` up/down
sınıflarındaki dengesizliği azaltmak için kullanılmıştır. `NEUTRAL_CONFIDENCE_MAX = 0.55`
ise %55'in altındaki güvenleri "neutral" göstermek için seçilmiş bir eşiktir; kesin bir
bilimsel sınır değil, arayüzde temkinli göstermek için kullanılan bir tercihtir.

### 6.4 Metrikler ve Yorum

Örnek çalıştırmalarda test sonuçları:

| Metrik | Yaklaşık değer |
|---|---|
| Accuracy | 0.53 |
| Precision | 0.54 |
| Recall | 0.50 |
| F1-score | 0.51 |

| Sembol | Accuracy | F1-score |
|---|---|---|
| XU100.IS | 0.5466 | 0.5353 |
| ASELS.IS | 0.5529 | 0.5852 |
| THYAO.IS | 0.5349 | 0.4160 |
| AKBNK.IS | 0.5050 | 0.5060 |

- **Accuracy** = doğru tahmin / toplam tahmin.
- **Precision** = "Up" denildiğinde bunların ne kadarı gerçekten "Up"?
- **Recall** = gerçek "Up"ların ne kadarı yakalandı?
- **F1** = precision ve recall'un harmonik ortalaması.

Sınıflar dengesiz olduğunda F1, accuracy'den daha bilgilendiricidir. Arayüzde ana metrik
olarak **F1** gösterilir; accuracy veritabanında saklanır.

İkili yön tahmininde rastgele baseline **%50**'dir. Elde edilen ~%53 accuracy, modelin
rastgele tahminden belirgin biçimde iyi olmadığını gösterir. Günlük fiyat hareketleri büyük
ölçüde rastgele yürüyüşe yakındır ve tek bir kronolojik ayrım şansa açıktır. Bu bir
başarısızlık değil, problemin doğasıdır; projenin asıl katkısı uçtan uca entegrasyondur.

### 6.5 Sınırlamalar

- BIST resmî tatilleri modellenmez; yalnızca hafta sonu atlanır. Hedef tarih bir tahmindir,
  gerçek sonraki bar `backfill_actual_changes` ile düzeltilir.
- Tek bir kronolojik %80/%20 ayrımı kullanılır; walk-forward doğrulama yoktur.
- İşlem maliyetleri, kayma (slippage) ve likidite modellenmez.
- `yfinance` resmî olmayan bir arayüz olduğu için veri kaynağı riski vardır.
- BIST100 listesi `BIST100_AS_OF` tarihine göre kod içinde tutulur; endeks dönemsel olarak
  değiştiğinde `backend/market_universe.py` güncellenmelidir.
- Aynı `base_timestamp` için yapılan yeni tahmin, `ON CONFLICT` ile önceki tahmini günceller.
  Bu nedenle `predictions` tablosu aynı gün için tam bir deneme geçmişi değil, güncel
  tahmin kaydıdır.

## 7. Veri Yapısının Performansa Etkisi

| Konu | İlişkisel (PostgreSQL) | Doküman (MongoDB) |
|---|---|---|
| Şema | Katı, kısıtlarla korunur | Esnek |
| Tekrarlı kayıt engeli | Benzersizlik kısıtı | Uygulama tarafında |
| Tarih aralığı sorgusu | İndeksli aralık taraması | Dizi içinde arama |
| Çoklu tablo ilişkisi | JOIN ile güçlü | Gömülü doküman veya `$lookup` |

Bu tablo teorik bir karşılaştırmadır; projede MongoDB ile ayrı bir uygulama denenmemiştir.
Her hisse için binlerce satır ve sık tarih aralığı sorgusu olduğu için ilişkisel model daha
uygundur.

`ohlcv_data` üzerindeki benzersizlik kısıtı aynı zamanda bir indeks oluşturur. Son 365 günü
okuyan sorgunun planı şu şekildedir:

```text
Limit  (cost=4.94..707.73 rows=365 width=47) (actual time=0.485..9.106 rows=365 loops=1)
  Buffers: shared hit=19
  InitPlan 1 (returns $0)
    ->  Seq Scan on assets  (cost=0.00..4.53 rows=1 width=8) (actual time=0.045..0.079 rows=1 loops=1)
          Filter: ((symbol)::text = 'THYAO.IS'::text)
          Rows Removed by Filter: 100
          Buffers: shared hit=2
  ->  Index Scan Backward using ohlcv_bar_unique on ohlcv_data
        (cost=0.41..4498.27 rows=2336 width=47) (actual time=0.481..8.632 rows=365 loops=1)
        Index Cond: ((asset_id = $0) AND ((timeframe)::text = '1d'::text))
        Buffers: shared hit=19
Planning Time: 19.887 ms
Execution Time: 9.733 ms
```

Plana göre PostgreSQL, `ohlcv_bar_unique` indeksini geriye doğru tarayarak 365 satırı
okumuştur; tüm tabloyu taramamıştır. Ayrı bir `(asset_id, timeframe, timestamp DESC)`
indeksi eklemek gereksiz olurdu.

## 8. Sonuç ve Değerlendirme

**Güçlü yönler:** Veri gerçekten veritabanından okunuyor (CSV kullanılmıyor); model çıktısı
tekrar veritabanına yazılıyor; birincil anahtar, yabancı anahtar, benzersizlik ve `CHECK`
kısıtlarıyla veri bütünlüğü sağlanıyor; `ON CONFLICT` ile tekrarlı kayıt engelleniyor;
Docker ile tek komutta çalıştırılabiliyor; oturum tabanlı kullanıcı sistemi ve kişisel takip
listesi var; API ve veritabanı davranışları pytest ile doğrulanıyor.

**Zayıf yönler:** Günlük yön tahmini rastgele baseline'a çok yakın; tek bir kronolojik split
kullanılıyor; işlem maliyetleri ve kayma modellenmiyor; `yfinance` resmî olmayan bir arayüz
olduğu için veri kaynağı riski var; BIST tatilleri modellenmiyor; aynı gün yapılan yeni
tahmin önceki tahmini güncelliyor.

**Geliştirme önerileri:** Farklı eğitim/test oranları denemek, walk-forward doğrulama
eklemek, endeks getirisine göre normalize edilmiş özellikler eklemek ve daha uzun geçmiş
kullanmak.

## 9. Kaynakça

1. PostgreSQL Global Development Group. *PostgreSQL 16 Documentation*. https://www.postgresql.org/docs/16/
2. Pedregosa, F. et al. (2011). Scikit-learn: Machine Learning in Python. *JMLR*, 12, 2825–2830.
3. Breiman, L. (2001). Random Forests. *Machine Learning*, 45(1), 5–32.
4. Yahoo Finance. *yfinance* Python Library. https://pypi.org/project/yfinance/
5. Pallets Projects. *Flask Documentation*. https://flask.palletsprojects.com/
6. Matplotlib Development Team. *Matplotlib Documentation*. https://matplotlib.org/

## 10. Ekler

- **GitHub:** https://github.com/MucahidMertYurtseven/market-forecast-ml
- **Demo videosu:** ……………………………………………
- **Medium yazısı:** ……………………………………………
- **Diyagramlar:** `docs/diagrams/architecture.png`, `er_diagram.png`, `workflow.png`
- **Postman koleksiyonu:** [`postman_collection.json`](postman_collection.json)
