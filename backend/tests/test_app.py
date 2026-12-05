from app import app


def client():
    app.config.update(TESTING=True)
    return app.test_client()


def test_sync_requires_symbol():
    response = client().post("/api/sync", json={"timeframe": "1d"})
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_sync_rejects_invalid_timeframe():
    response = client().post("/api/sync", json={"symbol": "AAPL", "timeframe": "5m"})
    assert response.status_code == 400
    assert "timeframe" in response.get_json()["error"]["message"]


def test_sync_rejects_non_object_body():
    response = client().post("/api/sync", json=["AAPL", "1d"])
    assert response.status_code == 400


def test_market_data_rejects_invalid_limit():
    response = client().get("/api/market-data/AAPL?timeframe=1d&limit=abc")
    assert response.status_code == 400
    assert "limit" in response.get_json()["error"]["message"]


def test_market_data_rejects_out_of_range_limit():
    response = client().get("/api/market-data/AAPL?timeframe=1d&limit=5")
    assert response.status_code == 400


def test_unknown_api_route_returns_json_404():
    response = client().get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.is_json
    assert response.get_json()["error"]["code"] == "not_found"
