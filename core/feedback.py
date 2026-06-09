"""
core/feedback.py — хранение обратной связи от механиков
Сохраняет в отдельную SQLite базу (не трогаем eSowa!)
"""

import sqlite3
import os
import logging
from datetime import datetime
from config import DATA_DIR

log = logging.getLogger(__name__)
DB_PATH = os.path.join(DATA_DIR, "feedback.db")


def _get_conn():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id        INTEGER NOT NULL,
            mechanic_name  TEXT,
            mechanic_db_id INTEGER,
            score          INTEGER NOT NULL,  -- 1..5
            comment        TEXT,
            created_at     TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_stats_snapshot (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id        INTEGER NOT NULL,
            mechanic_name  TEXT,
            mechanic_db_id INTEGER,
            snap_date      TEXT NOT NULL,
            hours          REAL,
            amount_pln     REAL,
            created_at     TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def save_feedback(chat_id: int, mechanic_name: str, mechanic_db_id: int,
                  score: int, comment: str = None):
    """Сохраняет оценку мотивации от механика."""
    try:
        conn = _get_conn()
        conn.execute(
            "INSERT INTO feedback (chat_id, mechanic_name, mechanic_db_id, score, comment, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (chat_id, mechanic_name, mechanic_db_id, score, comment,
             datetime.now().isoformat())
        )
        conn.commit()
        conn.close()
        log.info(f"Feedback сохранён: {mechanic_name} → {score}/5")
    except Exception as e:
        log.error(f"Ошибка сохранения feedback: {e}")


def save_daily_snapshot(chat_id: int, mechanic_name: str, mechanic_db_id: int,
                        snap_date, hours: float, amount_pln: float):
    """
    Ежедневный снимок выработки — нужен для аналитики ROI (до/после).
    Вызывается автоматически при каждой автоотправке отчёта.
    """
    try:
        conn = _get_conn()
        conn.execute(
            "INSERT INTO daily_stats_snapshot "
            "(chat_id, mechanic_name, mechanic_db_id, snap_date, hours, amount_pln, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (chat_id, mechanic_name, mechanic_db_id, str(snap_date),
             hours, amount_pln, datetime.now().isoformat())
        )
        conn.commit()
        conn.close()
    except Exception as e:
        log.error(f"Ошибка сохранения snapshot: {e}")


def get_feedback_summary() -> list[dict]:
    """Для отчёта администратора — средняя мотивация по механикам."""
    try:
        conn = _get_conn()
        rows = conn.execute("""
            SELECT mechanic_name, 
                   ROUND(AVG(score), 2) as avg_score,
                   COUNT(*) as responses,
                   MAX(created_at) as last_response
            FROM feedback
            GROUP BY mechanic_db_id
            ORDER BY avg_score DESC
        """).fetchall()
        conn.close()
        return [{"name": r[0], "avg": r[1], "count": r[2], "last": r[3]} for r in rows]
    except Exception as e:
        log.error(f"get_feedback_summary: {e}")
        return []
