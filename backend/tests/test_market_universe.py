from market_universe import (
    BIST100_AS_OF,
    BIST100_ASSETS,
    BIST100_INDEX,
    BIST100_QUICK_PICKS,
    BIST100_STOCKS,
    BIST100_SYMBOLS,
    get_asset_spec,
)


def test_universe_has_one_hundred_stocks_and_the_index():
    assert BIST100_AS_OF == "2026-12-04"
    assert len(BIST100_STOCKS) == 100
    assert len(BIST100_ASSETS) == 101
    assert len(BIST100_SYMBOLS) == 101
    assert len(set(BIST100_SYMBOLS)) == 101
    assert BIST100_INDEX.symbol == "XU100.IS"
    assert BIST100_INDEX.asset_type == "index"


def test_all_stock_symbols_are_bist_tickers_with_metadata():
    for stock in BIST100_STOCKS:
        assert stock.symbol.endswith(".IS")
        assert stock.asset_type == "stock"
        assert stock.name
        assert get_asset_spec(stock.symbol) == stock


def test_quick_picks_are_a_curated_subset_in_a_stable_order():
    assert len(BIST100_QUICK_PICKS) == 9
    assert BIST100_QUICK_PICKS[0] == "XU100.IS"
    assert len(set(BIST100_QUICK_PICKS)) == 9
    assert set(BIST100_QUICK_PICKS) <= set(BIST100_SYMBOLS)


def test_asset_specs_cover_known_new_and_liquid_names():
    for symbol in ("ASELS.IS", "THYAO.IS", "BINHO.IS", "OBAMS.IS", "TCKRC.IS"):
        assert get_asset_spec(symbol) is not None
    assert get_asset_spec("XU100.IS").asset_type == "index"
    assert get_asset_spec("AAPL") is None
