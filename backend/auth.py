"""Session-based authentication and per-user watchlist helpers."""

from functools import wraps

from flask import jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_cursor
from market_universe import validate_bist100_symbol


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def get_user_by_username(username: str) -> dict | None:
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT id, username, password_hash, created_at
            FROM users
            WHERE username = %s;
            """,
            (username,),
        )
        return cursor.fetchone()


def create_user(username: str, password: str) -> dict:
    with get_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO users (username, password_hash)
            VALUES (%s, %s)
            RETURNING id, username, created_at;
            """,
            (username, hash_password(password)),
        )
        return cursor.fetchone()


def get_watchlist(user_id: int) -> list[str]:
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT symbol
            FROM user_watchlist
            WHERE user_id = %s
            ORDER BY created_at ASC, symbol ASC;
            """,
            (user_id,),
        )
        return [row["symbol"] for row in cursor.fetchall()]


def add_to_watchlist(user_id: int, symbol: str) -> str:
    symbol = validate_bist100_symbol(symbol)
    with get_cursor(commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO user_watchlist (user_id, symbol)
            VALUES (%s, %s)
            ON CONFLICT (user_id, symbol) DO NOTHING;
            """,
            (user_id, symbol),
        )
    return symbol


def remove_from_watchlist(user_id: int, symbol: str) -> str:
    symbol = validate_bist100_symbol(symbol)
    with get_cursor(commit=True) as cursor:
        cursor.execute(
            "DELETE FROM user_watchlist WHERE user_id = %s AND symbol = %s;",
            (user_id, symbol),
        )
    return symbol


def current_user() -> dict | None:
    user_id = session.get("user_id")
    username = session.get("username")
    if not user_id or not username:
        return None
    return {"id": user_id, "username": username}


def login_required(view):
    """Protect HTML routes with a redirect and API routes with a 401 JSON body."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            if request.path.startswith("/api/"):
                return (
                    jsonify(
                        {
                            "error": {
                                "code": "unauthorized",
                                "message": "Login required.",
                            }
                        }
                    ),
                    401,
                )
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped
