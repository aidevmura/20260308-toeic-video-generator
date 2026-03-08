"""
db/word_manager.py
master.db に対する全 DB 操作関数
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).parent / "master.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ── 単語操作 ──────────────────────────────────────────────────────────────────

def check_duplicate(word: str) -> bool:
    """単語が既に DB に存在する場合 True を返す"""
    with _connect() as conn:
        row = conn.execute(
            "SELECT id FROM words WHERE word = ?", (word.lower(),)
        ).fetchone()
        return row is not None


def add_words_from_list(
    words: list[str],
    category: str,
    level: int,
) -> int:
    """単語リストを DB に投入し、追加件数を返す（重複はスキップ）"""
    added = 0
    with _connect() as conn:
        for word in words:
            w = word.strip().lower()
            if not w:
                continue
            try:
                conn.execute(
                    "INSERT INTO words (word, category, level) VALUES (?, ?, ?)",
                    (w, category, level),
                )
                added += 1
            except sqlite3.IntegrityError:
                pass  # UNIQUE 制約違反 = 重複スキップ
        conn.commit()
    return added


def get_pending_words(category: str, count: int) -> list[dict[str, Any]]:
    """指定カテゴリの未生成単語を count 件取得して返す"""
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, word, category, level
            FROM words
            WHERE category = ? AND status = 'pending'
            ORDER BY id
            LIMIT ?
            """,
            (category, count),
        ).fetchall()
        return [dict(r) for r in rows]


def mark_as_generated(word: str, video_path: str) -> None:
    """単語のステータスを 'generated' に更新し動画パスを記録する"""
    with _connect() as conn:
        conn.execute(
            """
            UPDATE words
            SET status = 'generated', video_path = ?
            WHERE word = ?
            """,
            (video_path, word.lower()),
        )
        conn.commit()


def mark_as_published(word: str, youtube_url: str) -> None:
    """単語のステータスを 'published' に更新し YouTube URL を記録する"""
    with _connect() as conn:
        conn.execute(
            """
            UPDATE words
            SET status = 'published',
                youtube_url = ?,
                published_at = CURRENT_TIMESTAMP
            WHERE word = ?
            """,
            (youtube_url, word.lower()),
        )
        conn.commit()


def get_generated_words(category: str, volume_no: int | None = None) -> list[dict[str, Any]]:
    """生成済み動画を持つ単語を取得する"""
    with _connect() as conn:
        if volume_no is not None:
            rows = conn.execute(
                """
                SELECT * FROM words
                WHERE category = ? AND status = 'generated' AND volume_no = ?
                ORDER BY id
                """,
                (category, volume_no),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM words
                WHERE category = ? AND status = 'generated'
                ORDER BY id
                """,
                (category,),
            ).fetchall()
        return [dict(r) for r in rows]


def assign_volume(word_ids: list[int], volume_no: int) -> None:
    """単語リストに volume_no を割り当てる"""
    with _connect() as conn:
        conn.executemany(
            "UPDATE words SET volume_no = ? WHERE id = ?",
            [(volume_no, wid) for wid in word_ids],
        )
        conn.commit()


def get_stats() -> dict[str, Any]:
    """カテゴリ別・ステータス別の集計を返す"""
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT category, status, COUNT(*) as cnt
            FROM words
            GROUP BY category, status
            ORDER BY category, status
            """
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]

    stats: dict[str, Any] = {"total": total, "by_category": {}}
    for r in rows:
        cat = r["category"]
        if cat not in stats["by_category"]:
            stats["by_category"][cat] = {}
        stats["by_category"][cat][r["status"]] = r["cnt"]
    return stats


# ── ボリューム操作 ─────────────────────────────────────────────────────────────

def create_volume(
    title: str,
    category: str,
    level: int,
    word_count: int,
) -> int:
    """volumes テーブルに新規レコードを追加し ID を返す"""
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO volumes (title, category, level, word_count)
            VALUES (?, ?, ?, ?)
            """,
            (title, category, level, word_count),
        )
        conn.commit()
        return cur.lastrowid


def update_volume_video(volume_id: int, video_path: str) -> None:
    """volumes テーブルに動画パスと完了ステータスを記録する"""
    with _connect() as conn:
        conn.execute(
            "UPDATE volumes SET video_path = ?, status = 'generated' WHERE id = ?",
            (video_path, volume_id),
        )
        conn.commit()


if __name__ == "__main__":
    stats = get_stats()
    print(f"総単語数: {stats['total']}")
    for cat, s in stats["by_category"].items():
        print(f"  {cat}: {s}")
