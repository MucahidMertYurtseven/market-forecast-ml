from datetime import datetime, timezone

import app as app_module
from app import _serialize_prediction
from werkzeug.security import generate_password_hash

flask_app = app_module.app


def client(authenticated=True):
    flask_app.config.update(TESTING=True, SECRET_KEY="test-secret")
    test_client = flask_app.test_client()
    if authenticated:
        with test_client.session_transaction() as session:
            session["user_id"] = 1
            session["username"] = "demo"
    return test_client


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
    assert "predicted_pct_change" not in neutral


def test_serialize_prediction_keeps_direction_above_threshold():
    assert _serialize_prediction(prediction_row(direction=1, probability=0.56))["direction_label"] == "up"
    assert _serialize_prediction(prediction_row(direction=0, probability=0.60))["direction_label"] == "down"


def test_index_redirects_anonymous_users_to_login():
    response = client(authenticated=False).get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_api_universe_requires_login():
    response = client(authenticated=False).get("/api/universe")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_login_page_renders():
    response = client(authenticated=False).get("/login")
    assert response.status_code == 200
    assert b"Sign in" in response.data


def test_register_page_renders():
    response = client(authenticated=False).get("/register")
    assert response.status_code == 200
    assert b"Create account" in response.data


def test_login_rejects_invalid_credentials(monkeypatch):
    monkeypatch.setattr(app_module, "get_user_by_username", lambda username: None)
    response = client(authenticated=False).post(
        "/login", data={"username": "nobody", "password": "wrong"}
    )
    assert response.status_code == 200
    assert b"Invalid username or password." in response.data


def test_login_accepts_valid_credentials(monkeypatch):
    user = {
        "id": 7,
        "username": "demo",
        "password_hash": generate_password_hash("demo123"),
    }
    monkeypatch.setattr(app_module, "get_user_by_username", lambda username: user)
    test_client = client(authenticated=False)

    response = test_client.post("/login", data={"username": "demo", "password": "demo123"})

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    with test_client.session_transaction() as session:
        assert session["user_id"] == 7
        assert session["username"] == "demo"


def test_register_rejects_short_password(monkeypatch):
    monkeypatch.setattr(app_module, "get_user_by_username", lambda username: None)
    response = client(authenticated=False).post(
        "/register",
        data={"username": "newuser", "password": "123", "confirm_password": "123"},
    )
    assert response.status_code == 200
    assert b"at least 6 characters" in response.data


def test_register_rejects_mismatched_passwords(monkeypatch):
    monkeypatch.setattr(app_module, "get_user_by_username", lambda username: None)
    response = client(authenticated=False).post(
        "/register",
        data={"username": "newuser", "password": "secret1", "confirm_password": "secret2"},
    )
    assert response.status_code == 200
    assert b"Passwords do not match." in response.data


def test_register_rejects_duplicate_username(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "get_user_by_username",
        lambda username: {"id": 1, "username": username, "password_hash": "hash"},
    )
    response = client(authenticated=False).post(
        "/register",
        data={"username": "demo", "password": "secret1", "confirm_password": "secret1"},
    )
    assert response.status_code == 200
    assert b"already taken" in response.data


def test_register_creates_user_and_logs_in(monkeypatch):
    monkeypatch.setattr(app_module, "get_user_by_username", lambda username: None)
    monkeypatch.setattr(
        app_module,
        "create_user",
        lambda username, password: {"id": 9, "username": username},
    )
    test_client = client(authenticated=False)

    response = test_client.post(
        "/register",
        data={"username": "newuser", "password": "secret1", "confirm_password": "secret1"},
    )

    assert response.status_code == 302
    with test_client.session_transaction() as session:
        assert session["user_id"] == 9
        assert session["username"] == "newuser"


def test_logout_clears_session():
    test_client = client()
    response = test_client.post("/logout")
    assert response.status_code == 302
    with test_client.session_transaction() as session:
        assert "user_id" not in session


def test_watchlist_requires_login():
    response = client(authenticated=False).get("/api/watchlist")
    assert response.status_code == 401


def test_watchlist_get_returns_saved_symbols(monkeypatch):
    monkeypatch.setattr(app_module, "get_watchlist", lambda user_id: ["THYAO.IS"])
    response = client().get("/api/watchlist")
    assert response.status_code == 200
    assert response.get_json() == {"symbols": ["THYAO.IS"]}


def test_watchlist_add_returns_updated_symbols(monkeypatch):
    monkeypatch.setattr(app_module, "add_to_watchlist", lambda user_id, symbol: symbol)
    monkeypatch.setattr(app_module, "get_watchlist", lambda user_id: ["THYAO.IS"])
    response = client().post("/api/watchlist", json={"symbol": "THYAO.IS"})
    assert response.status_code == 200
    assert response.get_json() == {"symbols": ["THYAO.IS"]}


def test_watchlist_remove_returns_updated_symbols(monkeypatch):
    monkeypatch.setattr(app_module, "remove_from_watchlist", lambda user_id, symbol: symbol)
    monkeypatch.setattr(app_module, "get_watchlist", lambda user_id: [])
    response = client().delete("/api/watchlist/THYAO.IS")
    assert response.status_code == 200
    assert response.get_json() == {"symbols": []}


def test_sync_requires_symbol():
    response = client().post("/api/sync", json={"timeframe": "1d"})
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_sync_rejects_hourly_timeframe():
    response = client().post("/api/sync", json={"symbol": "THYAO.IS", "timeframe": "1h"})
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
    assert "quick_picks" not in payload
    assert all("quick_pick" not in asset for asset in payload["assets"])
    assert {asset["symbol"] for asset in payload["assets"]} >= {"XU100.IS", "THYAO.IS", "BINHO.IS"}


def test_unknown_api_route_returns_json_404():
    response = client().get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.is_json
    assert response.get_json()["error"]["code"] == "not_found"
