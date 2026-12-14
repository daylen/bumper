import sqlite3
import os
from pathlib import Path

CHAT_DB_PATH = os.path.expanduser("~/Library/Messages/chat.db")
APP_DB_PATH = Path(__file__).parent / "app.db"


def get_chat_db() -> sqlite3.Connection:
    uri = f"file:{CHAT_DB_PATH}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def get_app_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(APP_DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_app_db():
    conn = get_app_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS codex_insights_cache (
            handle_id INTEGER PRIMARY KEY,
            last_ts REAL NOT NULL,
            num_msgs INTEGER NOT NULL,
            insights TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()
