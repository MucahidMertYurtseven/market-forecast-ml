"""Feature engineering and dual Random Forest training pipeline."""

import argparse
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from psycopg2.extras import Json
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)

from config import MODEL_DIR
from data_loader import (
    get_asset_by_symbol,
    load_ohlcv_frame,
    validate_timeframe,
)
from db import get_cursor
from errors import InsufficientDataError, NotFoundError
from market_calendar import next_target_timestamp
from market_universe import validate_bist100_symbol

logger = logging.getLogger(__name__)

MIN_HISTORY_ROWS = 300
MIN_TRAIN_ROWS = 120
TRAIN_RATIO = 0.80
RANDOM_STATE = 42
NEUTRAL_CONFIDENCE_MAX = 0.52


def direction_label(direction: int, confidence: float) -> str:
    """Map the raw classifier direction to the label shown in the dashboard."""
    if confidence <= NEUTRAL_CONFIDENCE_MAX:
        return "neutral"
    return "up" if int(direction) == 1 else "down"


CLASSIFIER_PARAMS = {
    "n_estimators": 300,
    "max_depth": 8,
    "min_samples_leaf": 5,
    "class_weight": "balanced",
    "random_state": RANDOM_STATE,
    "n_jobs": -1,
}

REGRESSOR_PARAMS = {
    "n_estimators": 300,
    "max_depth": 10,
    "min_samples_leaf": 5,
    "random_state": RANDOM_STATE,
    "n_jobs": -1,
}

BASE_FEATURES = [
    "ret_1",
    "ret_2",
    "ret_3",
    "ret_5",
    "ret_10",
    "log_ret_1",
    "sma_5_ratio",
    "sma_10_ratio",
    "sma_20_ratio",
    "sma_50_ratio",
    "ema_12_ratio",
    "ema_26_ratio",
    "ema_spread",
    "rsi_14",
    "macd_norm",
    "macd_signal_norm",
    "macd_hist_norm",
    "bb_width",
    "bb_percent",
    "atr_pct",
    "volatility_5",
    "volatility_20",
    "volume_change",
    "volume_sma_20_ratio",
    "hl_range",
    "co_change",
]

INTRADAY_FEATURES = ["hour_sin", "hour_cos", "dow_sin", "dow_cos"]


def get_feature_columns(timeframe: str) -> list[str]:
    if timeframe == "1h":
        return BASE_FEATURES + INTRADAY_FEATURES
    return list(BASE_FEATURES)


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()

    rs = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100.0)
    rsi = rsi.mask((avg_loss == 0) & (avg_gain == 0), 50.0)
    rsi = rsi.mask(avg_gain.isna() | avg_loss.isna())
    return rsi


def build_features(frame: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """Create leakage-free technical indicators and next-period targets."""
    timeframe = validate_timeframe(timeframe)
    data = frame.copy()
    data = data.sort_index()

    close = data["close"].astype(float)
    high = data["high"].astype(float)
    low = data["low"].astype(float)
    open_price = data["open"].astype(float)

    for window in (1, 2, 3, 5, 10):
        data[f"ret_{window}"] = close.pct_change(window)
    data["log_ret_1"] = np.log(close / close.shift(1))

    for window in (5, 10, 20, 50):
        sma = close.rolling(window, min_periods=window).mean()
        data[f"sma_{window}_ratio"] = (close / sma) - 1.0
        if window in (20, 50):
            data[f"sma_{window}"] = sma

    ema_12 = close.ewm(span=12, adjust=False, min_periods=12).mean()
    ema_26 = close.ewm(span=26, adjust=False, min_periods=26).mean()
    data["ema_12"] = ema_12
    data["ema_12_ratio"] = (close / ema_12) - 1.0
    data["ema_26_ratio"] = (close / ema_26) - 1.0
    data["ema_spread"] = (ema_12 - ema_26) / close

    data["rsi_14"] = _rsi(close, 14)

    macd = ema_12 - ema_26
    macd_signal = macd.ewm(span=9, adjust=False, min_periods=9).mean()
    macd_hist = macd - macd_signal
    data["macd"] = macd
    data["macd_signal"] = macd_signal
    data["macd_hist"] = macd_hist
    data["macd_norm"] = macd / close
    data["macd_signal_norm"] = macd_signal / close
    data["macd_hist_norm"] = macd_hist / close

    mid = close.rolling(20, min_periods=20).mean()
    std = close.rolling(20, min_periods=20).std(ddof=0)
    upper = mid + 2.0 * std
    lower = mid - 2.0 * std
    data["bb_upper"] = upper
    data["bb_lower"] = lower
    band_width = (upper - lower).replace(0.0, np.nan)
    data["bb_width"] = band_width / mid.replace(0.0, np.nan)
    data["bb_percent"] = (close - lower) / band_width

    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = true_range.ewm(alpha=1.0 / 14, adjust=False, min_periods=14).mean()
    data["atr_pct"] = atr / close

    data["volatility_5"] = data["ret_1"].rolling(5, min_periods=5).std()
    data["volatility_20"] = data["ret_1"].rolling(20, min_periods=20).std()

    volume = data["volume"].astype(float)
    safe_volume = volume.where(volume > 0)
    data["volume_change"] = (
        safe_volume.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
    )
    volume_sma_20 = volume.rolling(20, min_periods=20).mean()
    volume_ratio = volume / volume_sma_20
    data["volume_sma_20_ratio"] = volume_ratio.where(volume_sma_20 != 0, 1.0)

    data["hl_range"] = (high - low) / close
    data["co_change"] = (close - open_price) / open_price.replace(0.0, np.nan)

    if timeframe == "1h":
        timestamps = pd.to_datetime(data.index, utc=True)
        hour = timestamps.hour.to_numpy()
        day_of_week = timestamps.day_of_week.to_numpy()
        data["hour_sin"] = np.sin(2.0 * np.pi * hour / 24.0)
        data["hour_cos"] = np.cos(2.0 * np.pi * hour / 24.0)
        data["dow_sin"] = np.sin(2.0 * np.pi * day_of_week / 7.0)
        data["dow_cos"] = np.cos(2.0 * np.pi * day_of_week / 7.0)

    next_close = close.shift(-1)
    data["target_pct_change"] = (next_close / close) - 1.0
    data["target_direction"] = np.where(
        data["target_pct_change"].notna(),
        (data["target_pct_change"] > 0).astype(int),
        np.nan,
    )

    feature_columns = get_feature_columns(timeframe)
    data[feature_columns] = data[feature_columns].replace([np.inf, -np.inf], np.nan)
    return data


def _finite(value):
    if value is None:
        return None
    value = float(value)
    return value if np.isfinite(value) else None


def _evaluate_classifier(y_true, y_pred) -> dict:
    return {
        "accuracy": _finite(accuracy_score(y_true, y_pred)),
        "precision": _finite(precision_score(y_true, y_pred, zero_division=0)),
        "recall": _finite(recall_score(y_true, y_pred, zero_division=0)),
        "f1_score": _finite(f1_score(y_true, y_pred, zero_division=0)),
    }


def _evaluate_regressor(y_true, y_pred) -> dict:
    return {
        "rmse": _finite(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": _finite(mean_absolute_error(y_true, y_pred)),
        "r2_score": _finite(r2_score(y_true, y_pred)),
    }


def _model_filename(symbol: str, timeframe: str, task: str) -> str:
    safe_symbol = re.sub(r"[^A-Za-z0-9]+", "_", symbol).strip("_")
    return f"{safe_symbol}_{timeframe}_{task}.pkl"


def _save_artifact(path: Path, model, symbol: str, timeframe: str, task: str, features: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model": model,
        "features": features,
        "symbol": symbol,
        "timeframe": timeframe,
        "task": task,
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(bundle, path)
    return path


def _persist_results(
    asset_id: int,
    timeframe: str,
    metrics: dict,
    features: list[str],
    train_samples: int,
    test_samples: int,
    classifier_path: Path,
    regressor_path: Path,
    base_timestamp: pd.Timestamp,
    target_timestamp: pd.Timestamp,
    direction: int,
    direction_probability: float,
    probability_up: float,
    predicted_pct_change: float,
) -> tuple[dict, dict]:
    hyperparameters = {
        "classifier": CLASSIFIER_PARAMS,
        "regressor": REGRESSOR_PARAMS,
        "train_ratio": TRAIN_RATIO,
        "random_state": RANDOM_STATE,
    }
    with get_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO model_runs (
                asset_id, timeframe, algorithm, train_samples, test_samples,
                accuracy, precision_score, recall_score, f1_score,
                rmse, mae, r2_score, hyperparameters, feature_columns,
                classification_model_path, regression_model_path
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, trained_at;
            """,
            (
                asset_id,
                timeframe,
                "RandomForest",
                train_samples,
                test_samples,
                metrics["accuracy"],
                metrics["precision"],
                metrics["recall"],
                metrics["f1_score"],
                metrics["rmse"],
                metrics["mae"],
                metrics["r2_score"],
                Json(hyperparameters),
                Json(features),
                str(classifier_path),
                str(regressor_path),
            ),
        )
        model_run = cursor.fetchone()

        cursor.execute(
            """
            INSERT INTO predictions (
                model_run_id, asset_id, timeframe, base_timestamp, target_timestamp,
                predicted_direction, direction_probability, probability_up,
                predicted_pct_change
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (asset_id, timeframe, base_timestamp)
            DO UPDATE SET
                model_run_id = EXCLUDED.model_run_id,
                target_timestamp = EXCLUDED.target_timestamp,
                predicted_direction = EXCLUDED.predicted_direction,
                direction_probability = EXCLUDED.direction_probability,
                probability_up = EXCLUDED.probability_up,
                predicted_pct_change = EXCLUDED.predicted_pct_change,
                created_at = NOW()
            RETURNING id, created_at;
            """,
            (
                model_run["id"],
                asset_id,
                timeframe,
                base_timestamp.to_pydatetime(),
                target_timestamp.to_pydatetime(),
                direction,
                direction_probability,
                probability_up,
                predicted_pct_change,
            ),
        )
        prediction = cursor.fetchone()

    return model_run, prediction


def train_and_predict(symbol: str, timeframe: str) -> dict:
    """Train classification/regression models and persist the next-period forecast."""
    symbol = validate_bist100_symbol(symbol)
    timeframe = validate_timeframe(timeframe)

    asset = get_asset_by_symbol(symbol)
    if asset is None:
        raise NotFoundError(f"Asset {symbol} is not registered. Sync it first.")

    frame = load_ohlcv_frame(asset["id"], timeframe)
    if len(frame) < MIN_HISTORY_ROWS:
        raise InsufficientDataError(
            f"{symbol} ({timeframe}) has {len(frame)} bars; at least {MIN_HISTORY_ROWS} are required."
        )

    features = get_feature_columns(timeframe)
    engineered = build_features(frame, timeframe)
    data = engineered.dropna(subset=features + ["target_pct_change"]).copy()
    data["target_direction"] = data["target_direction"].astype(int)

    if len(data) < MIN_TRAIN_ROWS:
        raise InsufficientDataError(
            f"Only {len(data)} labeled rows are available for {symbol} ({timeframe}); "
            f"at least {MIN_TRAIN_ROWS} are required."
        )

    split_index = int(len(data) * TRAIN_RATIO)
    if split_index < 60 or (len(data) - split_index) < 20:
        raise InsufficientDataError(
            f"Not enough rows for a chronological {int(TRAIN_RATIO * 100)}/{int((1 - TRAIN_RATIO) * 100)} split."
        )

    train = data.iloc[:split_index]
    test = data.iloc[split_index:]

    x_train = train[features].to_numpy(dtype=float)
    x_test = test[features].to_numpy(dtype=float)
    y_train_direction = train["target_direction"].to_numpy(dtype=int)
    y_test_direction = test["target_direction"].to_numpy(dtype=int)
    y_train_return = train["target_pct_change"].to_numpy(dtype=float)
    y_test_return = test["target_pct_change"].to_numpy(dtype=float)

    classifier = RandomForestClassifier(**CLASSIFIER_PARAMS)
    classifier.fit(x_train, y_train_direction)
    classifier_metrics = _evaluate_classifier(
        y_test_direction, classifier.predict(x_test)
    )

    regressor = RandomForestRegressor(**REGRESSOR_PARAMS)
    regressor.fit(x_train, y_train_return)
    regressor_metrics = _evaluate_regressor(y_test_return, regressor.predict(x_test))

    # Refit on all labeled rows for the freshest possible forecast. Reported metrics
    # continue to come from the untouched chronological holdout.
    final_classifier = RandomForestClassifier(**CLASSIFIER_PARAMS)
    final_classifier.fit(data[features].to_numpy(dtype=float), data["target_direction"])
    final_regressor = RandomForestRegressor(**REGRESSOR_PARAMS)
    final_regressor.fit(data[features].to_numpy(dtype=float), data["target_pct_change"])

    valid_features = engineered[features].dropna()
    if valid_features.empty:
        raise InsufficientDataError("No complete feature row is available for prediction.")

    latest_row = valid_features.iloc[[-1]]
    latest_values = latest_row.to_numpy(dtype=float)
    base_timestamp = valid_features.index[-1]
    direction = int(final_classifier.predict(latest_values)[0])

    probabilities = final_classifier.predict_proba(latest_values)[0]
    class_list = list(final_classifier.classes_)
    probability_up = float(probabilities[class_list.index(1)]) if 1 in class_list else 0.0
    direction_probability = (
        float(probabilities[class_list.index(direction)]) if direction in class_list else float(max(probabilities))
    )
    predicted_pct_change = float(final_regressor.predict(latest_values)[0])
    target_timestamp = next_target_timestamp(
        symbol,
        timeframe,
        base_timestamp,
        frame=frame,
    )

    model_dir = Path(MODEL_DIR)
    classifier_path = _save_artifact(
        model_dir / _model_filename(symbol, timeframe, "classification"),
        final_classifier,
        symbol,
        timeframe,
        "classification",
        features,
    )
    regressor_path = _save_artifact(
        model_dir / _model_filename(symbol, timeframe, "regression"),
        final_regressor,
        symbol,
        timeframe,
        "regression",
        features,
    )

    metrics = {**classifier_metrics, **regressor_metrics}
    model_run, prediction = _persist_results(
        asset_id=asset["id"],
        timeframe=timeframe,
        metrics=metrics,
        features=features,
        train_samples=len(train),
        test_samples=len(test),
        classifier_path=classifier_path,
        regressor_path=regressor_path,
        base_timestamp=base_timestamp,
        target_timestamp=target_timestamp,
        direction=direction,
        direction_probability=direction_probability,
        probability_up=probability_up,
        predicted_pct_change=predicted_pct_change,
    )

    result = {
        "asset": {
            "id": asset["id"],
            "symbol": asset["symbol"],
            "name": asset["name"],
            "asset_type": asset["asset_type"],
        },
        "model_run": {
            "id": model_run["id"],
            "algorithm": "RandomForest",
            "accuracy": metrics["accuracy"],
            "precision": metrics["precision"],
            "recall": metrics["recall"],
            "f1_score": metrics["f1_score"],
            "rmse": metrics["rmse"],
            "mae": metrics["mae"],
            "r2_score": metrics["r2_score"],
            "train_samples": len(train),
            "test_samples": len(test),
            "trained_at": model_run["trained_at"].isoformat(),
            "model_paths": {
                "classification": str(classifier_path),
                "regression": str(regressor_path),
            },
        },
        "prediction": {
            "id": prediction["id"],
            "base_timestamp": base_timestamp.isoformat(),
            "target_timestamp": target_timestamp.isoformat(),
            "predicted_direction": direction,
            "direction": "up" if direction == 1 else "down",
            "direction_label": direction_label(direction, direction_probability),
            "direction_probability": direction_probability,
            "probability_up": probability_up,
            "predicted_pct_change": predicted_pct_change,
            "predicted_pct_change_percent": predicted_pct_change * 100.0,
            "created_at": prediction["created_at"].isoformat(),
        },
    }
    logger.info(
        "Trained %s %s: accuracy=%s f1=%s rmse=%s",
        symbol,
        timeframe,
        metrics["accuracy"],
        metrics["f1_score"],
        metrics["rmse"],
    )
    return result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Train Random Forest models and persist a forecast."
    )
    parser.add_argument("--symbol", required=True, help="BIST100 ticker, e.g. THYAO.IS or XU100.IS")
    parser.add_argument("--timeframe", default="1d", choices=("1d", "1h"))
    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = _build_parser().parse_args()
    result = train_and_predict(args.symbol, args.timeframe)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
