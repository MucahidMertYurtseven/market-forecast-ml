import pytest

from data_loader import infer_asset_type, normalize_symbol, validate_timeframe
from errors import ValidationError
from market_universe import validate_bist100_symbol


def test_validate_timeframe_accepts_daily():
    assert validate_timeframe("1d") == "1d"


def test_validate_timeframe_rejects_hourly():
    with pytest.raises(ValidationError):
        validate_timeframe("1h")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("aapl", "AAPL"),
        (" btc-usd ", "BTC-USD"),
        ("thyao.is", "THYAO.IS"),
        ("gc=f", "GC=F"),
        ("^gspc", "^GSPC"),
        (" x-u100.is ", "X-U100.IS"),
    ],
)
def test_normalize_symbol(raw, expected):
    assert normalize_symbol(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", "AAPL;DROP TABLE assets", "A" * 21, None])
def test_normalize_symbol_rejects_invalid_values(raw):
    with pytest.raises(ValidationError):
        normalize_symbol(raw)


@pytest.mark.parametrize(
    ("symbol", "expected"),
    [
        ("AAPL", "stock"),
        ("THYAO.IS", "stock"),
        ("BTC-USD", "crypto"),
        ("ETH-EUR", "crypto"),
        ("GC=F", "commodity"),
        ("EURUSD=X", "forex"),
        ("^GSPC", "index"),
    ],
)
def test_infer_asset_type(symbol, expected):
    assert infer_asset_type(symbol) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("thyao.is", "THYAO.IS"),
        (" XU100.IS ", "XU100.IS"),
        ("asels.is", "ASELS.IS"),
        ("binho.is", "BINHO.IS"),
        ("obams.is", "OBAMS.IS"),
        ("tckrc.is", "TCKRC.IS"),
    ],
)
def test_validate_bist100_symbol_accepts_universe_members(raw, expected):
    assert validate_bist100_symbol(raw) == expected


@pytest.mark.parametrize("raw", ["AAPL", "BTC-USD", "GC=F", "MSFT", "", None, "NOTREAL.IS"])
def test_validate_bist100_symbol_rejects_non_bist_symbols(raw):
    with pytest.raises(ValidationError):
        validate_bist100_symbol(raw)
