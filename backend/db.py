"""PostgreSQL connection helpers and schema bootstrap."""

import logging
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor, execute_values

from config import SCHEMA_PATH, SEED_PATH, get_db_config
from market_universe import BIST100_ASSETS

logger = logging.getLogger(__name__)


def get_connection():
    """Open a new PostgreSQL connection using environment configuration."""
    return psycopg2.connect(**get_db_config())


@contextmanager
def get_cursor(commit: bool = False, cursor_factory=RealDictCursor):
    """Yield a cursor and manage transaction/connection lifecycle."""
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=cursor_factory) as cursor:
            yield cursor
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def execute_sql_file(path) -> None:
    """Execute a multi-statement SQL file."""
    sql = path.read_text(encoding="utf-8")
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql)
        conn.commit()
        logger.info("Applied SQL file: %s", path)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demo123"


def ensure_demo_user() -> None:
    """Create the demo account used for quick local testing."""
    from werkzeug.security import generate_password_hash

    with get_cursor(commit=True) as cursor:
        cursor.execute("SELECT id FROM users WHERE username = %s;", (DEMO_USERNAME,))
        if cursor.fetchone() is not None:
            return
        cursor.execute(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s) "
            "ON CONFLICT (username) DO NOTHING;",
            (DEMO_USERNAME, generate_password_hash(DEMO_PASSWORD)),
        )
    logger.info("Created demo user '%s'.", DEMO_USERNAME)


def ensure_reference_assets() -> None:
    """Insert the complete BIST100 universe so watchlist foreign keys resolve."""
    records = [
        (asset.symbol, asset.name, asset.asset_type) for asset in BIST100_ASSETS
    ]
    with get_cursor(commit=True) as cursor:
        execute_values(
            cursor,
            """
            INSERT INTO assets (symbol, name, asset_type)
            VALUES %s
            ON CONFLICT (symbol) DO UPDATE SET
                name = EXCLUDED.name,
                asset_type = EXCLUDED.asset_type;
            """,
            records,
            page_size=200,
        )
    logger.info("Ensured %s BIST100 assets exist.", len(records))


def ensure_schema(include_seed: bool = True) -> None:
    """Create tables/indexes, ensure BIST100 assets, and seed demo records."""
    execute_sql_file(SCHEMA_PATH)
    ensure_reference_assets()
    if include_seed and SEED_PATH.exists():
        execute_sql_file(SEED_PATH)
    ensure_demo_user()
