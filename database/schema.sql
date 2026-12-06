-- Market Time-Series & Machine Learning Forecast System
-- Idempotent relational schema for PostgreSQL 16.
-- All timestamps are stored in UTC (TIMESTAMPTZ).

CREATE TABLE IF NOT EXISTS assets (
    id          BIGSERIAL PRIMARY KEY,
    symbol      VARCHAR(32) NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL DEFAULT '',
    asset_type  VARCHAR(20) NOT NULL DEFAULT 'other',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT assets_asset_type_check
        CHECK (asset_type IN ('stock', 'crypto', 'commodity', 'index', 'etf', 'forex', 'other'))
);

CREATE TABLE IF NOT EXISTS ohlcv_data (
    id          BIGSERIAL PRIMARY KEY,
    asset_id    BIGINT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    timeframe   VARCHAR(4) NOT NULL,
    timestamp   TIMESTAMPTZ NOT NULL,
    open        NUMERIC(20, 8) NOT NULL,
    high        NUMERIC(20, 8) NOT NULL,
    low         NUMERIC(20, 8) NOT NULL,
    close       NUMERIC(20, 8) NOT NULL,
    volume      NUMERIC(24, 4),
    CONSTRAINT ohlcv_timeframe_check CHECK (timeframe IN ('1d')),
    CONSTRAINT ohlcv_bar_unique UNIQUE (asset_id, timeframe, timestamp),
    CONSTRAINT ohlcv_high_low_check CHECK (high >= low)
);

CREATE INDEX IF NOT EXISTS idx_ohlcv_asset_timeframe_timestamp
    ON ohlcv_data (asset_id, timeframe, timestamp DESC);

CREATE TABLE IF NOT EXISTS model_runs (
    id                          BIGSERIAL PRIMARY KEY,
    asset_id                    BIGINT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    timeframe                   VARCHAR(4) NOT NULL,
    algorithm                   VARCHAR(64) NOT NULL,
    train_samples               INTEGER NOT NULL,
    test_samples                INTEGER NOT NULL,
    accuracy                    DOUBLE PRECISION,
    precision_score             DOUBLE PRECISION,
    recall_score                DOUBLE PRECISION,
    f1_score                    DOUBLE PRECISION,
    rmse                        DOUBLE PRECISION,
    mae                         DOUBLE PRECISION,
    r2_score                    DOUBLE PRECISION,
    hyperparameters             JSONB NOT NULL DEFAULT '{}'::jsonb,
    feature_columns             JSONB NOT NULL DEFAULT '[]'::jsonb,
    classification_model_path   TEXT,
    regression_model_path       TEXT,
    trained_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT model_runs_timeframe_check CHECK (timeframe IN ('1d'))
);

CREATE INDEX IF NOT EXISTS idx_model_runs_asset_timeframe_trained
    ON model_runs (asset_id, timeframe, trained_at DESC);

CREATE TABLE IF NOT EXISTS predictions (
    id                      BIGSERIAL PRIMARY KEY,
    model_run_id            BIGINT NOT NULL REFERENCES model_runs(id) ON DELETE CASCADE,
    asset_id                BIGINT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    timeframe               VARCHAR(4) NOT NULL,
    base_timestamp          TIMESTAMPTZ NOT NULL,
    target_timestamp        TIMESTAMPTZ NOT NULL,
    predicted_direction     SMALLINT NOT NULL,
    direction_probability   DOUBLE PRECISION NOT NULL,
    probability_up          DOUBLE PRECISION NOT NULL,
    predicted_pct_change    DOUBLE PRECISION NOT NULL,
    actual_pct_change       DOUBLE PRECISION,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT predictions_timeframe_check CHECK (timeframe IN ('1d')),
    CONSTRAINT predictions_direction_check CHECK (predicted_direction IN (0, 1)),
    CONSTRAINT predictions_probability_check CHECK (
        direction_probability >= 0 AND direction_probability <= 1
        AND probability_up >= 0 AND probability_up <= 1
    ),
    CONSTRAINT predictions_base_unique UNIQUE (asset_id, timeframe, base_timestamp)
);

CREATE INDEX IF NOT EXISTS idx_predictions_asset_timeframe_created
    ON predictions (asset_id, timeframe, created_at DESC);

CREATE TABLE IF NOT EXISTS users (
    id              BIGSERIAL PRIMARY KEY,
    username        VARCHAR(32) NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_watchlist (
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    symbol      VARCHAR(32) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, symbol)
);

CREATE INDEX IF NOT EXISTS idx_user_watchlist_user_created
    ON user_watchlist (user_id, created_at);

-- Hourly forecasting was removed. Purge old hourly rows, then tighten the
-- timeframe constraints so the database can only store daily bars.
DELETE FROM predictions WHERE timeframe = '1h';
DELETE FROM model_runs WHERE timeframe = '1h';
DELETE FROM ohlcv_data WHERE timeframe = '1h';

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ohlcv_timeframe_check'
          AND pg_get_constraintdef(oid) LIKE '%1h%'
    ) THEN
        ALTER TABLE ohlcv_data DROP CONSTRAINT ohlcv_timeframe_check;
        ALTER TABLE ohlcv_data ADD CONSTRAINT ohlcv_timeframe_check CHECK (timeframe IN ('1d'));
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'model_runs_timeframe_check'
          AND pg_get_constraintdef(oid) LIKE '%1h%'
    ) THEN
        ALTER TABLE model_runs DROP CONSTRAINT model_runs_timeframe_check;
        ALTER TABLE model_runs ADD CONSTRAINT model_runs_timeframe_check CHECK (timeframe IN ('1d'));
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'predictions_timeframe_check'
          AND pg_get_constraintdef(oid) LIKE '%1h%'
    ) THEN
        ALTER TABLE predictions DROP CONSTRAINT predictions_timeframe_check;
        ALTER TABLE predictions ADD CONSTRAINT predictions_timeframe_check CHECK (timeframe IN ('1d'));
    END IF;
END $$;
