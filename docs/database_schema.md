# Database Schema

The system uses PostgreSQL 16 with six normalized tables. The schema is defined in
[`database/schema.sql`](../database/schema.sql) and applied automatically when the Flask
application starts. All statements are idempotent (`CREATE TABLE IF NOT EXISTS`,
`CREATE INDEX IF NOT EXISTS`).

## Entity-relationship diagram

```mermaid
erDiagram
    assets ||--o{ ohlcv_data : "has bars"
    assets ||--o{ model_runs : "is trained on"
    assets ||--o{ predictions : "receives"
    model_runs ||--o{ predictions : "produces"
    users ||--o{ user_watchlist : "saves"

    assets {
        BIGSERIAL id PK
        VARCHAR(32) symbol UK
        VARCHAR(255) name
        VARCHAR(20) asset_type
        TIMESTAMPTZ created_at
    }

    ohlcv_data {
        BIGSERIAL id PK
        BIGINT asset_id FK
        VARCHAR(4) timeframe
        TIMESTAMPTZ timestamp
        NUMERIC(20,8) open
        NUMERIC(20,8) high
        NUMERIC(20,8) low
        NUMERIC(20,8) close
        NUMERIC(24,4) volume
    }

    model_runs {
        BIGSERIAL id PK
        BIGINT asset_id FK
        VARCHAR(4) timeframe
        VARCHAR(64) algorithm
        INTEGER train_samples
        INTEGER test_samples
        DOUBLE accuracy
        DOUBLE precision_score
        DOUBLE recall_score
        DOUBLE f1_score
        DOUBLE rmse
        DOUBLE mae
        DOUBLE r2_score
        JSONB hyperparameters
        JSONB feature_columns
        TEXT classification_model_path
        TEXT regression_model_path
        TIMESTAMPTZ trained_at
    }

    predictions {
        BIGSERIAL id PK
        BIGINT model_run_id FK
        BIGINT asset_id FK
        VARCHAR(4) timeframe
        TIMESTAMPTZ base_timestamp
        TIMESTAMPTZ target_timestamp
        SMALLINT predicted_direction
        DOUBLE direction_probability
        DOUBLE probability_up
        DOUBLE predicted_pct_change
        DOUBLE actual_pct_change
        TIMESTAMPTZ created_at
    }

    users {
        BIGSERIAL id PK
        VARCHAR(32) username UK
        TEXT password_hash
        TIMESTAMPTZ created_at
    }

    user_watchlist {
        BIGINT user_id FK
        VARCHAR(32) symbol
        TIMESTAMPTZ created_at
    }
```

## Tables

### `assets`

Tracks every ticker the system knows about.

| Column | Type | Notes |
|---|---|---|
| `id` | `BIGSERIAL` | Primary key |
| `symbol` | `VARCHAR(32)` | `UNIQUE`, stored upper-case (`THYAO.IS`, `XU100.IS`) |
| `name` | `VARCHAR(255)` | Display name |
| `asset_type` | `VARCHAR(20)` | `stock`, `crypto`, `commodity`, `index`, `etf`, `forex`, `other` |
| `created_at` | `TIMESTAMPTZ` | Defaults to `NOW()` |

The application seeds nine starter BIST100 assets with `ON CONFLICT (symbol) DO NOTHING`
(see [`database/seed.sql`](../database/seed.sql)). The remaining stocks in the current
BIST100 allowlist are created on demand the first time they are synced. The same seed also
removes retired `AAPL`, `BTC-USD` and `GC=F` demo rows if they still exist.

### `ohlcv_data`

Stores one row per asset and daily bar.

| Column | Type | Notes |
|---|---|---|
| `id` | `BIGSERIAL` | Primary key |
| `asset_id` | `BIGINT` | FK → `assets.id`, `ON DELETE CASCADE` |
| `timeframe` | `VARCHAR(4)` | `1d` only (CHECK constraint) |
| `timestamp` | `TIMESTAMPTZ` | UTC bar time; daily bars are anchored at midnight UTC |
| `open`, `high`, `low`, `close` | `NUMERIC(20,8)` | Adjusted OHLC prices (`auto_adjust=True`) |
| `volume` | `NUMERIC(24,4)` | Nullable; BIST volumes can be large |

Constraints and indexes:

- `UNIQUE (asset_id, timeframe, timestamp)` — prevents duplicate bars and enables UPSERT.
- `CHECK (high >= low)` — basic data-quality guard.
- `idx_ohlcv_asset_timeframe_timestamp (asset_id, timeframe, timestamp DESC)` — supports
  latest-bar lookups and incremental sync.

The sync loader writes with:

```sql
INSERT INTO ohlcv_data (...)
VALUES (...)
ON CONFLICT (asset_id, timeframe, timestamp)
DO UPDATE SET open = EXCLUDED.open, high = EXCLUDED.high,
              low = EXCLUDED.low, close = EXCLUDED.close,
              volume = EXCLUDED.volume;
```

The update branch refreshes recent bars because Yahoo may revise adjusted prices or volume
shortly after a session closes.

### `model_runs`

One row per training run. Both the classification and regression models produced by that
run are described by the same row.

| Column | Type | Notes |
|---|---|---|
| `id` | `BIGSERIAL` | Primary key |
| `asset_id` | `BIGINT` | FK → `assets.id` |
| `timeframe` | `VARCHAR(4)` | `1d` |
| `algorithm` | `VARCHAR(64)` | `RandomForest` |
| `train_samples`, `test_samples` | `INTEGER` | Chronological split sizes |
| `accuracy`, `precision_score`, `recall_score`, `f1_score` | `DOUBLE PRECISION` | Classification holdout metrics |
| `rmse`, `mae`, `r2_score` | `DOUBLE PRECISION` | Regression holdout metrics (internal diagnostics) |
| `hyperparameters` | `JSONB` | Full estimator parameters and split settings |
| `feature_columns` | `JSONB` | Ordered feature list used by the models |
| `classification_model_path`, `regression_model_path` | `TEXT` | Joblib artifacts inside the container |
| `trained_at` | `TIMESTAMPTZ` | Defaults to `NOW()` |

Index: `idx_model_runs_asset_timeframe_trained (asset_id, timeframe, trained_at DESC)`.

Storing hyperparameters and feature columns makes every run reproducible without reading
the pickle files.

### `predictions`

Stores the next-period forecast and, once the next bar exists, its realized return.

| Column | Type | Notes |
|---|---|---|
| `id` | `BIGSERIAL` | Primary key |
| `model_run_id` | `BIGINT` | FK → `model_runs.id`, `ON DELETE CASCADE` |
| `asset_id` | `BIGINT` | FK → `assets.id`, `ON DELETE CASCADE` |
| `timeframe` | `VARCHAR(4)` | `1d` |
| `base_timestamp` | `TIMESTAMPTZ` | Last complete bar used for the forecast |
| `target_timestamp` | `TIMESTAMPTZ` | Expected next weekday (corrected to the actual next bar when known) |
| `predicted_direction` | `SMALLINT` | `1` = up, `0` = down |
| `direction_probability` | `DOUBLE PRECISION` | Probability of the predicted class (confidence) |
| `probability_up` | `DOUBLE PRECISION` | Class-1 probability, independent of the chosen direction |
| `predicted_pct_change` | `DOUBLE PRECISION` | Decimal return, e.g. `0.0123` = `1.23%` (not shown in the UI) |
| `actual_pct_change` | `DOUBLE PRECISION` | Filled after the next bar is synced |
| `created_at` | `TIMESTAMPTZ` | Last upsert time |

Constraints and indexes:

- `UNIQUE (asset_id, timeframe, base_timestamp)` — one current forecast per base bar.
  Re-syncing the same bar updates the existing row rather than creating duplicates.
- `CHECK (predicted_direction IN (0, 1))`.
- `CHECK` on both probabilities to stay within `[0, 1]`.
- `idx_predictions_asset_timeframe_created (asset_id, timeframe, created_at DESC)` supports
  the latest-prediction query.

### `users`

Stores login accounts. Passwords are hashed with `werkzeug.security`; plaintext passwords
are never written to the database.

| Column | Type | Notes |
|---|---|---|
| `id` | `BIGSERIAL` | Primary key |
| `username` | `VARCHAR(32)` | `UNIQUE`, 3–32 letters, digits or underscores |
| `password_hash` | `TEXT` | `generate_password_hash` output |
| `created_at` | `TIMESTAMPTZ` | Defaults to `NOW()` |

A `demo` / `demo123` account is created at startup if it does not exist. It is intended for
local testing only.

### `user_watchlist`

Stores each account's bookmarked BIST100 symbols.

| Column | Type | Notes |
|---|---|---|
| `user_id` | `BIGINT` | FK → `users.id`, `ON DELETE CASCADE` |
| `symbol` | `VARCHAR(32)` | Validated BIST100 ticker |
| `created_at` | `TIMESTAMPTZ` | Defaults to `NOW()` |

Primary key: `(user_id, symbol)`. Index: `idx_user_watchlist_user_created (user_id,
created_at)`. There is intentionally no foreign key to `assets`: a user can bookmark a
constituent before its market data has been synced.

## Hourly data removal

Hourly forecasting was removed from the application. The schema bootstrap runs:

```sql
DELETE FROM predictions WHERE timeframe = '1h';
DELETE FROM model_runs  WHERE timeframe = '1h';
DELETE FROM ohlcv_data  WHERE timeframe = '1h';
```

It then tightens each `timeframe` CHECK constraint to `timeframe IN ('1d')` if needed. This
is a one-way data cleanup; the `postgres_data` volume itself is preserved.

## Actual return backfill

After each sync, `data_loader.backfill_actual_changes` runs:

1. For every prediction with a null `actual_pct_change`, find the first OHLCV bar strictly
   after `base_timestamp`.
2. Compute `actual_pct_change = next_close / base_close - 1`.
3. Update `actual_pct_change` and set `target_timestamp` to the real next bar timestamp.

This handles weekends and missing bars without assuming a fixed calendar offset.

## Useful queries

Latest prediction with model metrics:

```sql
SELECT p.*, m.accuracy, m.f1_score
FROM predictions p
JOIN model_runs m ON m.id = p.model_run_id
WHERE p.asset_id = (SELECT id FROM assets WHERE symbol = 'THYAO.IS')
  AND p.timeframe = '1d'
ORDER BY p.created_at DESC
LIMIT 1;
```

Bar counts and coverage:

```sql
SELECT a.symbol, COUNT(*) AS bars,
       MIN(o.timestamp) AS first_bar, MAX(o.timestamp) AS last_bar
FROM ohlcv_data o
JOIN assets a ON a.id = o.asset_id
GROUP BY a.symbol
ORDER BY a.symbol;
```

Watchlists:

```sql
SELECT u.username, w.symbol
FROM user_watchlist w
JOIN users u ON u.id = w.user_id
ORDER BY u.username, w.created_at;
```

## Operational notes

- The schema is created automatically at application startup. The SQL file can also be
  applied manually with `psql`; see the README.
- Existing tables are not altered by `CREATE TABLE IF NOT EXISTS`. If you change a column
  definition later, add a migration instead of relying on startup initialization.
- Use `docker compose down` without `-v` to keep the `postgres_data` volume. `down -v`
  deletes the database permanently.
