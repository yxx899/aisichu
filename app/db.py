"""SQLite：users / favorites / threads。"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import settings


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _connect() -> sqlite3.Connection:
    Path(settings.sqlite_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.sqlite_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                image_url TEXT,
                thread_id TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS threads (
                thread_id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                image_url TEXT,
                created_at TEXT NOT NULL
            );
            """
        )


def create_user(username: str, password_hash: str) -> dict[str, Any]:
    created_at = _utc_now()
    with get_db() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (username, password_hash, created_at),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("用户名已存在") from exc
        return {"id": cur.lastrowid, "username": username, "created_at": created_at}


def get_user_by_username(username: str) -> Optional[dict[str, Any]]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, created_at FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> Optional[dict[str, Any]]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, username, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def ensure_thread(thread_id: str, user_id: int) -> None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT user_id FROM threads WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO threads (thread_id, user_id, created_at) VALUES (?, ?, ?)",
                (thread_id, user_id, _utc_now()),
            )
        elif int(row["user_id"]) != int(user_id):
            raise PermissionError("无权访问该会话")


def get_thread_owner(thread_id: str) -> Optional[int]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT user_id FROM threads WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
    return int(row["user_id"]) if row else None


def add_message(
    *,
    thread_id: str,
    user_id: int,
    role: str,
    content: str,
    image_url: Optional[str] = None,
) -> int:
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO messages (thread_id, user_id, role, content, image_url, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (thread_id, user_id, role, content, image_url, _utc_now()),
        )
        return int(cur.lastrowid)


def list_messages(thread_id: str, user_id: int) -> list[dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, role, content, image_url, created_at
            FROM messages
            WHERE thread_id = ? AND user_id = ?
            ORDER BY id ASC
            """,
            (thread_id, user_id),
        ).fetchall()
    return [dict(r) for r in rows]


def clear_messages(thread_id: str, user_id: int) -> None:
    with get_db() as conn:
        conn.execute(
            "DELETE FROM messages WHERE thread_id = ? AND user_id = ?",
            (thread_id, user_id),
        )


def add_favorite(
    *,
    user_id: int,
    question: str,
    answer: str,
    image_url: Optional[str] = None,
    thread_id: Optional[str] = None,
) -> int:
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO favorites (user_id, question, answer, image_url, thread_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, question, answer, image_url, thread_id, _utc_now()),
        )
        return int(cur.lastrowid)


def list_favorites(user_id: int) -> list[dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, question, answer, image_url, thread_id, created_at
            FROM favorites
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_favorite(user_id: int, favorite_id: int) -> bool:
    with get_db() as conn:
        cur = conn.execute(
            "DELETE FROM favorites WHERE id = ? AND user_id = ?",
            (favorite_id, user_id),
        )
        return cur.rowcount > 0


def clear_favorites(user_id: int) -> int:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM favorites WHERE user_id = ?", (user_id,))
        return int(cur.rowcount)
