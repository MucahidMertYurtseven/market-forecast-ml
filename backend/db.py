"""PostgreSQL connection helpers and schema bootstrap."""

import logging
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor

from config import SCHEMA_PATH, SEED_PATH, get_db_config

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


def ensure_schema(include_seed: bool = True) -> None:
    """Create tables/indexes if missing and seed starter assets idempotently."""
    execute_sql_file(SCHEMA_PATH)
    if include_seed and SEED_PATH.exists():
        execute_sql_file(SEED_PATH)
    ensure_demo_user()
