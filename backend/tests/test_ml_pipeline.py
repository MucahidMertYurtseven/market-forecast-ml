import numpy as np
import pandas as pd

from ml_pipeline import BASE_FEATURES, build_features, direction_label


def make_ohlcv(rows: int = 400, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    returns = rng.normal(0.0005, 0.012, rows)
    close = 100.0 * np.exp(np.cumsum(returns))
    open_price = close * (1.0 + rng.normal(0.0, 0.002, rows))
    high = np.maximum(open_price, close) * (1.0 + np.abs(rng.normal(0.0, 0.004, rows)))
    low = np.minimum(open_price, close) * (1.0 - np.abs(rng.normal(0.0, 0.004, rows)))
    volume = rng.integers(50_000, 500_000, rows).astype(float)
    index = pd.date_range("2021-01-01", periods=rows, freq="D", tz="UTC")
    return pd.DataFrame(
        {
            "open": open_price,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        },
        index=index,
    )


def test_build_features_adds_every_feature_column():
    engineered = build_features(make_ohlcv(), "1d")
    for column in BASE_FEATURES:
        assert column in engineered.columns


def test_target_is_the_next_day_return():
    engineered = build_features(make_ohlcv(), "1d")
    expected = (engineered["close"].shift(-1) / engineered["close"]) - 1.0
    pd.testing.assert_series_equal(
        engineered["target_pct_change"],
        expected,
        check_names=False,
    )
    assert engineered["target_pct_change"].isna().iloc[-1]


def test_rsi_stays_between_zero_and_hundred():
    engineered = build_features(make_ohlcv(), "1d")
    valid_rsi = engineered["rsi_14"].dropna()
    assert not valid_rsi.empty
    assert valid_rsi.between(0.0, 100.0).all()


def test_low_confidence_is_labelled_neutral():
    assert direction_label(1, 0.55) == "neutral"
    assert direction_label(1, 0.56) == "up"
    assert direction_label(0, 0.80) == "down"
