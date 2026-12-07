"""Flask REST API and dashboard entry point."""

import io
import logging
import math
import os
import re
from datetime import datetime, timezone

from flask import Flask, jsonify, redirect, render_template, request, send_file, session, url_for
from werkzeug.exceptions import HTTPException

from auth import (
    add_to_watchlist,
    create_user,
    current_user,
    get_user_by_username,
    get_watchlist,
    login_required,
    remove_from_watchlist,
    verify_password,
)
from chart import render_price_chart
from config import SECRET_KEY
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
    BIST100_SYMBOLS,
    validate_bist100_symbol,
)
from ml_pipeline import direction_label, train_and_predict

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(levelname)s %(name)s: %(message)s")

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["JSON_SORT_KEYS"] = False
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

MARKET_DATA_COLUMNS = ["open", "high", "low", "close", "volume"]
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,32}$")
MIN_PASSWORD_LENGTH = 6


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


def _serialize_prediction(row: dict) -> dict:
    direction = int(row["predicted_direction"])
    confidence = _num(row["direction_probability"])
    label = direction_label(direction, confidence if confidence is not None else 0.0)
    actual_change = _num(row.get("actual_pct_change"))

    actual_direction = None
    result = "pending"
    if actual_change is not None:
        actual_direction = "up" if actual_change > 0 else "down"
        if label == "neutral":
            result = "neutral"
        else:
            result = "correct" if (actual_change > 0) == (direction == 1) else "wrong"

    return {
        "id": row["id"],
        "model_run_id": row["model_run_id"],
        "base_timestamp": _iso(row["base_timestamp"]),
        "target_timestamp": _iso(row["target_timestamp"]),
        "predicted_direction": direction,
        "direction": "up" if direction == 1 else "down",
        "direction_label": label,
        "direction_probability": confidence,
        "probability_up": _num(row["probability_up"]),
        "actual_close": _num(row.get("actual_close")),
        "actual_pct_change": actual_change,
        "actual_direction": actual_direction,
        "result": result,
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
                   m.f1_score, m.train_samples, m.test_samples, m.trained_at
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
@login_required
def index():
    return render_template("index.html", username=session["username"])


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user() is not None:
        return redirect(url_for("index"))

    error = None
    next_url = request.values.get("next", "")
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = get_user_by_username(username) if username else None
        if user is not None and verify_password(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            target = (
                next_url
                if next_url.startswith("/")
                and not next_url.startswith("//")
                and "\\" not in next_url
                else url_for("index")
            )
            return redirect(target)
        error = "Invalid username or password."

    return render_template("login.html", error=error, next=next_url)


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user() is not None:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not USERNAME_PATTERN.fullmatch(username):
            error = "Username must be 3-32 characters using letters, digits or underscores."
        elif len(password) < MIN_PASSWORD_LENGTH:
            error = f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
        elif password != confirm_password:
            error = "Passwords do not match."
        elif get_user_by_username(username) is not None:
            error = "That username is already taken."
        else:
            user = create_user(username, password)
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("index"))

    return render_template("register.html", error=error)


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/api/watchlist")
@login_required
def watchlist():
    return jsonify({"symbols": get_watchlist(current_user()["id"])})


@app.post("/api/watchlist")
@login_required
def watchlist_add():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not payload.get("symbol"):
        raise ValidationError("'symbol' is required.")
    user_id = current_user()["id"]
    add_to_watchlist(user_id, payload["symbol"])
    return jsonify({"symbols": get_watchlist(user_id)})


@app.delete("/api/watchlist/<symbol>")
@login_required
def watchlist_remove(symbol: str):
    user_id = current_user()["id"]
    remove_from_watchlist(user_id, symbol)
    return jsonify({"symbols": get_watchlist(user_id)})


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


@app.get("/api/universe")
@login_required
def universe():
    """Return the complete BIST100 allowlist used by the backend."""
    specs = {asset.symbol: asset for asset in BIST100_ASSETS}
    assets = [
        {
            "symbol": specs[symbol].symbol,
            "name": specs[symbol].name,
            "asset_type": specs[symbol].asset_type,
        }
        for symbol in BIST100_SYMBOLS
    ]

    return jsonify(
        {
            "as_of": BIST100_AS_OF,
            "count": len(assets),
            "stocks": len(assets) - 1,
            "index": "XU100.IS",
            "assets": assets,
        }
    )


@app.post("/api/sync")
@login_required
def sync_asset():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a JSON object with a 'symbol'.")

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
                "prediction": _serialize_prediction(training_result["prediction"]),
            }
        ),
        200,
    )


@app.get("/api/market-data/<symbol>")
@login_required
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
    frame = load_ohlcv_frame(asset["id"], timeframe, limit=limit)
    if frame.empty:
        raise NotFoundError(
            f"No {timeframe} data for {symbol}. Run POST /api/sync first."
        )

    records = []
    for timestamp, row in frame.iterrows():
        record = {"timestamp": timestamp.isoformat()}
        for column in MARKET_DATA_COLUMNS:
            record[column] = _num(row.get(column))
        records.append(record)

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
            "data": records,
            "latest_prediction": _serialize_prediction(latest) if latest else None,
        }
    )


@app.get("/api/chart/<symbol>")
@login_required
def price_chart(symbol: str):
    symbol = validate_bist100_symbol(symbol)
    timeframe = validate_timeframe(request.args.get("timeframe", "1d"))
    asset = _asset_or_404(symbol)

    frame = load_ohlcv_frame(asset["id"], timeframe, limit=365)
    if frame.empty:
        raise NotFoundError(
            f"No {timeframe} data for {symbol}. Run POST /api/sync first."
        )

    image = render_price_chart(frame)
    return send_file(io.BytesIO(image), mimetype="image/png", max_age=0)


@app.get("/api/predictions/<symbol>")
@login_required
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
            SELECT p.*
            FROM predictions p
            WHERE p.asset_id = %s AND p.timeframe = %s
            ORDER BY p.created_at DESC, p.id DESC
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
