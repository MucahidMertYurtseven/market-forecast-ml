from datetime import datetime, timezone

import pandas as pd

import app as app_module
from app import _serialize_metrics, _serialize_prediction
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


def prediction_row(direction=1, probability=0.60, actual_pct_change=None, actual_close=None):
    return {
        "id": 1,
        "model_run_id": 1,
        "base_timestamp": datetime(2026, 12, 4, tzinfo=timezone.utc),
        "target_timestamp": datetime(2026, 12, 7, tzinfo=timezone.utc),
        "predicted_direction": direction,
        "direction_probability": probability,
        "probability_up": probability if direction == 1 else 1 - probability,
        "actual_pct_change": actual_pct_change,
        "actual_close": actual_close,
        "created_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
    }


def test_serialize_prediction_is_pending_without_actual_data():
    serialized = _serialize_prediction(prediction_row())
    assert serialized["actual_close"] is None
    assert serialized["actual_direction"] is None
    assert serialized["result"] == "pending"


def test_serialize_prediction_marks_correct_and_wrong():
    correct = _serialize_prediction(prediction_row(actual_pct_change=0.02, actual_close=315.8))
    wrong = _serialize_prediction(prediction_row(actual_pct_change=-0.02, actual_close=301.4))

    assert correct["result"] == "correct"
    assert correct["actual_direction"] == "up"
    assert wrong["result"] == "wrong"
    assert wrong["actual_direction"] == "down"


def test_serialize_prediction_marks_low_confidence_as_neutral():
    serialized = _serialize_prediction(prediction_row(probability=0.55, actual_pct_change=0.02))
    assert serialized["direction_label"] == "neutral"
    assert serialized["result"] == "neutral"


def test_serialize_metrics_returns_f1_and_accuracy():
    metrics = _serialize_metrics(
        {
            "run_id": 3,
            "algorithm": "RandomForestClassifier",
            "accuracy": 0.51,
            "precision_score": 0.52,
            "recall_score": 0.53,
            "f1_score": 0.525,
            "train_samples": 2000,
            "test_samples": 500,
            "trained_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
        }
    )
    assert metrics["f1_score"] == 0.525
    assert metrics["accuracy"] == 0.51


def test_index_redirects_anonymous_users_to_login():
    response = client(authenticated=False).get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_page_renders():
    response = client(authenticated=False).get("/login")
    assert response.status_code == 200
    assert b"Sign in" in response.data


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
    with test_client.session_transaction() as session:
        assert session["user_id"] == 7


def test_register_rejects_short_password(monkeypatch):
    monkeypatch.setattr(app_module, "get_user_by_username", lambda username: None)
    response = client(authenticated=False).post(
        "/register",
        data={"username": "newuser", "password": "123", "confirm_password": "123"},
    )
    assert response.status_code == 200
    assert b"at least 6 characters" in response.data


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


def test_watchlist_requires_login():
    response = client(authenticated=False).get("/api/watchlist")
    assert response.status_code == 401


def test_watchlist_add_returns_updated_symbols(monkeypatch):
    monkeypatch.setattr(app_module, "add_to_watchlist", lambda user_id, symbol: symbol)
    monkeypatch.setattr(app_module, "get_watchlist", lambda user_id: ["THYAO.IS"])
    response = client().post("/api/watchlist", json={"symbol": "THYAO.IS"})
    assert response.status_code == 200
    assert response.get_json() == {"symbols": ["THYAO.IS"]}


def test_sync_requires_symbol():
    response = client().post("/api/sync", json={"timeframe": "1d"})
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_sync_rejects_symbols_outside_the_universe():
    response = client().post("/api/sync", json={"symbol": "AAPL"})
    assert response.status_code == 400


def test_market_data_rejects_invalid_limit():
    response = client().get("/api/market-data/THYAO.IS?limit=abc")
    assert response.status_code == 400
    assert "limit" in response.get_json()["error"]["message"]


def test_chart_returns_a_png(monkeypatch):
    frame = pd.DataFrame(
        {
            "open": [100.0, 101.0],
            "high": [102.0, 103.0],
            "low": [99.0, 100.0],
            "close": [101.0, 102.0],
            "volume": [1000, 1200],
        },
        index=pd.to_datetime(["2026-12-03", "2026-12-04"], utc=True),
    )
    monkeypatch.setattr(app_module, "get_asset_by_symbol", lambda symbol: {"id": 1})
    monkeypatch.setattr(app_module, "load_ohlcv_frame", lambda *args, **kwargs: frame)

    response = client().get("/api/chart/THYAO.IS")

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")


def test_universe_returns_all_allowlisted_assets():
    response = client().get("/api/universe")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["count"] == 101
    assert payload["stocks"] == 100
    assert payload["index"] == "XU100.IS"


def test_unknown_api_route_returns_json_404():
    response = client().get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.is_json
    assert response.get_json()["error"]["code"] == "not_found"
