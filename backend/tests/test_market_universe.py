from market_universe import BIST100_ASSETS, BIST100_INDEX, BIST100_STOCKS, get_asset_spec


def test_universe_has_one_hundred_stocks_and_the_index():
    assert len(BIST100_STOCKS) == 100
    assert len(BIST100_ASSETS) == 101
    assert BIST100_INDEX.symbol == "XU100.IS"
    assert BIST100_INDEX.asset_type == "index"


def test_known_symbols_have_metadata():
    for symbol in ("ASELS.IS", "THYAO.IS", "BINHO.IS", "XU100.IS"):
        spec = get_asset_spec(symbol)
        assert spec is not None
        assert spec.name
    assert get_asset_spec("AAPL") is None
