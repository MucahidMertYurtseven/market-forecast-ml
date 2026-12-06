import pandas as pd
import pytest

from errors import ValidationError
from market_calendar import next_daily_target, next_target_timestamp


def test_friday_moves_to_monday():
    target = next_daily_target("2026-12-04T00:00:00+00:00")
    assert target == pd.Timestamp("2026-12-07T00:00:00+00:00")


def test_saturday_moves_to_monday():
    target = next_daily_target("2026-12-05T00:00:00+00:00")
    assert target == pd.Timestamp("2026-12-07T00:00:00+00:00")


def test_sunday_moves_to_monday():
    target = next_daily_target("2026-12-06T00:00:00+00:00")
    assert target == pd.Timestamp("2026-12-07T00:00:00+00:00")


def test_weekday_moves_to_the_next_day():
    target = next_daily_target("2026-12-07T00:00:00+00:00")
    assert target == pd.Timestamp("2026-12-08T00:00:00+00:00")


def test_exchange_holidays_are_not_modelled():
    target = next_daily_target("2025-12-31T00:00:00+00:00")
    assert target == pd.Timestamp("2026-01-01T00:00:00+00:00")


def test_next_target_timestamp_requires_daily_timeframe():
    with pytest.raises(ValidationError):
        next_target_timestamp("THYAO.IS", "1h", "2026-12-04T00:00:00+00:00")
