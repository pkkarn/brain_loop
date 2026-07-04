"""SQLite storage: users + per-user graph (nodes, edges)."""
import sqlite3
import os
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "brain_loop.db")


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS nodes (
                id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                label TEXT NOT NULL,
                description TEXT DEFAULT '',
                PRIMARY KEY (id, user_id)
            );
            CREATE TABLE IF NOT EXISTS edges (
                id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                source TEXT NOT NULL,
                target TEXT NOT NULL,
                label TEXT DEFAULT '',
                PRIMARY KEY (id, user_id)
            );
            """
        )
