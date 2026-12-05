import pytest

from data_loader import infer_asset_type, normalize_symbol
from errors import ValidationError


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("aapl", "AAPL"),
        (" btc-usd ", "BTC-USD"),
        ("thyao.is", "THYAO.IS"),
        ("gc=f", "GC=F"),
        ("^gspc", "^GSPC"),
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
