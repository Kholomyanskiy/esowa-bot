"""
core/db_real.py — реальный коннектор к eSowa (Firebird / MSSQL)
Используется когда TEST_MODE=False
"""

import logging
from datetime import date
from config import DB_TYPE, FIREBIRD, MSSQL

log = logging.getLogger(__name__)


def get_connection():
    if DB_TYPE == "firebird":
        return _connect_firebird()
    elif DB_TYPE == "mssql":
        return _connect_mssql()
    else:
        raise ValueError(f"Неизвестный DB_TYPE: {DB_TYPE}")


def _connect_firebird():
    try:
        import fdb
        conn = fdb.connect(
            host=FIREBIRD["host"],
            port=FIREBIRD["port"],
            database=FIREBIRD["database"],
            user=FIREBIRD["user"],
            password=FIREBIRD["password"],
            charset=FIREBIRD["charset"],
        )
        log.info("Firebird: соединение установлено")
        return conn
    except Exception as e:
        log.error(f"Firebird: ошибка подключения — {e}")
        raise


def _connect_mssql():
    try:
        import pyodbc
        if MSSQL.get("trusted_connection"):
            conn_str = (
                f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                f"SERVER={MSSQL['server']};"
                f"DATABASE={MSSQL['database']};"
                f"Trusted_Connection=yes;"
            )
        else:
            conn_str = (
                f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                f"SERVER={MSSQL['server']};"
                f"DATABASE={MSSQL['database']};"
                f"UID={MSSQL['user']};"
                f"PWD={MSSQL['password']};"
            )
        conn = pyodbc.connect(conn_str)
        log.info("MSSQL: соединение установлено")
        return conn
    except Exception as e:
        log.error(f"MSSQL: ошибка подключения — {e}")
        raise


def get_mechanic_stats_today(conn, mechanic_db_id: int) -> dict:
    today = date.today()
    # --- АДАПТИРОВАТЬ ПОД РЕАЛЬНЫЕ ТАБЛИЦЫ eSowa ---
    query = """
        SELECT COUNT(*), SUM(r.kwota), SUM(r.godziny)
        FROM robocizna r
        WHERE r.pracownik_id = ?
          AND CAST(r.data AS DATE) = ?
    """
    try:
        cur = conn.cursor()
        cur.execute(query, (mechanic_db_id, today))
        row = cur.fetchone()
        return {
            "date":   today,
            "count":  row[0] or 0,
            "amount": float(row[1] or 0),
            "hours":  float(row[2] or 0),
        }
    except Exception as e:
        log.error(f"get_mechanic_stats_today({mechanic_db_id}): {e}")
        return {"date": today, "count": 0, "amount": 0.0, "hours": 0.0}


def get_mechanic_stats_month(conn, mechanic_db_id: int) -> dict:
    today = date.today()
    first_day = today.replace(day=1)
    query = """
        SELECT COUNT(*), SUM(r.kwota), SUM(r.godziny)
        FROM robocizna r
        WHERE r.pracownik_id = ?
          AND CAST(r.data AS DATE) >= ?
          AND CAST(r.data AS DATE) <= ?
    """
    try:
        cur = conn.cursor()
        cur.execute(query, (mechanic_db_id, first_day, today))
        row = cur.fetchone()
        return {
            "month_start": first_day,
            "today":       today,
            "count":       row[0] or 0,
            "amount":      float(row[1] or 0),
            "hours":       float(row[2] or 0),
        }
    except Exception as e:
        log.error(f"get_mechanic_stats_month({mechanic_db_id}): {e}")
        return {"month_start": first_day, "today": today,
                "count": 0, "amount": 0.0, "hours": 0.0}


def test_connection() -> bool:
    try:
        conn = get_connection()
        conn.close()
        log.info("Тест подключения: OK")
        return True
    except Exception as e:
        log.error(f"Тест подключения: ОШИБКА — {e}")
        return False


def get_all_mechanics_from_db(conn) -> list[dict]:
    """
    Возвращает список всех механиков из базы eSowa.
    АДАПТИРОВАТЬ: заменить 'pracownicy', 'id', 'imie', 'nazwisko'
    на реальные имена таблицы и полей.
    """
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, imie || ' ' || nazwisko FROM pracownicy ORDER BY nazwisko")
        return [{"id": row[0], "name": row[1].strip()} for row in cur.fetchall()]
    except Exception as e:
        log.error(f"get_all_mechanics_from_db: {e}")
        return []
