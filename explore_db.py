"""
explore_db.py — ИНСТРУМЕНТ ОБСЛЕДОВАНИЯ БАЗЫ ДАННЫХ

Запускай это на месте (этап 1) чтобы найти правильные таблицы и поля.
Не изменяет данные — только читает.

Использование:
    python explore_db.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import DB_TYPE
from core.db import get_connection


def list_tables(conn):
    """Список всех таблиц в базе."""
    print("\n" + "="*60)
    print("ТАБЛИЦЫ В БАЗЕ ДАННЫХ")
    print("="*60)

    if DB_TYPE == "firebird":
        cur = conn.cursor()
        cur.execute("""
            SELECT RDB$RELATION_NAME 
            FROM RDB$RELATIONS 
            WHERE RDB$SYSTEM_FLAG = 0
            ORDER BY RDB$RELATION_NAME
        """)
        tables = [row[0].strip() for row in cur.fetchall()]
    else:
        cur = conn.cursor()
        cur.execute("""
            SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_NAME
        """)
        tables = [row[0] for row in cur.fetchall()]

    for i, t in enumerate(tables, 1):
        print(f"  {i:3}. {t}")
    return tables


def describe_table(conn, table_name: str):
    """Структура конкретной таблицы."""
    print(f"\n{'='*60}")
    print(f"ТАБЛИЦА: {table_name}")
    print("="*60)

    if DB_TYPE == "firebird":
        cur = conn.cursor()
        cur.execute(f"""
            SELECT rf.RDB$FIELD_NAME, f.RDB$FIELD_TYPE, f.RDB$FIELD_LENGTH
            FROM RDB$RELATION_FIELDS rf
            JOIN RDB$FIELDS f ON rf.RDB$FIELD_SOURCE = f.RDB$FIELD_NAME
            WHERE rf.RDB$RELATION_NAME = '{table_name.upper()}'
            ORDER BY rf.RDB$FIELD_POSITION
        """)
    else:
        cur = conn.cursor()
        cur.execute(f"""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = '{table_name}'
            ORDER BY ORDINAL_POSITION
        """)

    rows = cur.fetchall()
    for r in rows:
        name = r[0].strip() if r[0] else "?"
        dtype = r[1]
        print(f"  {name:<35} {dtype}")


def preview_table(conn, table_name: str, limit=5):
    """Первые несколько строк таблицы."""
    print(f"\n--- Первые {limit} строк из {table_name} ---")
    try:
        cur = conn.cursor()
        cur.execute(f"SELECT FIRST {limit} * FROM {table_name}" if DB_TYPE == "firebird"
                    else f"SELECT TOP {limit} * FROM {table_name}")
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]
        print("  " + " | ".join(str(c)[:15] for c in cols))
        print("  " + "-"*80)
        for row in rows:
            print("  " + " | ".join(str(v)[:15] if v is not None else "NULL" for v in row))
    except Exception as e:
        print(f"  Ошибка: {e}")


def search_tables_by_keyword(tables: list, keywords: list):
    """Ищет таблицы по ключевым словам (польск./русск.)."""
    print(f"\n{'='*60}")
    print("ПОИСК ТАБЛИЦ ПО КЛЮЧЕВЫМ СЛОВАМ")
    print("="*60)
    kw_lower = [k.lower() for k in keywords]
    found = [t for t in tables if any(k in t.lower() for k in kw_lower)]
    if found:
        for t in found:
            print(f"  ✅ {t}")
    else:
        print("  ❌ Не найдено. Смотри полный список выше.")
    return found


def main():
    print("\n🔍 ИНСТРУМЕНТ ОБСЛЕДОВАНИЯ БАЗЫ ДАННЫХ eSowa")
    print(f"   Тип: {DB_TYPE.upper()}")

    try:
        conn = get_connection()
        print("   ✅ Подключение успешно!")
    except Exception as e:
        print(f"   ❌ Ошибка подключения: {e}")
        print("\nПроверь config.py:")
        print("  1. Правильный DB_TYPE (firebird или mssql)")
        print("  2. Правильный путь к файлу БД или хост")
        print("  3. Правильные логин/пароль")
        return

    tables = list_tables(conn)

    print("\n" + "="*60)
    print("ПОИСК ТАБЛИЦ С ДАННЫМИ О РАБОТАХ И МЕХАНИКАХ")
    print("="*60)

    # Ключевые слова на польском (eSowa — польская система)
    keywords_work = ["ZLEC", "PRAC", "ROBO", "GODZ", "NAPRAW", "USŁUG", "ORDER", "WORK"]
    keywords_emp  = ["PRACOW", "MECHAN", "EMPLOY", "WORKER", "STAFF", "OSOBA"]

    print("\n🔧 Вероятно, это таблицы РАБОТ/ЗАКАЗОВ:")
    found_work = search_tables_by_keyword(tables, keywords_work)

    print("\n👤 Вероятно, это таблицы СОТРУДНИКОВ:")
    found_emp = search_tables_by_keyword(tables, keywords_emp)

    # Интерактивный режим
    print("\n" + "="*60)
    print("ИНТЕРАКТИВНОЕ ОБСЛЕДОВАНИЕ")
    print("="*60)
    print("Команды:")
    print("  d <НАЗВАНИЕ_ТАБЛИЦЫ>  — структура таблицы")
    print("  p <НАЗВАНИЕ_ТАБЛИЦЫ>  — первые строки таблицы")
    print("  q                     — выйти")
    print()

    while True:
        try:
            cmd = input(">>> ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not cmd or cmd == "q":
            break
        parts = cmd.split(maxsplit=1)
        if len(parts) < 2:
            continue
        action, table = parts[0], parts[1].strip().upper()

        if action == "d":
            describe_table(conn, table)
        elif action == "p":
            preview_table(conn, table)
        else:
            print("  Неизвестная команда. Используй: d <таблица> или p <таблица>")

    conn.close()
    print("\n✅ Готово. Запиши названия нужных таблиц и обнови core/db.py")


if __name__ == "__main__":
    main()
