"""Next BIST trading-day helpers.

Only weekends are skipped. Exchange holidays are intentionally not modelled: the
target timestamp is a presentation hint, and ``backfill_actual_changes`` replaces
it with the real next stored bar when one arrives.
"""

from datetime import timedelta

import pandas as pd

from errors import ValidationError


def _as_utc(value) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def next_daily_target(base_timestamp) -> pd.Timestamp:
    """Return the next weekday after the base date, anchored at midnight UTC."""
    base_utc = _as_utc(base_timestamp)
    next_day = base_utc.date() + timedelta(days=1)
    while next_day.weekday() >= 5:  # Saturday = 5, Sunday = 6
        next_day += timedelta(days=1)
    return pd.Timestamp(next_day, tz="UTC")


def next_target_timestamp(
    symbol: str,
    timeframe: str,
    base_timestamp,
    frame: pd.DataFrame | None = None,
) -> pd.Timestamp:
    """Resolve the next expected daily bar for a BIST100 asset."""
    if timeframe != "1d":
        raise ValidationError("Only daily (1d) forecasts are supported.")
    return next_daily_target(base_timestamp)
