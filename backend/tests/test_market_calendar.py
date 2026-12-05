import pandas as pd

from market_calendar import (
    DEFAULT_BIST_HOURLY_SLOTS_UTC,
    infer_hourly_slots,
    next_daily_target,
    next_hourly_target,
    next_target_timestamp,
)


def test_daily_target_skips_the_weekend():
    target = next_daily_target("2026-12-04T00:00:00+00:00")
    assert target == pd.Timestamp("2026-12-07T00:00:00+00:00")


def test_daily_target_skips_new_year_holiday():
    target = next_daily_target("2025-12-31T00:00:00+00:00")
    assert target == pd.Timestamp("2026-01-02T00:00:00+00:00")


def test_hourly_target_moves_to_the_next_slot():
    target = next_hourly_target("2026-12-04T07:30:00+00:00")
    assert target == pd.Timestamp("2026-12-04T08:30:00+00:00")


def test_hourly_target_after_close_moves_to_next_session_open():
    target = next_hourly_target("2026-12-04T14:30:00+00:00")
    assert target == pd.Timestamp("2026-12-07T06:30:00+00:00")


def test_next_target_timestamp_dispatches_by_timeframe():
    assert next_target_timestamp("THYAO.IS", "1d", "2026-12-04T00:00:00+00:00") == pd.Timestamp(
        "2026-12-07T00:00:00+00:00"
    )
    assert next_target_timestamp("THYAO.IS", "1h", "2026-12-04T14:30:00+00:00") == pd.Timestamp(
        "2026-12-07T06:30:00+00:00"
    )


def test_infer_hourly_slots_falls_back_for_empty_frames():
    assert infer_hourly_slots(None) == DEFAULT_BIST_HOURLY_SLOTS_UTC
    assert infer_hourly_slots(pd.DataFrame()) == DEFAULT_BIST_HOURLY_SLOTS_UTC


def test_infer_hourly_slots_learns_from_dense_history():
    dates = pd.bdate_range("2026-11-02", periods=10)
    timestamps = [
        date + pd.Timedelta(hours=6, minutes=30) + pd.Timedelta(hours=offset)
        for date in dates
        for offset in range(3)
    ]
    frame = pd.DataFrame({"close": 1.0}, index=pd.DatetimeIndex(timestamps, tz="UTC"))
    assert infer_hourly_slots(frame) == DEFAULT_BIST_HOURLY_SLOTS_UTC[:3]
