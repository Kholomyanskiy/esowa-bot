"""
test_setup/create_test_db.py
Создаёт тестовую SQLite базу данных которая имитирует структуру eSowa.
Используй для тестирования дома без реального Firebird/MSSQL.

Запуск:
    python test_setup/create_test_db.py
"""

import sqlite3
import os
import random
from datetime import date, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "esowa_test.db")


def create():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Таблица механиков (аналог PRACOWNICY в eSowa)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pracownicy (
            id       INTEGER PRIMARY KEY,
            imie     TEXT NOT NULL,
            nazwisko TEXT NOT NULL
        )
    """)

    # Таблица работ (аналог ROBOCIZNA в eSowa)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS robocizna (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            pracownik_id  INTEGER NOT NULL,
            data          TEXT NOT NULL,
            opis          TEXT,
            godziny       REAL NOT NULL,
            kwota         REAL NOT NULL,
            FOREIGN KEY (pracownik_id) REFERENCES pracownicy(id)
        )
    """)

    # Механики
    mechanics = [
        (1, "Иван",   "Петров"),
        (2, "Пётр",   "Сидоров"),
        (3, "Алексей","Иванов"),
    ]
    cur.executemany(
        "INSERT OR IGNORE INTO pracownicy (id, imie, nazwisko) VALUES (?,?,?)",
        mechanics
    )

    # Генерируем данные за последние 30 дней
    today = date.today()
    cur.execute("DELETE FROM robocizna")  # чистим перед заполнением

    works = [
        "Замена масла",
        "Диагностика двигателя",
        "Замена тормозных колодок",
        "Регулировка развал-схождения",
        "Замена фильтров",
        "Ремонт подвески",
        "Замена ремня ГРМ",
        "Шиномонтаж",
    ]

    rows = []
    for mechanic_id in [1, 2, 3]:
        for days_ago in range(30):
            day = today - timedelta(days=days_ago)
            # Пропускаем воскресенья
            if day.weekday() == 6:
                continue
            # 1-4 работы в день
            num_works = random.randint(1, 4)
            for _ in range(num_works):
                hours = round(random.uniform(0.5, 3.0), 1)
                rate  = random.choice([120, 140, 150, 160])
                amount = round(hours * rate, 2)
                rows.append((
                    mechanic_id,
                    day.isoformat(),
                    random.choice(works),
                    hours,
                    amount
                ))

    cur.executemany(
        "INSERT INTO robocizna (pracownik_id, data, opis, godziny, kwota) VALUES (?,?,?,?,?)",
        rows
    )

    conn.commit()

    # Статистика
    cur.execute("SELECT COUNT(*) FROM robocizna")
    total = cur.fetchone()[0]

    print(f"✅ Тестовая база создана: {DB_PATH}")
    print(f"   Механиков: {len(mechanics)}")
    print(f"   Записей о работах: {total}")
    print()
    print("Механики для теста:")
    for mid, name, surname in mechanics:
        cur.execute(
            "SELECT SUM(godziny), SUM(kwota) FROM robocizna "
            "WHERE pracownik_id=? AND data >= ?",
            (mid, today.replace(day=1).isoformat())
        )
        row = cur.fetchone()
        print(f"  ID={mid}  {name} {surname}  |  месяц: {row[0] or 0:.1f}ч / {row[1] or 0:.0f} PLN")

    conn.close()


if __name__ == "__main__":
    create()
