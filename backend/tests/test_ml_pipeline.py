import numpy as np
import pandas as pd

from ml_pipeline import BASE_FEATURES, build_features, direction_label, get_feature_columns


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


def test_build_features_has_expected_columns_and_targets():
    frame = make_ohlcv()
    features = get_feature_columns("1d")
    assert features == BASE_FEATURES

    engineered = build_features(frame, "1d")

    for column in features:
        assert column in engineered.columns

    assert engineered["target_pct_change"].isna().iloc[-1]
    assert engineered["target_direction"].isna().iloc[-1]

    expected = (engineered["close"].shift(-1) / engineered["close"]) - 1.0
    pd.testing.assert_series_equal(
        engineered["target_pct_change"],
        expected,
        check_names=False,
    )


def test_rsi_is_bounded_for_valid_rows():
    engineered = build_features(make_ohlcv(), "1d")
    valid_rsi = engineered["rsi_14"].dropna()
    assert not valid_rsi.empty
    assert valid_rsi.between(0.0, 100.0).all()


def test_features_do_not_use_future_rows():
    frame = make_ohlcv(rows=260)
    features = get_feature_columns("1d")
    baseline = build_features(frame, "1d")

    perturbed_frame = frame.copy()
    perturbed_frame.loc[perturbed_frame.index[-5:], "close"] *= 1.5
    perturbed_frame.loc[perturbed_frame.index[-5:], "high"] *= 1.5
    perturbed = build_features(perturbed_frame, "1d")

    cutoff = len(frame) - 5
    pd.testing.assert_frame_equal(
        baseline[features].iloc[:cutoff],
        perturbed[features].iloc[:cutoff],
        check_exact=False,
        rtol=1e-10,
        atol=1e-12,
    )


def test_intraday_features_are_added_for_hourly_timeframe():
    frame = make_ohlcv(rows=320)
    hourly_index = pd.date_range("2024-01-01", periods=320, freq="h", tz="UTC")
    frame.index = hourly_index

    engineered = build_features(frame, "1h")

    for column in ("hour_sin", "hour_cos", "dow_sin", "dow_cos"):
        assert column in engineered.columns
    assert set(get_feature_columns("1h")) > set(get_feature_columns("1d"))


def test_macd_histogram_is_exposed_for_the_api():
    engineered = build_features(make_ohlcv(), "1d")
    assert "macd_hist" in engineered.columns
    expected = engineered["macd"] - engineered["macd_signal"]
    pd.testing.assert_series_equal(
        engineered["macd_hist"],
        expected,
        check_names=False,
    )


def test_direction_label_marks_low_confidence_as_neutral():
    assert direction_label(1, 0.55) == "neutral"
    assert direction_label(0, 0.51) == "neutral"
    assert direction_label(1, 0.56) == "up"
    assert direction_label(0, 0.80) == "down"
