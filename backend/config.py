"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

# Local development convenience. Existing environment variables are never overridden.
load_dotenv(PROJECT_ROOT / ".env")

SUPPORTED_TIMEFRAMES = ("1d",)

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "market_forecast_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

MODEL_DIR = Path(os.getenv("MODEL_DIR", str(BASE_DIR / "models")))

SCHEMA_PATH = Path(os.getenv("SCHEMA_PATH", str(PROJECT_ROOT / "database" / "schema.sql")))
SEED_PATH = Path(os.getenv("SEED_PATH", str(PROJECT_ROOT / "database" / "seed.sql")))


def get_db_config() -> dict:
    """Return psycopg2 connection parameters."""
    if not DB_PASSWORD:
        raise RuntimeError("DB_PASSWORD is not set. Copy .env.example to .env and fill it in.")
    return {
        "host": DB_HOST,
        "port": DB_PORT,
        "dbname": DB_NAME,
        "user": DB_USER,
        "password": DB_PASSWORD,
        "connect_timeout": 10,
    }
