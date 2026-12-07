import pandas as pd
import pytest

from errors import ValidationError
from market_calendar import next_daily_target, next_target_timestamp


def test_friday_moves_to_monday():
    target = next_daily_target("2026-12-04T00:00:00+00:00")
    assert target == pd.Timestamp("2026-12-07T00:00:00+00:00")


def test_weekday_moves_to_the_next_day():
    target = next_daily_target("2026-12-07T00:00:00+00:00")
    assert target == pd.Timestamp("2026-12-08T00:00:00+00:00")


def test_only_daily_timeframe_is_supported():
    with pytest.raises(ValidationError):
        next_target_timestamp("1h", "2026-12-04T00:00:00+00:00")
