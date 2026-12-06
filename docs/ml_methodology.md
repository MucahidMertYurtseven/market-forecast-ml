# Machine Learning Methodology

## Problem definition

For each BIST100 asset, the system answers two related questions about the next daily close:

1. **Classification** — will the next close be higher or lower?
   - `1` = up (`next_close > close`)
   - `0` = down or flat (`next_close <= close`)
2. **Regression** — what will the next close-to-close percentage change be?

Both models use the same leakage-free feature matrix and the same chronological split. The
dashboard is **direction-only**: it shows the classifier's direction, confidence and
accuracy. The regressor is trained and persisted as an internal diagnostic, but its output
is not displayed.

## Data pipeline

1. **Download** — `yfinance.download` with `interval="1d"`, `auto_adjust=True`, up to 10
   years of history. Incremental sync starts a few days before the last stored bar and
   upserts the overlap.
2. **Clean** —
   - Flatten yfinance's optional `MultiIndex` columns.
   - Coerce OHLCV columns to numeric.
   - Drop rows with missing OHLC, non-positive closes, or duplicate timestamps.
   - Fill missing volume with `0`.
   - Keep the exchange calendar date and anchor it at `00:00 UTC`.
3. **Store** — one row per `(asset_id, timeframe, timestamp)` with a unique constraint.
   Only `1d` bars are accepted.

## Feature engineering

All indicators use only current and past bars. Rolling windows are right-aligned and there
are no negative shifts in the feature matrix.

| Feature group | Columns | Definition |
|---|---|---|
| Past returns | `ret_1`, `ret_2`, `ret_3`, `ret_5`, `ret_10` | `close.pct_change(n)` |
| Log return | `log_ret_1` | `ln(close_t / close_{t-1})` |
| Simple moving averages | `sma_5_ratio`, `sma_10_ratio`, `sma_20_ratio`, `sma_50_ratio` | `close / SMA(n) - 1` |
| Exponential averages | `ema_12_ratio`, `ema_26_ratio`, `ema_spread` | `close / EMA(n) - 1` and `(EMA12 - EMA26) / close` |
| RSI | `rsi_14` | Wilder-smoothed 14-period RSI, bounded 0–100 |
| MACD | `macd_norm`, `macd_signal_norm`, `macd_hist_norm` | MACD(12, 26, 9), normalized by close |
| Bollinger Bands | `bb_width`, `bb_percent` | 20-period ±2σ band width and `%B` position |
| Volatility | `atr_pct`, `volatility_5`, `volatility_20` | ATR(14)/close and rolling std of 1-bar returns |
| Volume | `volume_change`, `volume_sma_20_ratio` | Volume change and volume / 20-bar average |
| Candle shape | `hl_range`, `co_change` | `(high-low)/close`, `(close-open)/open` |

Normalizing price-level indicators by close keeps the feature distribution comparable over
long histories and across assets with very different price scales. The raw SMA/EMA/Bollinger
values are not exposed by the chart API; they exist only inside the feature matrix.

The first ~50 rows have incomplete warm-up windows and are dropped before training.

## Targets

```text
next_close          = close.shift(-1)
target_pct_change   = next_close / close - 1
target_direction    = 1 if target_pct_change > 0 else 0
```

The final row has no known next bar, so it is excluded from training but used for the live
forecast. Targets are never included in the feature set.

## Leakage prevention

- Every rolling/EMA/RSI/ATR/Bollinger calculation is backward-looking.
- The target uses a single `shift(-1)`; no feature does.
- The train/test split is **chronological**: the first 80% of complete rows are used for
  training and the last 20% for evaluation. No shuffling and no random split.
- The scaler is not needed for tree models, which removes another common source of leakage.
- Unit tests perturb the last five rows and assert that earlier feature values are unchanged.

## Models

Two scikit-learn Random Forest estimators are trained per asset:

| Task | Estimator | Key hyperparameters |
|---|---|---|
| Classification | `RandomForestClassifier` | `n_estimators=300`, `max_depth=8`, `min_samples_leaf=5`, `class_weight="balanced"`, `random_state=42` |
| Regression | `RandomForestRegressor` | `n_estimators=300`, `max_depth=10`, `min_samples_leaf=5`, `random_state=42` |

Random Forests were chosen because they:

- capture non-linear interactions between indicators,
- are robust to unscaled features and outliers,
- expose class probabilities for a confidence score,
- train quickly on a few thousand rows.

`class_weight="balanced"` reduces the bias toward the majority direction. Trees are
regularized with limited depth and a minimum leaf size to avoid memorizing noise.

## Training and forecasting workflow

1. Read all stored daily bars for the asset.
2. Build features and drop rows with missing features or target values.
3. Sort chronologically and split 80/20 without shuffling.
4. Fit evaluation models on the training portion and score them on the untouched holdout.
5. Refit fresh models on **all** labeled rows for the live forecast. Reported metrics still
   come from the holdout, not from the refit model.
6. Build the feature row for the latest bar.
7. Predict:
   - direction and class probabilities from the classifier,
   - expected return from the regressor (diagnostic only).
8. Save both refit models with joblib as `SYMBOL_1d_classification.pkl` and
   `SYMBOL_1d_regression.pkl`.
9. Insert a `model_runs` row with metrics and hyperparameters.
10. Upsert a `predictions` row for the base bar. `target_timestamp` is the next weekday
    anchored at midnight UTC. `backfill_actual_changes` later replaces the hint with the
    real next stored bar.

Minimum requirements: 300 stored bars and at least 120 complete labeled rows. If an asset
does not meet these thresholds, the API returns `422` with the actual row count.

### Target timestamps

`target_timestamp` is a presentation hint, not a model input. Standard Python `datetime`
skips Saturday and Sunday:

- Friday `2026-12-04` → Monday `2026-12-07`.
- Saturday `2026-12-05` → Monday `2026-12-07`.
- Sunday `2026-12-06` → Monday `2026-12-07`.
- Monday `2026-12-07` → Tuesday `2026-12-08`.

Exchange holidays are intentionally **not** modelled. For example, `2025-12-31` becomes
`2026-01-01`. Because the actual bar may differ from the hint, the backfill step rewrites
`target_timestamp` when the real bar is synced.

### Neutral presentation label

The classifier always produces a raw `predicted_direction`. For the dashboard, the API also
returns `direction_label`:

```text
direction_label = "neutral"                      if direction_probability <= 0.55
                = "up" or "down"                 otherwise
```

`Neutral` does not change the model target or the stored prediction; it only prevents the UI
from presenting a near-coin-flip as a confident call.

### Confidence and probabilities

- `probability_up` — classifier probability that the next bar is up.
- `predicted_direction` — the class with the highest probability.
- `direction_probability` — probability of the predicted class; shown as "confidence".

For a down prediction with `probability_up = 0.42`, confidence is `0.58`. Confidence is not
a guarantee of correctness; it reflects the forest's vote distribution.

### Direction vs expected return

Direction and percentage change come from two independent models. They can disagree: a
classifier can lean "down" while the regressor predicts a small positive return. The
dashboard ignores the regressor and reports the classifier direction only. This keeps the
student-facing UI simple and avoids implying a price target.

## Evaluation metrics

Classification:

- **Accuracy** — share of correctly predicted directions.
- **Precision** — of predicted up moves, how many were actually up.
- **Recall** — of actual up moves, how many were found.
- **F1-score** — harmonic mean of precision and recall.

Regression diagnostics (stored in the database, not shown in the dashboard):

- **RMSE** — root mean squared error of the return estimate (decimal return units).
- **MAE** — mean absolute error (more robust to large misses).
- **R²** — fraction of return variance explained; can be negative when the model is worse
  than predicting the mean.

Classification metrics are stored per run in `model_runs` and returned by
`GET /api/predictions/<symbol>`.

## Interpreting results honestly

- Daily direction accuracy near 50% is common for liquid markets; the demo models are not
  intended to be profitable trading strategies.
- A negative R² means the return regressor did not beat the holdout mean.
- The holdout is a single recent window; results vary with the market regime.
- Class balance shifts over time; accuracy alone can hide poor recall for one direction.
- Realized returns are backfilled in `predictions.actual_pct_change` as new bars arrive,
  enabling later evaluation of the model's live forecasts.
- Transaction costs, slippage, survivorship bias and look-ahead in Yahoo's adjusted data
  are outside the scope of this project.

**This project is for educational purposes only and is not investment advice.**

## Reproducibility

- `random_state=42` for both estimators.
- Hyperparameters and the ordered feature list are stored in `model_runs` as JSONB.
- Models are saved as joblib bundles containing the estimator, feature list, symbol,
  timeframe, task and save timestamp.
- `pytest` covers feature/target construction, leakage prevention, weekday targets, auth,
  symbol validation and API validation paths.

## Possible extensions

- Walk-forward validation with `TimeSeriesSplit` and rolling retraining.
- Probability calibration (isotonic/Platt) for confidence scores.
- Gradient boosting or sequence models (XGBoost, LightGBM, LSTM) as challengers.
- Additional assets, macro features, sentiment data and cross-asset signals.
- Automatic scheduled sync and drift monitoring.
- Backtesting with realistic transaction costs.
