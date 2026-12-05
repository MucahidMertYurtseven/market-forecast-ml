"""Borsa Istanbul session calendar and next-target timestamp helpers."""

import logging
from collections import Counter
from datetime import time
from functools import lru_cache

import exchange_calendars as xcals
import pandas as pd

logger = logging.getLogger(__name__)

BIST_CALENDAR_NAME = "XIST"
BIST_TIMEZONE = "Europe/Istanbul"
FALLBACK_DELTA = {"1d": pd.Timedelta(days=1), "1h": pd.Timedelta(hours=1)}

# Yahoo Finance labels BIST hourly bars at 09:30-17:30 Istanbul time, which is
# 06:30-14:30 UTC. The exchange calendar defines the session day; this slot
# list keeps target timestamps aligned with the bars that actually get stored.
DEFAULT_BIST_HOURLY_SLOTS_UTC: tuple[time, ...] = tuple(
    time(hour=6 + offset, minute=30) for offset in range(9)
)


@lru_cache(maxsize=1)
def get_bist_calendar():
    """Return the cached Borsa Istanbul exchange calendar."""
    return xcals.get_calendar(BIST_CALENDAR_NAME)


def _as_utc(value: pd.Timestamp | str) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def _session_label(value) -> pd.Timestamp:
    """Return a tz-naive midnight label accepted by exchange_calendars."""
    return pd.Timestamp(value).tz_localize(None).normalize()


def infer_hourly_slots(frame: pd.DataFrame | None) -> tuple[time, ...]:
    """Infer the recurring UTC hourly bar slots from stored bars.

    BIST data is stable at 06:30-14:30 UTC, but deriving the slots from recent
    observations keeps the logic correct if Yahoo changes its bar labelling.
    """
    if frame is None or frame.empty:
        return DEFAULT_BIST_HOURLY_SLOTS_UTC

    index = pd.to_datetime(frame.index, utc=True)
    recent_dates = sorted(set(index.date))[-20:]
    if not recent_dates:
        return DEFAULT_BIST_HOURLY_SLOTS_UTC

    recent_mask = pd.Index(index.date).isin(recent_dates)
    recent_index = index[recent_mask]
    if recent_index.empty:
        return DEFAULT_BIST_HOURLY_SLOTS_UTC

    counts = Counter(recent_index.strftime("%H:%M"))
    minimum = max(1, len(recent_dates) // 2)
    slots = tuple(
        time(hour=int(value[:2]), minute=int(value[3:]))
        for value, count in sorted(counts.items())
        if count >= minimum
    )
    if len(slots) < 3:
        return DEFAULT_BIST_HOURLY_SLOTS_UTC
    return slots


def _next_session(calendar, local_date) -> pd.Timestamp:
    label = _session_label(local_date)
    if calendar.is_session(label):
        return calendar.next_session(label)
    return calendar.date_to_session(label, direction="next")


def _session_close_utc(calendar, local_date) -> pd.Timestamp:
    close = pd.Timestamp(calendar.session_close(_session_label(local_date)))
    if close.tzinfo is None:
        return close.tz_localize("UTC")
    return close.tz_convert("UTC")


def next_daily_target(base_timestamp: pd.Timestamp | str) -> pd.Timestamp:
    """Return the next BIST session date anchored at midnight UTC."""
    base_utc = _as_utc(base_timestamp)
    local_date = base_utc.tz_convert(BIST_TIMEZONE).date()
    calendar = get_bist_calendar()
    next_session = _next_session(calendar, local_date)
    return pd.Timestamp(next_session.date(), tz="UTC")


def next_hourly_target(
    base_timestamp: pd.Timestamp | str,
    frame: pd.DataFrame | None = None,
) -> pd.Timestamp:
    """Return the next valid BIST hourly bar timestamp in UTC."""
    base_utc = _as_utc(base_timestamp).floor("min")
    calendar = get_bist_calendar()
    slots = infer_hourly_slots(frame)

    candidate = base_utc + pd.Timedelta(hours=1)
    candidate_date = candidate.tz_convert(BIST_TIMEZONE).date()
    candidate_time = candidate.time()

    if calendar.is_session(_session_label(candidate_date)) and candidate_time in slots:
        if candidate < _session_close_utc(calendar, candidate_date):
            return candidate

    local_date = base_utc.tz_convert(BIST_TIMEZONE).date()
    next_session = _next_session(calendar, local_date)
    first_slot = slots[0]
    return pd.Timestamp.combine(next_session.date(), first_slot).tz_localize("UTC")


def next_target_timestamp(
    symbol: str,
    timeframe: str,
    base_timestamp: pd.Timestamp | str,
    frame: pd.DataFrame | None = None,
) -> pd.Timestamp:
    """Resolve the next expected bar for a BIST100 asset.

    The prediction's ``target_timestamp`` is a presentation hint. When the real
    next bar later arrives, ``backfill_actual_changes`` replaces it with the
    actual stored bar, so market holidays and missing intraday data self-correct.
    """
    base_utc = _as_utc(base_timestamp)
    try:
        if timeframe == "1d":
            return next_daily_target(base_utc)
        if timeframe == "1h":
            return next_hourly_target(base_utc, frame=frame)
    except Exception:
        logger.exception(
            "Failed to resolve BIST session target for %s (%s); using fallback.",
            symbol,
            timeframe,
        )
    return base_utc + FALLBACK_DELTA.get(timeframe, pd.Timedelta(hours=1))
