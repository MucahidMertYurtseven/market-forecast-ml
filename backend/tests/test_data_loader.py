import pytest

from data_loader import normalize_symbol, validate_timeframe
from errors import ValidationError
from market_universe import validate_bist100_symbol


def test_validate_timeframe_accepts_daily():
    assert validate_timeframe("1d") == "1d"


def test_validate_timeframe_rejects_hourly():
    with pytest.raises(ValidationError):
        validate_timeframe("1h")


def test_normalize_symbol_uppercases_and_trims():
    assert normalize_symbol(" thyao.is ") == "THYAO.IS"


def test_normalize_symbol_rejects_invalid_values():
    with pytest.raises(ValidationError):
        normalize_symbol("AAPL;DROP TABLE assets")


def test_validate_bist100_symbol_accepts_a_universe_member():
    assert validate_bist100_symbol("thyao.is") == "THYAO.IS"


def test_validate_bist100_symbol_rejects_unknown_symbols():
    with pytest.raises(ValidationError):
        validate_bist100_symbol("AAPL")
