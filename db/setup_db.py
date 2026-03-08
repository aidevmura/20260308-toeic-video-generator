"""
db/setup_db.py
SQLite データベースの初期化スクリプト
"""

import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).parent / "master.db"


def setup() -> None:
    print(f"[setup_db] DB を初期化します: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS words (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            word         TEXT    NOT NULL UNIQUE,
            category     TEXT    NOT NULL,
            level        INTEGER,
            status       TEXT    DEFAULT 'pending',
            video_path   TEXT,
            youtube_url  TEXT,
            volume_no    INTEGER,
            created_at   TEXT    DEFAULT CURRENT_TIMESTAMP,
            published_at TEXT
        );

        CREATE TABLE IF NOT EXISTS volumes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT,
            category    TEXT,
            level       INTEGER,
            video_path  TEXT,
            youtube_url TEXT,
            word_count  INTEGER DEFAULT 0,
            status      TEXT    DEFAULT 'pending',
            created_at  TEXT    DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_words_category ON words(category);
        CREATE INDEX IF NOT EXISTS idx_words_status   ON words(status);
    """)

    conn.commit()
    conn.close()

    print("[setup_db] [OK] DB initialized.")


if __name__ == "__main__":
    setup()
