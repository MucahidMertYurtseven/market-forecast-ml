# API Testi

API uçları Postman veya `curl` ile denenebilir. Uygulama çalışırken
`http://localhost:5000` adresini kullanın.

## Postman

1. Postman'i açın ve **Import** ile `docs/postman_collection.json` dosyasını yükleyin.
2. Koleksiyondaki `baseUrl` değişkeni varsayılan olarak `http://localhost:5000`'dir.
3. Önce **Auth → Login** isteğini çalıştırın. Postman oturum cookie'sini kendisi saklar.
4. Ardından sırasıyla diğer istekleri çalıştırabilirsiniz:
   - `Universe → List symbols`
   - `Watchlist → Get watchlist`
   - `Market Data → Daily bars`
   - `Predictions → Latest forecast`
   - `Sync → Sync and forecast`

`Sync and forecast` isteği geçmiş veriyi indirip modeli eğittiği için 20–60 saniye sürebilir.

## curl

```bash
# Giriş yap ve cookie'yi sakla
curl -i -c cookies.txt -X POST http://localhost:5000/login \
  -d 'username=demo&password=demo123'

# Sembol listesini al
curl -s -b cookies.txt http://localhost:5000/api/universe

# Veriyi indir, modeli eğit ve tahmin üret
curl -i -b cookies.txt -X POST http://localhost:5000/api/sync \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"THYAO.IS"}'

# Son 365 günü oku
curl -s -b cookies.txt 'http://localhost:5000/api/market-data/THYAO.IS?limit=365'

# Grafiği PNG olarak indir
curl -s -b cookies.txt 'http://localhost:5000/api/chart/THYAO.IS' -o chart.png

# Tahmin geçmişini oku
curl -s -b cookies.txt 'http://localhost:5000/api/predictions/THYAO.IS'
```

## Uç Noktalar

| Metot | Uç Nokta | Açıklama |
|---|---|---|
| `POST` | `/login` | Oturum açma (form) |
| `POST` | `/register` | Kayıt (form) |
| `POST` | `/logout` | Oturum kapatma |
| `GET` | `/api/health` | Sağlık kontrolü |
| `GET` | `/api/universe` | 101 BIST100 sembolü |
| `GET` | `/api/watchlist` | Takip listesi |
| `POST` | `/api/watchlist` | Takip listesine ekleme |
| `DELETE` | `/api/watchlist/<symbol>` | Takip listesinden çıkarma |
| `POST` | `/api/sync` | Veri indirme + eğitim + tahmin |
| `GET` | `/api/market-data/<symbol>` | OHLCV verisi |
| `GET` | `/api/chart/<symbol>` | matplotlib PNG grafiği |
| `GET` | `/api/predictions/<symbol>` | Tahmin, metrikler ve geçmiş |
