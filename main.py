"""
main.py — точка входа
"""
import sys
import os

# Добавляем корневую папку в PATH
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.telegram_bot import run

if __name__ == "__main__":
    run()
