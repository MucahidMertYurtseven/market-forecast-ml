from datetime import datetime, timezone

from app import _serialize_prediction, app


def client():
    app.config.update(TESTING=True)
    return app.test_client()


def prediction_row(direction=1, probability=0.60):
    return {
        "id": 1,
        "model_run_id": 1,
        "base_timestamp": datetime(2026, 12, 4, tzinfo=timezone.utc),
        "target_timestamp": datetime(2026, 12, 7, tzinfo=timezone.utc),
        "predicted_direction": direction,
        "direction_probability": probability,
        "probability_up": probability if direction == 1 else 1 - probability,
        "predicted_pct_change": 0.01,
        "actual_pct_change": None,
        "created_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
    }


def test_serialize_prediction_uses_neutral_label_at_or_below_threshold():
    neutral = _serialize_prediction(prediction_row(direction=1, probability=0.55))
    assert neutral["direction_label"] == "neutral"
    assert neutral["direction"] == "up"


def test_serialize_prediction_keeps_direction_above_threshold():
    assert _serialize_prediction(prediction_row(direction=1, probability=0.56))["direction_label"] == "up"
    assert _serialize_prediction(prediction_row(direction=0, probability=0.60))["direction_label"] == "down"


def test_sync_requires_symbol():
    response = client().post("/api/sync", json={"timeframe": "1d"})
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_sync_rejects_invalid_timeframe():
    response = client().post("/api/sync", json={"symbol": "THYAO.IS", "timeframe": "5m"})
    assert response.status_code == 400
    assert "timeframe" in response.get_json()["error"]["message"]


def test_sync_rejects_non_object_body():
    response = client().post("/api/sync", json=["THYAO.IS", "1d"])
    assert response.status_code == 400


def test_sync_rejects_legacy_non_bist_symbols():
    response = client().post("/api/sync", json={"symbol": "AAPL", "timeframe": "1d"})
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_market_data_rejects_invalid_limit():
    response = client().get("/api/market-data/THYAO.IS?timeframe=1d&limit=abc")
    assert response.status_code == 400
    assert "limit" in response.get_json()["error"]["message"]


def test_market_data_rejects_out_of_range_limit():
    response = client().get("/api/market-data/THYAO.IS?timeframe=1d&limit=5")
    assert response.status_code == 400


def test_market_data_rejects_symbols_outside_the_bist100_universe():
    response = client().get("/api/market-data/AAPL?timeframe=1d")
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_universe_endpoint_returns_all_allowlisted_assets():
    response = client().get("/api/universe")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["count"] == 101
    assert payload["stocks"] == 100
    assert payload["index"] == "XU100.IS"
    assert len(payload["quick_picks"]) == 9
    assert sum(asset["quick_pick"] for asset in payload["assets"]) == 9
    assert {asset["symbol"] for asset in payload["assets"]} >= {"XU100.IS", "THYAO.IS", "BINHO.IS"}


def test_unknown_api_route_returns_json_404():
    response = client().get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.is_json
    assert response.get_json()["error"]["code"] == "not_found"
