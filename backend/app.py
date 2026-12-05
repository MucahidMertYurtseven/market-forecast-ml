"""Flask REST API and dashboard entry point."""

import logging
import math
import os
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from data_loader import (
    get_asset_by_symbol,
    load_ohlcv_frame,
    normalize_symbol,
    sync_symbol,
    validate_timeframe,
)
from db import ensure_schema, get_cursor
from errors import AppError, NotFoundError, ValidationError
from market_universe import (
    BIST100_AS_OF,
    BIST100_ASSETS,
    BIST100_QUICK_PICKS,
    BIST100_QUICK_PICK_SET,
    BIST100_SYMBOLS,
    validate_bist100_symbol,
)
from ml_pipeline import build_features, direction_label, train_and_predict

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(levelname)s %(name)s: %(message)s")

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["JSON_SORT_KEYS"] = False

MARKET_DATA_COLUMNS = [
    "open",
    "high",
    "low",
    "close",
    "volume",
    "sma_20",
    "sma_50",
    "ema_12",
    "bb_upper",
    "bb_lower",
    "rsi_14",
    "macd",
    "macd_signal",
    "macd_hist",
]


def _iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _num(value):
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _asset_or_404(symbol: str) -> dict:
    asset = get_asset_by_symbol(normalize_symbol(symbol))
    if asset is None:
        raise NotFoundError(f"Asset {symbol.upper()} is not registered. Sync it first.")
    return asset


def _serialize_asset(row: dict) -> dict:
    return {
        "id": row["id"],
        "symbol": row["symbol"],
        "name": row["name"],
        "asset_type": row["asset_type"],
        "created_at": _iso(row.get("created_at")),
        "latest_timestamps": {
            "1d": _iso(row.get("latest_daily")),
            "1h": _iso(row.get("latest_hourly")),
        },
    }


def _serialize_prediction(row: dict) -> dict:
    direction = int(row["predicted_direction"])
    confidence = _num(row["direction_probability"])
    actual = row.get("actual_pct_change")
    predicted = float(row["predicted_pct_change"])
    return {
        "id": row["id"],
        "model_run_id": row["model_run_id"],
        "base_timestamp": _iso(row["base_timestamp"]),
        "target_timestamp": _iso(row["target_timestamp"]),
        "predicted_direction": direction,
        "direction": "up" if direction == 1 else "down",
        "direction_label": direction_label(
            direction, confidence if confidence is not None else 0.0
        ),
        "direction_probability": confidence,
        "probability_up": _num(row["probability_up"]),
        "predicted_pct_change": predicted,
        "predicted_pct_change_percent": predicted * 100.0,
        "actual_pct_change": _num(actual),
        "actual_pct_change_percent": _num(actual) * 100.0 if actual is not None else None,
        "created_at": _iso(row["created_at"]),
    }


def _serialize_metrics(row: dict) -> dict:
    return {
        "model_run_id": row.get("run_id"),
        "algorithm": row["algorithm"],
        "accuracy": _num(row.get("accuracy")),
        "precision": _num(row.get("precision_score")),
        "recall": _num(row.get("recall_score")),
        "f1_score": _num(row.get("f1_score")),
        "rmse": _num(row.get("rmse")),
        "mae": _num(row.get("mae")),
        "r2_score": _num(row.get("r2_score")),
        "train_samples": row.get("train_samples"),
        "test_samples": row.get("test_samples"),
        "trained_at": _iso(row.get("trained_at")),
    }


def _latest_prediction(asset_id: int, timeframe: str) -> dict | None:
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT p.*,
                   m.id AS run_id,
                   m.algorithm, m.accuracy, m.precision_score, m.recall_score,
                   m.f1_score, m.rmse, m.mae, m.r2_score, m.train_samples,
                   m.test_samples, m.trained_at
            FROM predictions p
            JOIN model_runs m ON m.id = p.model_run_id
            WHERE p.asset_id = %s AND p.timeframe = %s
            ORDER BY p.created_at DESC, p.id DESC
            LIMIT 1;
            """,
            (asset_id, timeframe),
        )
        return cursor.fetchone()


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    database_status = "connected"
    status_code = 200
    try:
        with get_cursor() as cursor:
            cursor.execute("SELECT 1;")
            cursor.fetchone()
    except Exception:
        app.logger.exception("Health check database failure")
        database_status = "unavailable"
        status_code = 503

    return (
        jsonify(
            {
                "status": "ok" if status_code == 200 else "degraded",
                "database": database_status,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        status_code,
    )


@app.get("/api/assets")
def list_assets():
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT a.id, a.symbol, a.name, a.asset_type, a.created_at,
                   (SELECT MAX(o.timestamp) FROM ohlcv_data o
                    WHERE o.asset_id = a.id AND o.timeframe = '1d') AS latest_daily,
                   (SELECT MAX(o.timestamp) FROM ohlcv_data o
                    WHERE o.asset_id = a.id AND o.timeframe = '1h') AS latest_hourly
            FROM assets a
            WHERE a.symbol = ANY(%s)
            ORDER BY a.symbol ASC;
            """,
            (list(BIST100_SYMBOLS),),
        )
        rows = cursor.fetchall()

    return jsonify({"assets": [_serialize_asset(row) for row in rows]})


@app.get("/api/universe")
def universe():
    """Return the complete BIST100 allowlist used by the backend."""
    specs = {asset.symbol: asset for asset in BIST100_ASSETS}
    assets = []
    for symbol in BIST100_SYMBOLS:
        spec = specs[symbol]
        assets.append(
            {
                "symbol": spec.symbol,
                "name": spec.name,
                "asset_type": spec.asset_type,
                "quick_pick": symbol in BIST100_QUICK_PICK_SET,
                "quick_pick_order": (
                    BIST100_QUICK_PICKS.index(symbol)
                    if symbol in BIST100_QUICK_PICK_SET
                    else None
                ),
            }
        )

    return jsonify(
        {
            "as_of": BIST100_AS_OF,
            "count": len(assets),
            "stocks": len(assets) - 1,
            "index": "XU100.IS",
            "quick_picks": list(BIST100_QUICK_PICKS),
            "assets": assets,
        }
    )


@app.post("/api/sync")
def sync_asset():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a JSON object with 'symbol' and 'timeframe'.")

    symbol = payload.get("symbol")
    if not symbol:
        raise ValidationError("'symbol' is required.")

    symbol = validate_bist100_symbol(symbol)
    timeframe = validate_timeframe(payload.get("timeframe", "1d"))

    sync_result = sync_symbol(symbol, timeframe)
    training_result = train_and_predict(symbol, timeframe)

    return (
        jsonify(
            {
                "asset": training_result["asset"],
                "sync": sync_result,
                "model_run": training_result["model_run"],
                "prediction": training_result["prediction"],
            }
        ),
        200,
    )


@app.get("/api/market-data/<symbol>")
def market_data(symbol: str):
    symbol = validate_bist100_symbol(symbol)
    timeframe = validate_timeframe(request.args.get("timeframe", "1d"))

    raw_limit = request.args.get("limit", "365")
    try:
        limit = int(raw_limit)
    except (TypeError, ValueError) as exc:
        raise ValidationError("'limit' must be an integer.") from exc
    if limit < 30 or limit > 2000:
        raise ValidationError("'limit' must be between 30 and 2000.")

    asset = _asset_or_404(symbol)
    frame = load_ohlcv_frame(asset["id"], timeframe, limit=limit + 120)
    if frame.empty:
        raise NotFoundError(
            f"No {timeframe} data for {symbol}. Run POST /api/sync first."
        )

    engineered = build_features(frame, timeframe).tail(limit)
    records = []
    for timestamp, row in engineered.iterrows():
        record = {"timestamp": timestamp.isoformat()}
        for column in MARKET_DATA_COLUMNS:
            record[column] = _num(row.get(column))
        records.append(record)

    latest_row = engineered.iloc[-1]
    latest_indicators = {
        "as_of": engineered.index[-1].isoformat(),
        "rsi_14": _num(latest_row.get("rsi_14")),
        "macd": _num(latest_row.get("macd")),
        "macd_signal": _num(latest_row.get("macd_signal")),
        "macd_hist": _num(latest_row.get("macd_hist")),
    }

    latest = _latest_prediction(asset["id"], timeframe)

    return jsonify(
        {
            "symbol": symbol,
            "timeframe": timeframe,
            "asset": {
                "id": asset["id"],
                "name": asset["name"],
                "asset_type": asset["asset_type"],
            },
            "count": len(records),
            "latest_indicators": latest_indicators,
            "data": records,
            "latest_prediction": _serialize_prediction(latest) if latest else None,
        }
    )


@app.get("/api/predictions/<symbol>")
def predictions(symbol: str):
    symbol = validate_bist100_symbol(symbol)
    timeframe = validate_timeframe(request.args.get("timeframe", "1d"))
    asset = _asset_or_404(symbol)

    latest = _latest_prediction(asset["id"], timeframe)
    if latest is None:
        raise NotFoundError(
            f"No prediction for {symbol} ({timeframe}). Run POST /api/sync first."
        )

    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT *
            FROM predictions
            WHERE asset_id = %s AND timeframe = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 20;
            """,
            (asset["id"], timeframe),
        )
        history_rows = cursor.fetchall()

    return jsonify(
        {
            "symbol": symbol,
            "timeframe": timeframe,
            "asset": {
                "id": asset["id"],
                "name": asset["name"],
                "asset_type": asset["asset_type"],
            },
            "prediction": _serialize_prediction(latest),
            "model_metrics": _serialize_metrics(latest),
            "history": [_serialize_prediction(row) for row in history_rows],
        }
    )


@app.errorhandler(AppError)
def handle_app_error(exc: AppError):
    return jsonify({"error": {"code": exc.code, "message": exc.message}}), exc.status_code


@app.errorhandler(HTTPException)
def handle_http_error(exc: HTTPException):
    if request.path.startswith("/api/"):
        return (
            jsonify(
                {
                    "error": {
                        "code": exc.name.lower().replace(" ", "_"),
                        "message": exc.description,
                    }
                }
            ),
            exc.code,
        )
    return exc


@app.errorhandler(Exception)
def handle_unexpected_error(exc: Exception):
    app.logger.exception("Unhandled application error")
    return (
        jsonify(
            {
                "error": {
                    "code": "internal_error",
                    "message": "Unexpected server error. Check the application logs.",
                }
            }
        ),
        500,
    )


def _initialize_database() -> None:
    if os.getenv("TESTING") == "1":
        return
    try:
        ensure_schema()
        app.logger.info("Database schema is ready.")
    except Exception:
        app.logger.exception(
            "Database initialization failed at startup; check DB_HOST and credentials."
        )


_initialize_database()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
