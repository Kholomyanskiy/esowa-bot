"""
watchdog.py — обёртка над ботом.
Если бот упал (ошибка сети, перезапуск Firebird и т.д.) —
автоматически перезапускает его через 30 секунд.

Именно этот файл регистрируется в автозапуске, а не main.py напрямую.
"""

import subprocess
import sys
import os
import time
import logging
from datetime import datetime

os.makedirs("logs", exist_ok=True)

logging.basicConfig(
    format="%(asctime)s [WATCHDOG] %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("logs/watchdog.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger()

BOT_SCRIPT = os.path.join(os.path.dirname(__file__), "main.py")
RESTART_DELAY = 30   # секунд до перезапуска после падения
MAX_FAST_CRASHES = 5 # если упал 5 раз за 10 минут — пауза 10 минут


def run():
    crash_times = []

    log.info("Watchdog запущен. Стартую бот...")

    while True:
        start_time = time.time()
        log.info(f"Запуск бота: {BOT_SCRIPT}")

        try:
            proc = subprocess.run(
                [sys.executable, BOT_SCRIPT],
                cwd=os.path.dirname(BOT_SCRIPT)
            )
            exit_code = proc.returncode
        except Exception as e:
            log.error(f"Ошибка запуска: {e}")
            exit_code = -1

        uptime = time.time() - start_time
        log.warning(f"Бот завершился. Код: {exit_code}, аптайм: {uptime:.0f}с")

        # Считаем быстрые падения (быстрее 2 минут)
        now = time.time()
        if uptime < 120:
            crash_times.append(now)
            # Убираем старые (старше 10 минут)
            crash_times = [t for t in crash_times if now - t < 600]

        if len(crash_times) >= MAX_FAST_CRASHES:
            log.error(f"Слишком много быстрых падений ({MAX_FAST_CRASHES}). Пауза 10 минут...")
            crash_times.clear()
            time.sleep(600)
        else:
            log.info(f"Перезапуск через {RESTART_DELAY} секунд...")
            time.sleep(RESTART_DELAY)


if __name__ == "__main__":
    run()
