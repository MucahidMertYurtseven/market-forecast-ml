"""Yahoo Finance ingestion with incremental PostgreSQL upserts."""

import argparse
import json
import logging
import re
import time
from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf
from psycopg2.extras import RealDictCursor, execute_values

from config import SUPPORTED_TIMEFRAMES
from db import get_connection, get_cursor
from errors import DataNotFoundError, NotFoundError, UpstreamDataError, ValidationError
from market_universe import get_asset_spec, validate_bist100_symbol

logger = logging.getLogger(__name__)

OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]
FULL_PERIODS = {"1d": "10y", "1h": "730d"}
SYNC_OVERLAP = {"1d": timedelta(days=7), "1h": timedelta(days=3)}
SYMBOL_PATTERN = re.compile(r"^[A-Z0-9^=.\-]{1,20}$")

CRYPTO_QUOTES = ("-USD", "-EUR", "-GBP", "-TRY", "-BTC", "-ETH")
INDEX_PREFIXES = ("^",)


def normalize_symbol(symbol: str) -> str:
    """Validate and upper-case a Yahoo Finance ticker."""
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValidationError("symbol is required and must be a non-empty string.")
    normalized = symbol.strip().upper()
    if not SYMBOL_PATTERN.fullmatch(normalized):
        raise ValidationError(
            "symbol contains invalid characters. Use letters, digits and . - = ^ only."
        )
    return normalized


def validate_timeframe(timeframe: str) -> str:
    if timeframe not in SUPPORTED_TIMEFRAMES:
        raise ValidationError(
            f"timeframe must be one of: {', '.join(SUPPORTED_TIMEFRAMES)}."
        )
    return timeframe


def infer_asset_type(symbol: str) -> str:
    """Infer a coarse asset class from a Yahoo Finance ticker."""
    symbol = symbol.upper()
    if symbol.endswith(CRYPTO_QUOTES):
        return "crypto"
    if symbol.endswith("=F"):
        return "commodity"
    if symbol.endswith("=X"):
        return "forex"
    if symbol.startswith(INDEX_PREFIXES):
        return "index"
    return "stock"


def _flatten_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Handle yfinance's optional MultiIndex columns for single tickers."""
    if isinstance(frame.columns, pd.MultiIndex):
        level_zero = list(frame.columns.get_level_values(0))
        if "Close" in level_zero:
            frame.columns = level_zero
        else:
            frame.columns = frame.columns.get_level_values(1)
    frame.columns = [str(column).lower() for column in frame.columns]
    return frame


def fetch_ohlcv(symbol: str, timeframe: str, start: datetime | None = None) -> pd.DataFrame:
    """Download OHLCV bars, returning a UTC-indexed, cleaned DataFrame."""
    symbol = normalize_symbol(symbol)
    timeframe = validate_timeframe(timeframe)

    kwargs = {
        "interval": timeframe,
        "auto_adjust": True,
        "progress": False,
        "threads": False,
    }
    if start is not None:
        kwargs["start"] = start.strftime("%Y-%m-%d")
    else:
        kwargs["period"] = FULL_PERIODS[timeframe]

    raw = pd.DataFrame()
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            raw = yf.download(symbol, **kwargs)
            if raw is not None and not raw.empty:
                break
        except Exception as exc:  # network/rate-limit failures from yfinance
            last_error = exc
            logger.warning("yfinance download failed (attempt %s): %s", attempt + 1, exc)
            time.sleep(1.5 * (attempt + 1))

    if raw is None or raw.empty:
        if last_error is not None:
            raise UpstreamDataError(f"Failed to fetch data for {symbol}: {last_error}")
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    frame = _flatten_columns(raw.copy())
    missing = [column for column in ("open", "high", "low", "close") if column not in frame.columns]
    if missing:
        raise UpstreamDataError(
            f"Yahoo Finance response for {symbol} is missing columns: {', '.join(missing)}."
        )

    if "volume" not in frame.columns:
        frame["volume"] = 0.0

    frame = frame[OHLCV_COLUMNS].apply(pd.to_numeric, errors="coerce")
    frame = frame.dropna(subset=["open", "high", "low", "close"])
    frame = frame[frame["close"] > 0]
    frame["volume"] = frame["volume"].fillna(0.0)
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()

    if frame.empty:
        return frame

    if timeframe == "1d":
        # Keep the exchange's calendar date and anchor it at midnight UTC.
        local_dates = pd.Index(frame.index.date)
        frame.index = pd.to_datetime(local_dates, utc=True)
    else:
        frame.index = pd.to_datetime(frame.index, utc=True)

    frame.index.name = "timestamp"
    return frame


def _get_or_create_asset(cursor, symbol: str) -> dict:
    cursor.execute(
        "SELECT id, symbol, name, asset_type FROM assets WHERE symbol = %s;",
        (symbol,),
    )
    asset = cursor.fetchone()
    if asset:
        return asset

    spec = get_asset_spec(symbol)
    if spec is None:
        raise ValidationError(f"{symbol} is not part of the current BIST100 universe.")

    cursor.execute(
        """
        INSERT INTO assets (symbol, name, asset_type)
        VALUES (%s, %s, %s)
        RETURNING id, symbol, name, asset_type;
        """,
        (spec.symbol, spec.name, spec.asset_type),
    )
    return cursor.fetchone()


def get_asset_by_symbol(symbol: str) -> dict | None:
    symbol = normalize_symbol(symbol)
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT id, symbol, name, asset_type, created_at
            FROM assets
            WHERE symbol = %s;
            """,
            (symbol,),
        )
        return cursor.fetchone()


def load_ohlcv_frame(asset_id: int, timeframe: str, limit: int | None = None) -> pd.DataFrame:
    """Read OHLCV bars ordered chronologically as a DataFrame indexed by timestamp."""
    base_query = """
        SELECT timestamp, open, high, low, close, volume
        FROM ohlcv_data
        WHERE asset_id = %s AND timeframe = %s
    """
    with get_cursor() as cursor:
        if limit is not None:
            cursor.execute(
                f"SELECT * FROM ({base_query} ORDER BY timestamp DESC LIMIT %s) recent "
                "ORDER BY timestamp ASC;",
                (asset_id, timeframe, int(limit)),
            )
        else:
            cursor.execute(
                f"{base_query} ORDER BY timestamp ASC;",
                (asset_id, timeframe),
            )
        rows = cursor.fetchall()

    frame = pd.DataFrame(rows)
    if frame.empty:
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    frame = frame.set_index("timestamp").sort_index()
    for column in OHLCV_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["volume"] = frame["volume"].fillna(0.0)
    return frame


def load_ohlcv(symbol: str, timeframe: str, limit: int | None = None) -> tuple[dict, pd.DataFrame]:
    """Resolve an asset by ticker and load its OHLCV frame."""
    symbol = validate_bist100_symbol(symbol)
    timeframe = validate_timeframe(timeframe)
    asset = get_asset_by_symbol(symbol)
    if asset is None:
        raise NotFoundError(f"Asset {symbol.upper()} is not registered. Sync it first.")
    return asset, load_ohlcv_frame(asset["id"], timeframe, limit=limit)


def _upsert_ohlcv(cursor, asset_id: int, timeframe: str, frame: pd.DataFrame) -> int:
    records = []
    for timestamp, row in frame.iterrows():
        volume = None if pd.isna(row["volume"]) else float(row["volume"])
        records.append(
            (
                asset_id,
                timeframe,
                timestamp.to_pydatetime(),
                float(row["open"]),
                float(row["high"]),
                float(row["low"]),
                float(row["close"]),
                volume,
            )
        )

    if not records:
        return 0

    execute_values(
        cursor,
        """
        INSERT INTO ohlcv_data
            (asset_id, timeframe, timestamp, open, high, low, close, volume)
        VALUES %s
        ON CONFLICT (asset_id, timeframe, timestamp)
        DO UPDATE SET
            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            volume = EXCLUDED.volume;
        """,
        records,
        page_size=500,
    )
    return len(records)


def backfill_actual_changes(cursor, asset_id: int, timeframe: str) -> int:
    """Fill actual returns for predictions whose next bar is now available."""
    cursor.execute(
        """
        WITH candidates AS (
            SELECT p.id,
                   next_bar.timestamp AS next_timestamp,
                   next_bar.close AS next_close,
                   base_bar.close AS base_close
            FROM predictions p
            JOIN ohlcv_data base_bar
              ON base_bar.asset_id = p.asset_id
             AND base_bar.timeframe = p.timeframe
             AND base_bar.timestamp = p.base_timestamp
            JOIN LATERAL (
                SELECT timestamp, close
                FROM ohlcv_data candidate
                WHERE candidate.asset_id = p.asset_id
                  AND candidate.timeframe = p.timeframe
                  AND candidate.timestamp > p.base_timestamp
                ORDER BY candidate.timestamp ASC
                LIMIT 1
            ) next_bar ON TRUE
            WHERE p.actual_pct_change IS NULL
              AND p.asset_id = %s
              AND p.timeframe = %s
              AND (base_bar.close <> 0)
        )
        UPDATE predictions AS p
        SET actual_pct_change = (candidates.next_close / candidates.base_close) - 1,
            target_timestamp = candidates.next_timestamp
        FROM candidates
        WHERE p.id = candidates.id;
        """,
        (asset_id, timeframe),
    )
    return cursor.rowcount


def _latest_timestamp(cursor, asset_id: int, timeframe: str):
    cursor.execute(
        "SELECT MAX(timestamp) AS latest FROM ohlcv_data WHERE asset_id = %s AND timeframe = %s;",
        (asset_id, timeframe),
    )
    return cursor.fetchone()["latest"]


def sync_symbol(symbol: str, timeframe: str) -> dict:
    """Fetch missing bars for a BIST100 symbol and upsert them into PostgreSQL."""
    symbol = validate_bist100_symbol(symbol)
    timeframe = validate_timeframe(timeframe)

    with get_cursor(commit=True) as cursor:
        asset = _get_or_create_asset(cursor, symbol)
        previous_latest = _latest_timestamp(cursor, asset["id"], timeframe)

    start = None
    if previous_latest is not None:
        start = previous_latest - SYNC_OVERLAP[timeframe]

    frame = fetch_ohlcv(symbol, timeframe, start=start)

    if frame.empty and previous_latest is None:
        raise DataNotFoundError(
            f"No historical data returned for {symbol} ({timeframe}). Check the ticker."
        )

    actuals_updated = 0
    rows_upserted = 0
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cursor:
            if not frame.empty:
                rows_upserted = _upsert_ohlcv(cursor, asset["id"], timeframe, frame)
            actuals_updated = backfill_actual_changes(cursor, asset["id"], timeframe)
            latest = _latest_timestamp(cursor, asset["id"], timeframe)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    result = {
        "symbol": symbol,
        "timeframe": timeframe,
        "asset": {
            "id": asset["id"],
            "symbol": asset["symbol"],
            "name": asset["name"],
            "asset_type": asset["asset_type"],
        },
        "rows_fetched": int(len(frame)),
        "rows_upserted": rows_upserted,
        "actuals_updated": actuals_updated,
        "is_initial_sync": previous_latest is None,
        "latest_timestamp": latest.isoformat() if latest else None,
    }
    logger.info(
        "Synced %s %s: fetched=%s upserted=%s latest=%s",
        symbol,
        timeframe,
        result["rows_fetched"],
        rows_upserted,
        result["latest_timestamp"],
    )
    return result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Sync Yahoo Finance OHLCV data into PostgreSQL.")
    parser.add_argument("--symbol", required=True, help="BIST100 ticker, e.g. THYAO.IS or XU100.IS")
    parser.add_argument("--timeframe", default="1d", choices=SUPPORTED_TIMEFRAMES)
    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = _build_parser().parse_args()
    result = sync_symbol(args.symbol, args.timeframe)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
