# System Architecture

## Overview

`market-forecast-ml` is a three-tier application:

1. **Presentation** — Flask-served pages using vanilla JavaScript and Chart.js: a
   login-protected dashboard plus `/login` and `/register`.
2. **Application** — a Flask REST API plus Python modules for Yahoo Finance ingestion,
   feature engineering, model training and prediction.
3. **Persistence** — PostgreSQL 16 for users, watchlists, assets, OHLCV bars, model
   metadata and forecasts, plus a Docker volume for joblib model artifacts.

The only external dependency at runtime is Yahoo Finance, accessed through `yfinance`.
There are no static CSV datasets; every bar is pulled on demand and written to PostgreSQL.

## Container topology

```mermaid
flowchart LR
    User[Browser] -->|HTTP :5000| Flask[flask_app\nFlask + Gunicorn]
    Flask -->|psycopg2\npostgres_db:5432| PG[(postgres_db\nPostgreSQL 16)]
    Flask -->|HTTPS| Yahoo[(Yahoo Finance)]
    Flask -->|joblib| Models[(model_artifacts volume)]
    PG --- Data[(postgres_data volume)]

    subgraph Docker Compose
        Flask
        PG
        Models
        Data
    end
```

- `postgres_db` keeps the original `market_forecast_postgres` container name, credentials,
  port mapping and `postgres_data` volume.
- `flask_app` builds from `backend/Dockerfile` using `python:3.11-slim`, runs Gunicorn with
  two workers and exposes port `5000`.
- Compose passes `.env` into the Flask container and overrides `DB_HOST` with the service
  name `postgres_db`.
- The database schema and seed file are mounted read-only at `/app/database/`, so the app
  can bootstrap itself on startup.
- `model_artifacts` persists trained `.pkl` files across container recreation.

## Request flows

### Startup

```mermaid
sequenceDiagram
    participant C as Compose
    participant F as Flask
    participant P as PostgreSQL
    C->>P: start postgres_db (healthcheck)
    P-->>C: healthy
    C->>F: start flask_app
    F->>P: apply schema.sql + seed.sql
    F->>P: ensure demo user (ON CONFLICT DO NOTHING)
    F-->>C: /api/health returns 200
```

`app._initialize_database()` runs `db.ensure_schema()` once, before Gunicorn forks workers
(`--preload`). The SQL is idempotent, so restarts are safe. The same bootstrap purges any
leftover hourly rows and tightens the `timeframe` constraints to `1d`.

### Authentication

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Flask
    participant P as PostgreSQL
    B->>F: GET /
    F-->>B: 302 /login?next=/
    B->>F: POST /login (username, password)
    F->>P: SELECT user by username
    P-->>F: password_hash
    F->>F: check_password_hash
    F-->>B: Set-Cookie session + 302 /
    B->>F: GET / with session cookie
    F-->>B: dashboard HTML
```

- `backend/auth.py` wraps `werkzeug.security` and owns the `users` / `user_watchlist`
  queries.
- `login_required` redirects anonymous HTML requests to `/login` and returns `401` JSON for
  `/api/*`.
- The session stores only `user_id` and `username`. Passwords are never stored in the
  session.
- `/api/health` remains public for container health checks.

### Initial page load

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Flask
    participant P as PostgreSQL
    B->>F: GET / (session cookie)
    F-->>B: index.html + CSS + JS + Chart.js
    B->>F: GET /api/universe
    F-->>B: 100 BIST100 stocks + XU100.IS
    B->>F: GET /api/watchlist
    F->>P: user_watchlist for the session user
    F-->>B: saved symbols
    B->>F: GET /api/market-data/XU100.IS?limit=365
    B->>F: GET /api/predictions/XU100.IS
    F->>P: OHLCV + latest prediction
    F-->>B: JSON payloads
```

If no saved data exists yet, the API returns `404` with a clear message and the dashboard
shows a "run a sync" empty state.

### Sync and train

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Flask
    participant Y as Yahoo Finance
    participant P as PostgreSQL
    participant M as Model volume
    B->>F: POST /api/sync {symbol}
    F->>P: find/create asset, read last timestamp
    F->>Y: yfinance download (incremental, 1d)
    Y-->>F: OHLCV rows
    F->>P: UPSERT bars
    F->>P: backfill realized returns
    F->>P: read full history
    F->>F: build features, chronological split, train RF models
    F->>M: save classification.pkl / regression.pkl
    F->>P: INSERT model_runs + UPSERT predictions
    F-->>B: sync summary, metrics, forecast
    B->>F: refresh market-data + predictions
```

A sync can take several seconds to a minute because it downloads data and refits four Random
Forest models (evaluation and final models for both classification and regression). The UI
disables the submit button and shows a spinner during this time.

## Module responsibilities

| File | Responsibility |
|---|---|
| `backend/app.py` | Flask routes, auth pages, JSON serialization, validation/error mapping |
| `backend/auth.py` | Password hashing, user lookup, session helpers, watchlist queries |
| `backend/config.py` | Environment variables, paths, database configuration |
| `backend/db.py` | psycopg2 connection lifecycle, schema/seed/demo-user bootstrap |
| `backend/errors.py` | Domain exceptions with HTTP status codes |
| `backend/data_loader.py` | yfinance download, cleaning, incremental UPSERT, actual-return backfill |
| `backend/market_universe.py` | BIST100 allowlist (100 stocks + `XU100.IS`), names and types |
| `backend/market_calendar.py` | Next weekday target timestamps (weekends only) |
| `backend/ml_pipeline.py` | Feature engineering, training, evaluation, artifact persistence, prediction |
| `backend/templates/index.html` | Dashboard markup |
| `backend/templates/login.html` | Sign-in page |
| `backend/templates/register.html` | Registration page |
| `backend/static/css/style.css` | Responsive dark theme and auth card styling |
| `backend/static/js/app.js` | API client, KPI/chart/table rendering, watchlist, form handling |
| `backend/static/vendor/chart.umd.min.js` | Vendored Chart.js 4 build (offline-friendly) |
| `database/schema.sql` | Idempotent relational schema |
| `database/seed.sql` | Idempotent starter asset seed |

## API layer

All endpoints return JSON. Expected errors use:

```json
{
  "error": {
    "code": "validation_error",
    "message": "timeframe must be one of: 1d."
  }
}
```

| Status | Meaning |
|---|---|
| `400` | Invalid symbol, timeframe, limit or request body |
| `401` | Login required for an API route |
| `404` | Asset/prediction/data not found |
| `422` | Not enough bars to train a reliable model |
| `502` | Yahoo Finance failed or returned unusable data |
| `503` | Database unavailable (health check) |
| `500` | Unexpected server error, details only in logs |

SQL is always parameterized. Symbols are validated against a static BIST100 allowlist before
any query. Secrets are read from environment variables, never from source code.

## BIST100 universe and target dates

- `backend/market_universe.py` is the single source of truth for the allowlist: 100 current
  BIST100 stocks (as of `2026-12-04`) plus `XU100.IS`.
- `GET /api/universe` exposes the whole list with names and types.
- `/api/assets` only returns rows that are both tracked in PostgreSQL and present in the
  allowlist, so retired demo assets cannot leak into the dashboard.
- `POST /api/sync` and both read endpoints reject symbols outside the allowlist with
  `400 validation_error`.
- New constituents are created on demand on their first sync; only nine starter assets are
  seeded, which keeps the database clean.
- `backend/market_calendar.py` uses standard `datetime`:
  - daily targets are the next weekday anchored at midnight UTC,
  - Saturday and Sunday are skipped,
  - exchange holidays are intentionally not modelled; `backfill_actual_changes` later
    replaces the hint with the real next stored bar.
- Only daily (`1d`) data is accepted. Hourly rows and endpoints were removed.

## Storage decisions

- OHLCV prices use `NUMERIC(20,8)` to preserve precision; metrics and model outputs use
  `DOUBLE PRECISION` for direct compatibility with NumPy/scikit-learn.
- Times are stored as `TIMESTAMPTZ` in UTC. Daily bars are anchored at midnight UTC using
  the exchange's local calendar date, so chart labels do not shift by a day.
- Predictions are unique per `(asset, timeframe, base_timestamp)`. Retraining the same bar
  updates the forecast; the history table grows as new bars arrive.
- Model metadata lives in PostgreSQL, while binary artifacts live on a volume. The database
  remains the source of truth for metrics and predictions.
- `users` stores only password hashes. `user_watchlist` is keyed by `(user_id, symbol)` and
  cascades on user deletion.

## Scaling and limitations

- Gunicorn uses two sync workers. Training is CPU-bound; for heavier workloads a job queue
  (Celery/RQ) would be the next step.
- `yfinance` is a scraped/unofficial interface and can rate-limit or change shape. The
  loader retries once and returns a `502` with context instead of silently storing bad rows.
- Each sync retrains from scratch; there is no incremental model updating.
- CSRF tokens are not implemented. This is acceptable for a local student project but should
  be added with Flask-WTF before public deployment.
- The regression model is still trained for diagnostics, but the dashboard is direction-only
  and does not display expected returns.

## Related documents

- [Database schema](database_schema.md)
- [ML methodology](ml_methodology.md)
- [README](../README.md)
