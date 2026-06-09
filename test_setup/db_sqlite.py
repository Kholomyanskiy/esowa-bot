"""
test_setup/db_sqlite.py
SQLite-версия коннектора для тестирования дома.

Когда TEST_MODE=True в config.py — используется этот файл вместо core/db.py.
Полностью совместим по интерфейсу с core/db.py.
"""

import sqlite3
import logging
import os
from datetime import date

log = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), "esowa_test.db")


def get_connection():
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(
            f"Тестовая база не найдена: {DB_PATH}\n"
            f"Сначала запусти: python test_setup/create_test_db.py"
        )
    conn = sqlite3.connect(DB_PATH)
    log.info("SQLite (тест): соединение установлено")
    return conn


def get_mechanic_stats_today(conn, mechanic_db_id: int) -> dict:
    today = date.today()
    cur = conn.cursor()
    cur.execute("""
        SELECT COUNT(*), SUM(kwota), SUM(godziny)
        FROM robocizna
        WHERE pracownik_id = ? AND data = ?
    """, (mechanic_db_id, today.isoformat()))
    row = cur.fetchone()
    return {
        "date":   today,
        "count":  row[0] or 0,
        "amount": float(row[1] or 0),
        "hours":  float(row[2] or 0),
    }


def get_mechanic_stats_month(conn, mechanic_db_id: int) -> dict:
    today = date.today()
    first_day = today.replace(day=1)
    cur = conn.cursor()
    cur.execute("""
        SELECT COUNT(*), SUM(kwota), SUM(godziny)
        FROM robocizna
        WHERE pracownik_id = ? AND data >= ? AND data <= ?
    """, (mechanic_db_id, first_day.isoformat(), today.isoformat()))
    row = cur.fetchone()
    return {
        "month_start": first_day,
        "today":       today,
        "count":       row[0] or 0,
        "amount":      float(row[1] or 0),
        "hours":       float(row[2] or 0),
    }


def test_connection() -> bool:
    try:
        conn = get_connection()
        conn.close()
        log.info("SQLite тест: OK")
        return True
    except Exception as e:
        log.error(f"SQLite тест: ОШИБКА — {e}")
        return False


def get_all_mechanics_from_db(conn) -> list[dict]:
    """SQLite версия — для тестирования."""
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, imie || ' ' || nazwisko FROM pracownicy ORDER BY nazwisko")
        return [{"id": row[0], "name": row[1].strip()} for row in cur.fetchall()]
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"get_all_mechanics_from_db: {e}")
        return []
