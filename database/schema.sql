-- BIST100 daily price and direction forecast database.
-- PostgreSQL 16. All timestamps are stored in UTC (TIMESTAMPTZ).

CREATE TABLE IF NOT EXISTS assets (
    id          BIGSERIAL PRIMARY KEY,
    symbol      VARCHAR(32) NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL DEFAULT '',
    asset_type  VARCHAR(20) NOT NULL DEFAULT 'stock',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT assets_asset_type_check
        CHECK (asset_type IN ('stock', 'index'))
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
    CONSTRAINT ohlcv_high_low_check CHECK (high >= low),
    CONSTRAINT ohlcv_high_open_check CHECK (high >= open),
    CONSTRAINT ohlcv_high_close_check CHECK (high >= close),
    CONSTRAINT ohlcv_low_open_check CHECK (low <= open),
    CONSTRAINT ohlcv_low_close_check CHECK (low <= close)
);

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
    hyperparameters             JSONB NOT NULL DEFAULT '{}'::jsonb,
    feature_columns             JSONB NOT NULL DEFAULT '[]'::jsonb,
    trained_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT model_runs_timeframe_check CHECK (timeframe IN ('1d')),
    CONSTRAINT model_runs_metrics_check CHECK (
        (accuracy IS NULL OR (accuracy >= 0 AND accuracy <= 1))
        AND (precision_score IS NULL OR (precision_score >= 0 AND precision_score <= 1))
        AND (recall_score IS NULL OR (recall_score >= 0 AND recall_score <= 1))
        AND (f1_score IS NULL OR (f1_score >= 0 AND f1_score <= 1))
    ),
    CONSTRAINT model_runs_identity_unique UNIQUE (id, asset_id, timeframe)
);

CREATE INDEX IF NOT EXISTS idx_model_runs_asset_timeframe_trained
    ON model_runs (asset_id, timeframe, trained_at DESC);

CREATE TABLE IF NOT EXISTS predictions (
    id                      BIGSERIAL PRIMARY KEY,
    model_run_id            BIGINT NOT NULL,
    asset_id                BIGINT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    timeframe               VARCHAR(4) NOT NULL,
    base_timestamp          TIMESTAMPTZ NOT NULL,
    target_timestamp        TIMESTAMPTZ NOT NULL,
    predicted_direction     SMALLINT NOT NULL,
    direction_probability   DOUBLE PRECISION NOT NULL,
    probability_up          DOUBLE PRECISION NOT NULL,
    actual_pct_change       DOUBLE PRECISION,
    actual_close            NUMERIC(20, 8),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT predictions_timeframe_check CHECK (timeframe IN ('1d')),
    CONSTRAINT predictions_direction_check CHECK (predicted_direction IN (0, 1)),
    CONSTRAINT predictions_probability_check CHECK (
        direction_probability >= 0 AND direction_probability <= 1
        AND probability_up >= 0 AND probability_up <= 1
    ),
    CONSTRAINT predictions_base_unique UNIQUE (asset_id, timeframe, base_timestamp),
    CONSTRAINT predictions_model_asset_fk
        FOREIGN KEY (model_run_id, asset_id, timeframe)
        REFERENCES model_runs(id, asset_id, timeframe) ON DELETE CASCADE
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
    symbol      VARCHAR(32) NOT NULL REFERENCES assets(symbol) ON UPDATE CASCADE ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, symbol)
);

CREATE INDEX IF NOT EXISTS idx_user_watchlist_user_created
    ON user_watchlist (user_id, created_at);
