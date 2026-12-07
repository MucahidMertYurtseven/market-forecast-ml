"""Database constraint and upsert tests.

Each test runs inside a transaction that is rolled back, so the development
database is never modified.
"""

import psycopg2
import pytest
from psycopg2.extras import RealDictCursor

from config import get_db_config
from data_loader import backfill_actual_changes


@pytest.fixture()
def cursor():
    try:
        connection = psycopg2.connect(**get_db_config())
    except Exception as exc:  # pragma: no cover - depends on local services
        pytest.skip(f"PostgreSQL is not available: {exc}")

    connection.autocommit = False
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as db_cursor:
            yield db_cursor
    finally:
        connection.rollback()
        connection.close()


def add_asset(cursor, symbol="ZZTEST.IS", name="Test Asset", asset_type="stock"):
    cursor.execute(
        """
        INSERT INTO assets (symbol, name, asset_type)
        VALUES (%s, %s, %s)
        RETURNING id;
        """,
        (symbol, name, asset_type),
    )
    return cursor.fetchone()["id"]


def add_model_run(cursor, asset_id, accuracy=0.55):
    cursor.execute(
        """
        INSERT INTO model_runs (
            asset_id, timeframe, algorithm, train_samples, test_samples,
            accuracy, precision_score, recall_score, f1_score
        )
        VALUES (%s, '1d', 'RandomForestClassifier', 100, 20, %s, %s, %s, %s)
        RETURNING id;
        """,
        (asset_id, accuracy, accuracy, accuracy, accuracy),
    )
    return cursor.fetchone()["id"]


def test_ohlcv_upsert_updates_instead_of_duplicating(cursor):
    asset_id = add_asset(cursor)
    values = (asset_id, "1d", "2099-01-01T00:00:00+00:00", 100.0, 102.0, 99.0, 101.0, 1000)

    cursor.execute(
        """
        INSERT INTO ohlcv_data (asset_id, timeframe, timestamp, open, high, low, close, volume)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (asset_id, timeframe, timestamp) DO UPDATE SET
            close = EXCLUDED.close;
        """,
        values,
    )
    cursor.execute(
        """
        INSERT INTO ohlcv_data (asset_id, timeframe, timestamp, open, high, low, close, volume)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (asset_id, timeframe, timestamp) DO UPDATE SET
            close = EXCLUDED.close;
        """,
        (asset_id, "1d", "2099-01-01T00:00:00+00:00", 100.0, 102.0, 99.0, 101.5, 1000),
    )

    cursor.execute(
        "SELECT COUNT(*) AS count, MAX(close) AS close FROM ohlcv_data WHERE asset_id = %s;",
        (asset_id,),
    )
    row = cursor.fetchone()
    assert row["count"] == 1
    assert float(row["close"]) == 101.5


def test_watchlist_rejects_unknown_assets(cursor):
    cursor.execute(
        "INSERT INTO users (username, password_hash) VALUES ('zztest', 'hash') RETURNING id;"
    )
    user_id = cursor.fetchone()["id"]

    with pytest.raises(psycopg2.errors.ForeignKeyViolation):
        cursor.execute(
            "INSERT INTO user_watchlist (user_id, symbol) VALUES (%s, %s);",
            (user_id, "UNKNOWN.IS"),
        )


def test_deleting_a_user_removes_the_watchlist(cursor):
    asset_id = add_asset(cursor)
    cursor.execute(
        "INSERT INTO users (username, password_hash) VALUES ('zztest', 'hash') RETURNING id;"
    )
    user_id = cursor.fetchone()["id"]
    cursor.execute(
        "INSERT INTO user_watchlist (user_id, symbol) VALUES (%s, 'ZZTEST.IS');",
        (user_id,),
    )

    cursor.execute("DELETE FROM users WHERE id = %s;", (user_id,))
    cursor.execute(
        "SELECT COUNT(*) AS count FROM user_watchlist WHERE user_id = %s;",
        (user_id,),
    )

    assert cursor.fetchone()["count"] == 0
    assert asset_id


def test_prediction_direction_check_rejects_invalid_values(cursor):
    asset_id = add_asset(cursor)
    model_run_id = add_model_run(cursor, asset_id)

    with pytest.raises(psycopg2.errors.CheckViolation):
        cursor.execute(
            """
            INSERT INTO predictions (
                model_run_id, asset_id, timeframe, base_timestamp, target_timestamp,
                predicted_direction, direction_probability, probability_up
            )
            VALUES (%s, %s, '1d', '2099-01-01', '2099-01-02', 2, 0.60, 0.60);
            """,
            (model_run_id, asset_id),
        )


def test_prediction_cannot_point_to_another_assets_model_run(cursor):
    first_asset = add_asset(cursor, "ZZTEST.IS")
    second_asset = add_asset(cursor, "ZZOTHER.IS")
    model_run_id = add_model_run(cursor, first_asset)

    with pytest.raises(psycopg2.errors.ForeignKeyViolation):
        cursor.execute(
            """
            INSERT INTO predictions (
                model_run_id, asset_id, timeframe, base_timestamp, target_timestamp,
                predicted_direction, direction_probability, probability_up
            )
            VALUES (%s, %s, '1d', '2099-01-01', '2099-01-02', 1, 0.60, 0.60);
            """,
            (model_run_id, second_asset),
        )


def test_backfill_writes_actual_close_and_return(cursor):
    asset_id = add_asset(cursor)
    cursor.execute(
        """
        INSERT INTO ohlcv_data (asset_id, timeframe, timestamp, open, high, low, close, volume)
        VALUES
            (%s, '1d', '2099-01-01', 100, 101, 99, 100, 1000),
            (%s, '1d', '2099-01-02', 100, 111, 99, 110, 1000);
        """,
        (asset_id, asset_id),
    )
    model_run_id = add_model_run(cursor, asset_id)
    cursor.execute(
        """
        INSERT INTO predictions (
            model_run_id, asset_id, timeframe, base_timestamp, target_timestamp,
            predicted_direction, direction_probability, probability_up
        )
        VALUES (%s, %s, '1d', '2099-01-01', '2099-01-02', 1, 0.60, 0.60);
        """,
        (model_run_id, asset_id),
    )

    updated = backfill_actual_changes(cursor, asset_id, "1d")

    cursor.execute(
        """
        SELECT actual_close, actual_pct_change, target_timestamp
        FROM predictions
        WHERE asset_id = %s;
        """,
        (asset_id,),
    )
    row = cursor.fetchone()
    assert updated == 1
    assert float(row["actual_close"]) == 110.0
    assert float(row["actual_pct_change"]) == pytest.approx(0.10)
