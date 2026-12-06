# BIST100 Market Forecast

An end-to-end data science and web application focused on Borsa Istanbul. It downloads
OHLCV data from Yahoo Finance, stores it in PostgreSQL, engineers technical indicators,
trains Random Forest models for next-bar direction and return, and visualizes everything in
a light Chart.js dashboard.

> **Disclaimer:** This project is for educational and portfolio purposes only. It is not
> investment advice, and the forecasts are not intended for real trading decisions.

## Scope

The application is intentionally **BIST100-only**:

- All 100 current BIST100 constituents are allowed (`BIST100_AS_OF = 2026-12-04`), plus the
  `XU100.IS` index. That is 101 allowlisted symbols in total.
- The backend rejects US stocks, crypto, commodities and forex tickers with
  `400 validation_error`.
- The dashboard has a bookmarkable watchlist plus a searchable browse list covering every
  constituent. Assets are created on demand when first synced.

Borsa Istanbul reviews BIST100 membership quarterly. When the index changes, update
`backend/market_universe.py`, `database/seed.sql` and the tests together.

## Features

- On-demand `yfinance` ingestion for BIST100 stocks and the BIST100 index.
- Incremental synchronization with PostgreSQL `UPSERT` and duplicate protection.
- Daily (`1d`) and hourly (`1h`) timeframes.
- BIST-aware target timestamps using the `exchange-calendars` `XIST` calendar:
  - daily targets skip weekends and exchange holidays,
  - hourly targets move to the next valid BIST bar and jump to the next session open after
    the close.
- 26+ leakage-free features: returns, SMA/EMA ratios, RSI, MACD, MACD histogram, Bollinger
  Bands, ATR, volatility, volume dynamics, candle shape and intraday seasonality.
- Dual modeling per asset/timeframe:
  - `RandomForestClassifier` for next-bar direction (up/down),
  - `RandomForestRegressor` for next-bar percentage change.
- Chronological 80/20 holdout split; no random shuffling and no look-ahead leakage.
- Metrics persisted in PostgreSQL: accuracy, precision, recall, F1, RMSE, MAE, R².
- Realized returns backfilled automatically when the next bar arrives.
- Neutral presentation: classifier confidence at or below **55%** is shown as `Neutral`
  instead of a forced `Up`/`Down`. The raw model output is still returned by the API.
- Dark, focused dashboard with:
  - a bookmarkable watchlist stored in the browser plus search/browse across all 100 stocks,
  - last close, next direction, confidence and accuracy cards,
  - a collapsed "Model inputs" section with the latest RSI/MACD values,
  - a single line/candlestick price chart,
  - SMA 20/50, EMA 12 and Bollinger overlays,
  - preferences persisted in `localStorage`, all chart times in UTC.
- Docker Compose stack: PostgreSQL 16 + Gunicorn/Flask.
- Idempotent schema bootstrap and nine seeded quick-pick assets.
- Pytest suite for the universe, BIST calendar, feature engineering, leakage checks and API
  validation.

## Tech stack

| Layer | Technology |
|---|---|
| Database | PostgreSQL 16 (`postgres:16-alpine`) |
| Backend | Python 3.11, Flask 3, Gunicorn |
| Data | `yfinance`, pandas, NumPy |
| Calendar | `exchange-calendars` (`XIST`) |
| ML | scikit-learn (`RandomForestClassifier`, `RandomForestRegressor`), joblib |
| Frontend | HTML5, CSS3, vanilla JavaScript, Chart.js 4 (vendored) |
| Infrastructure | Docker, Docker Compose |

## Architecture

```text
Browser (light Chart.js dashboard)
        │ HTTP :5000
        ▼
Flask REST API + static dashboard
        │ psycopg2                    │ yfinance (HTTPS)
        ▼                             ▼
PostgreSQL 16 ── postgres_data   Yahoo Finance
        ▲
        │ metadata + predictions
Model artifacts ── model_artifacts volume (*.pkl)
```

More detail: [system architecture](docs/architecture.md),
[database schema](docs/database_schema.md), [ML methodology](docs/ml_methodology.md).

## Project structure

```text
market-forecast-ml/
├── backend/
│   ├── app.py                     # Flask routes + dashboard entry point
│   ├── config.py                  # environment configuration
│   ├── db.py                      # psycopg2 helpers + schema/seed bootstrap
│   ├── data_loader.py             # yfinance sync, cleaning, UPSERT, actuals backfill
│   ├── market_universe.py         # BIST100 allowlist, names and quick picks
│   ├── market_calendar.py         # XIST session and next-target timestamp logic
│   ├── ml_pipeline.py             # features, training, evaluation, prediction
│   ├── errors.py                  # domain exceptions → HTTP errors
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── templates/index.html
│   ├── static/css/style.css
│   ├── static/js/app.js
│   ├── static/vendor/chart.umd.min.js
│   └── tests/                     # pytest unit tests
├── database/
│   ├── schema.sql                 # idempotent tables + indexes + constraints
│   └── seed.sql                   # nine BIST100 quick-pick assets
├── docs/
│   ├── architecture.md
│   ├── database_schema.md
│   └── ml_methodology.md
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## Quick start

### Prerequisites

- Docker Engine 24+ and Docker Compose v2
- Internet access for the initial Yahoo Finance sync
- Ports `5000` and `5432` free

### 1. Configure environment

```bash
cp .env.example .env
```

Set `DB_PASSWORD` in `.env` to the **same value** as `POSTGRES_PASSWORD` in
`docker-compose.yml`. The repository's local development password is already configured in
the existing `.env`; do not commit that file.

Optional variables:

| Variable | Default | Description |
|---|---|---|
| `DB_HOST` | `localhost` | Compose overrides this to `postgres_db` for the app container |
| `DB_PORT` | `5432` | PostgreSQL port |
| `DB_NAME` | `market_forecast_db` | Database name |
| `DB_USER` | `postgres` | Database user |
| `DB_PASSWORD` | — | Required; must match the Compose Postgres password |
| `MODEL_DIR` | `backend/models` (`/app/models` in Docker) | Model artifact directory |
| `SCHEMA_PATH` | `database/schema.sql` (`/app/database/schema.sql` in Docker) | Bootstrap schema |
| `SEED_PATH` | `database/seed.sql` | Quick-pick seed |
| `LOG_LEVEL` | `INFO` | Python log level |

### 2. Start the stack

```bash
docker compose up -d --build
```

This builds the Flask image, starts PostgreSQL, waits for its health check, then starts
Gunicorn on <http://localhost:5000>. On startup the app:

1. applies `database/schema.sql` idempotently,
2. removes the retired `AAPL`, `BTC-USD` and `GC=F` demo assets if they still exist,
3. seeds the nine quick-pick assets with `ON CONFLICT DO NOTHING`.

Verify:

```bash
docker compose ps
curl http://localhost:5000/api/health
curl http://localhost:5000/api/universe
curl http://localhost:5000/api/assets
```

Open <http://localhost:5000>.

### 3. Create the first forecast

Use the dashboard: pick a stock from the watchlist or browse list (or search a company),
choose `1d` or `1h`, click **Sync & forecast**.

Or use the API:

```bash
curl -X POST http://localhost:5000/api/sync \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"XU100.IS","timeframe":"1d"}'
```

The first sync downloads history, trains both models and stores the forecast. It can take
several seconds to about a minute depending on history size and CPU. Subsequent syncs are
incremental.

Quick picks:

| Symbol | Name | Type |
|---|---|---|
| `XU100.IS` | BIST 100 Index | index |
| `ASELS.IS` | Aselsan | stock |
| `TUPRS.IS` | Tupras | stock |
| `BIMAS.IS` | BIM | stock |
| `THYAO.IS` | Turkish Airlines | stock |
| `AKBNK.IS` | Akbank | stock |
| `KCHOL.IS` | Koc Holding | stock |
| `YKBNK.IS` | Yapi Kredi | stock |
| `EREGL.IS` | Erdemir | stock |

All other BIST100 constituents are accepted by `/api/sync` and are created automatically on
their first sync.

## Target timestamps

`target_timestamp` is a presentation hint for the next expected bar:

- **Daily:** the next `XIST` session date, anchored at midnight UTC. Friday `2026-12-04`
  becomes Monday `2026-12-07`.
- **Hourly:** the next observed BIST hourly slot. Yahoo labels BIST bars at 06:30–14:30 UTC.
  Friday `14:30 UTC` becomes Monday `06:30 UTC`.

When the real next bar arrives, `backfill_actual_changes` replaces the hint with the actual
stored bar, so holidays and missing intraday data self-correct.

## API reference

Base URL: `http://localhost:5000`

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Dashboard |
| `GET` | `/api/health` | API/database health |
| `GET` | `/api/universe` | All 101 allowlisted symbols, names, types, quick-pick flags and as-of date |
| `GET` | `/api/assets` | Tracked BIST assets and latest bar timestamps |
| `POST` | `/api/sync` | Sync data, retrain models and produce a forecast |
| `GET` | `/api/market-data/<symbol>?timeframe=1d&limit=365` | OHLCV + indicators + latest indicator snapshot |
| `GET` | `/api/predictions/<symbol>?timeframe=1d` | Latest forecast, confidence, label and model metrics |

### `GET /api/universe`

```json
{
  "as_of": "2026-12-04",
  "count": 101,
  "stocks": 100,
  "index": "XU100.IS",
  "quick_picks": ["XU100.IS", "ASELS.IS", "TUPRS.IS", "BIMAS.IS", "THYAO.IS", "AKBNK.IS", "KCHOL.IS", "YKBNK.IS", "EREGL.IS"],
  "assets": [
    { "symbol": "XU100.IS", "name": "BIST 100 Index", "asset_type": "index", "quick_pick": true, "quick_pick_order": 0 }
  ]
}
```

### `POST /api/sync`

Request:

```json
{ "symbol": "THYAO.IS", "timeframe": "1d" }
```

Response (abridged):

```json
{
  "asset": { "id": 7, "symbol": "THYAO.IS", "name": "Turkish Airlines", "asset_type": "stock" },
  "sync": {
    "rows_fetched": 2500,
    "rows_upserted": 2500,
    "actuals_updated": 0,
    "is_initial_sync": true,
    "latest_timestamp": "2026-12-04T00:00:00+00:00"
  },
  "model_run": {
    "id": 12,
    "algorithm": "RandomForest",
    "accuracy": 0.5449,
    "precision": 0.5525,
    "recall": 0.4919,
    "f1_score": 0.5204,
    "rmse": 0.0158,
    "mae": 0.0115,
    "r2_score": -0.0094,
    "train_samples": 1960,
    "test_samples": 490,
    "trained_at": "2026-12-05T20:52:33+00:00"
  },
  "prediction": {
    "base_timestamp": "2026-12-04T00:00:00+00:00",
    "target_timestamp": "2026-12-07T00:00:00+00:00",
    "predicted_direction": 0,
    "direction": "down",
    "direction_label": "down",
    "direction_probability": 0.5914,
    "probability_up": 0.4086,
    "predicted_pct_change": -0.00159,
    "predicted_pct_change_percent": -0.1588
  }
}
```

`direction_label` is `neutral` when `direction_probability <= 0.55`; otherwise it matches
`direction`.

### `GET /api/market-data/<symbol>`

```bash
curl "http://localhost:5000/api/market-data/THYAO.IS?timeframe=1d&limit=90"
```

Each data row contains:

```json
{
  "timestamp": "2026-12-04T00:00:00+00:00",
  "open": 316.5,
  "high": 320.25,
  "low": 314.75,
  "close": 317.25,
  "volume": 182340000,
  "sma_20": 311.4,
  "sma_50": 305.8,
  "ema_12": 313.2,
  "bb_upper": 326.1,
  "bb_lower": 296.7,
  "rsi_14": 55.2,
  "macd": 2.41,
  "macd_signal": 1.87,
  "macd_hist": 0.54
}
```

The response also includes a top-level `latest_indicators` snapshot:

```json
{
  "as_of": "2026-12-04T00:00:00+00:00",
  "rsi_14": 55.2,
  "macd": 2.41,
  "macd_signal": 1.87,
  "macd_hist": 0.54
}
```

`limit` is clamped to `30–2000`. The API loads extra warm-up bars internally so SMA-50,
RSI and MACD are complete for the requested window.

### `GET /api/predictions/<symbol>`

```bash
curl "http://localhost:5000/api/predictions/THYAO.IS?timeframe=1d"
```

Returns `prediction`, `model_metrics` and the last 20 `history` rows. When a subsequent bar
has been synced, `actual_pct_change` and `actual_pct_change_percent` are populated.

### Errors

```json
{
  "error": {
    "code": "validation_error",
    "message": "symbol must be one of the current BIST100 constituents or XU100.IS. Use GET /api/universe to inspect the supported list."
  }
}
```

Status codes: `400` validation, `404` missing asset/data, `422` insufficient history,
`502` Yahoo Finance failure, `503` database unavailable, `500` unexpected error.

## Command-line utilities

Run sync or training without HTTP (handy for debugging):

```bash
# Download / update bars only
docker compose exec flask_app python data_loader.py --symbol THYAO.IS --timeframe 1d

# Train from already stored bars and write a prediction
docker compose exec flask_app python ml_pipeline.py --symbol THYAO.IS --timeframe 1h
```

Both commands print JSON summaries.

## Database access

```bash
docker compose exec -T postgres_db psql -U postgres -d market_forecast_db
```

Useful queries:

```sql
\dt

SELECT a.symbol, o.timeframe, COUNT(*) AS bars,
       MIN(o.timestamp) AS first_bar, MAX(o.timestamp) AS last_bar
FROM ohlcv_data o
JOIN assets a ON a.id = o.asset_id
GROUP BY a.symbol, o.timeframe
ORDER BY a.symbol, o.timeframe;

SELECT a.symbol, m.timeframe, m.accuracy, m.f1_score, m.rmse, m.trained_at
FROM model_runs m
JOIN assets a ON a.id = m.asset_id
ORDER BY m.trained_at DESC
LIMIT 10;

SELECT a.symbol, p.timeframe, p.base_timestamp, p.target_timestamp,
       p.predicted_direction, p.direction_probability,
       p.predicted_pct_change, p.actual_pct_change
FROM predictions p
JOIN assets a ON a.id = p.asset_id
ORDER BY p.created_at DESC
LIMIT 10;
```

If you need to apply the schema manually:

```bash
docker compose exec -T postgres_db psql -U postgres -d market_forecast_db < database/schema.sql
docker compose exec -T postgres_db psql -U postgres -d market_forecast_db < database/seed.sql
```

## Tests

```bash
docker compose run --rm flask_app pytest -q
```

The suite covers:

- the BIST100 allowlist (100 stocks + `XU100.IS`, unique `.IS` tickers, quick-pick subset),
- symbol normalization and asset-type inference,
- BIST daily/hourly target timestamps, weekends, holidays and session close,
- feature columns, target construction, RSI bounds and the MACD histogram,
- a leakage test that perturbs future rows and asserts earlier features are unchanged,
- hourly time features,
- neutral direction labels,
- API validation, the universe endpoint and JSON `404` behavior.

The tests do not call Yahoo Finance or require prepared market data.

## Local development (optional)

Docker is the recommended workflow because it pins Python 3.11 and all dependencies. For
local development:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

# .env should use DB_HOST=localhost and the Compose Postgres port
python backend/data_loader.py --symbol THYAO.IS --timeframe 1d
python backend/ml_pipeline.py --symbol THYAO.IS --timeframe 1d
python backend/app.py            # Flask dev server on :5000
```

The PostgreSQL container must be running. The Compose app service overrides `DB_HOST` to
`postgres_db`, so the same `.env` works in both environments.

## ML summary

- **Target:** next close direction (`0/1`) and next close-to-close return.
- **Features:** lagged returns, SMA/EMA ratios, RSI(14), MACD(12,26,9), Bollinger(20,2),
  ATR(14), volatility, volume ratios, candle shape, intraday cyclical time.
- **Split:** chronological 80/20, no shuffle; holdout metrics are persisted.
- **Models:** 300-tree Random Forests with depth/leaf regularization and balanced class
  weights; refit on all labeled rows for the live forecast.
- **Artifacts:** `SYMBOL_TIMEFRAME_classification.pkl` and
  `SYMBOL_TIMEFRAME_regression.pkl`.
- **Minimum data:** 300 bars, 120 complete labeled rows.

The dashboard surfaces the classifier direction, confidence and accuracy only; the
regressor remains part of the training pipeline for API experiments but is not shown in the
UI. Confidence at or below 55% is presented as `Neutral`; this is a presentation rule, not a
third model class. The full methodology, formulas and limitations are in
[docs/ml_methodology.md](docs/ml_methodology.md).

## Operations

```bash
# Logs
docker compose logs -f flask_app
docker compose logs -f postgres_db

# Restart only the API
docker compose restart flask_app

# Rebuild after dependency changes
docker compose up -d --build

# Stop containers (keeps data)
docker compose down
```

**Never run `docker compose down -v`** unless you intentionally want to delete the
PostgreSQL volume and all model artifacts. Data persists across `down`, `up --build` and
container recreation.

Model artifacts live in the `model_artifacts` Docker volume; they are intentionally not
committed (`.gitignore` excludes `*.pkl`).

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `password authentication failed` | `.env` `DB_PASSWORD` does not match the password used when the volume was initialized. Keep them in sync. Changing `POSTGRES_PASSWORD` later does not change the role password inside an existing volume. |
| Health returns `503` | PostgreSQL is not ready or credentials are wrong. Check `docker compose logs postgres_db`. |
| `400 validation_error` | The symbol is not in the current BIST100 allowlist. Check `/api/universe`; update `market_universe.py` after a quarterly rebalance. |
| `502 upstream_data_error` | Yahoo Finance rate-limited or returned no usable rows. Retry later and verify the ticker. |
| `422 insufficient_data` | Newly listed constituents may have fewer than 300 bars. Use a longer-history symbol or daily timeframe. |
| `No saved data` in the dashboard | Run **Sync & forecast** first for that symbol/timeframe. |
| Sync feels slow | Training refits four forests; 1h datasets are large. A 20–60 second wait is normal. |
| Port 5000 already in use | Stop the conflicting service or change the `flask_app` port mapping. |
| Port 5432 already in use | Stop the conflicting PostgreSQL instance or change the mapping. |
| Chart is blank | Confirm `/api/market-data/...` returns rows and the browser console has no errors. Chart.js is vendored locally, so no CDN is required. |
| Need a clean database | `docker compose down -v && docker compose up -d --build` (**destroys all data**). |

## Security notes

- Database credentials are read from environment variables; `.env` is gitignored.
- `.env.example` contains placeholders only.
- SQL uses parameterized queries and symbols are validated against a static allowlist.
- The dashboard has no authentication or TLS and is intended for local use. Add auth,
  HTTPS and rate limiting before exposing it publicly.
- Rotate the development Postgres password by updating both `.env` and
  `docker-compose.yml`, then changing the role password inside PostgreSQL.

## License / academic use

This project was built as an academic/internship deliverable. Yahoo Finance data is subject
to Yahoo's terms of use. Chart.js is distributed under the MIT license.
