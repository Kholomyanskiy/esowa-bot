#!/usr/bin/env python3
"""
ЗАПУСКАЙ ДОМА (где есть интернет) — один раз перед выездом к клиенту.

Скачивает все Python-библиотеки в папку wheels/
чтобы потом установить их на компьютере клиента БЕЗ интернета.

Использование:
    python prepare_offline.py
"""

import subprocess
import sys
import os

WHEELS_DIR = os.path.join(os.path.dirname(__file__), "wheels")

# Все нужные библиотеки с зависимостями
PACKAGES = [
    "python-telegram-bot==21.6",
    "aiocron==1.8",
    "fdb==2.0.2",       # Firebird
    "pyodbc==5.1.0",    # MS SQL Server
]

def main():
    os.makedirs(WHEELS_DIR, exist_ok=True)
    print("=" * 55)
    print(" Подготовка offline-пакетов для eSowa KPI Bot")
    print("=" * 55)
    print(f"\nПапка загрузки: {WHEELS_DIR}\n")

    for package in PACKAGES:
        print(f"[..] Скачиваю {package} ...")
        result = subprocess.run([
            sys.executable, "-m", "pip", "download",
            package,
            "--dest", WHEELS_DIR,
            "--platform", "win_amd64",   # для Windows 64-bit
            "--python-version", "3.11",  # для Python 3.11
            "--only-binary=:all:",
            "--quiet"
        ], capture_output=True, text=True)

        if result.returncode == 0:
            print(f"  ✅ {package}")
        else:
            # Если нет бинарников — скачиваем исходники (sdist)
            result2 = subprocess.run([
                sys.executable, "-m", "pip", "download",
                package,
                "--dest", WHEELS_DIR,
                "--quiet"
            ], capture_output=True, text=True)
            if result2.returncode == 0:
                print(f"  ✅ {package} (source)")
            else:
                print(f"  ❌ {package}: {result2.stderr.strip()}")

    # Считаем что скачали
    files = os.listdir(WHEELS_DIR)
    total_mb = sum(
        os.path.getsize(os.path.join(WHEELS_DIR, f))
        for f in files
    ) / (1024 * 1024)

    print(f"\n{'='*55}")
    print(f"Скачано файлов: {len(files)}")
    print(f"Общий размер:   {total_mb:.1f} MB")
    print(f"\nТеперь скопируй ВСЮ папку esowa_bot/ на флешку.")
    print(f"На компьютере клиента запусти: install.bat")
    print("=" * 55)

if __name__ == "__main__":
    main()
