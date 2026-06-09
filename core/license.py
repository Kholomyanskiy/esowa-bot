"""
core/license.py — проверка лицензии.

Бот при запуске и каждые 6 часов проверяет ключ на сервере.
Если ключ деактивирован — бот останавливается.

Твой сервер (простейший): бесплатный Google Sheets + Apps Script,
или любой VPS, или даже Telegram-канал с ключами.
"""

import logging
import hashlib
import os
import json
from datetime import datetime, timedelta
from config import LICENSE_KEY, LICENSE_CHECK_URL

log = logging.getLogger(__name__)

CACHE_FILE = os.path.join("data", "license_cache.json")
CACHE_HOURS = 6       # проверять каждые 6 часов
GRACE_HOURS = 24      # если сервер недоступен — работаем ещё 24ч


def _load_cache() -> dict:
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _save_cache(valid: bool):
    os.makedirs("data", exist_ok=True)
    try:
        with open(CACHE_FILE, "w") as f:
            json.dump({
                "valid": valid,
                "checked_at": datetime.now().isoformat()
            }, f)
    except Exception as e:
        log.warning(f"Не удалось сохранить кэш лицензии: {e}")


def _check_remote() -> bool | None:
    """
    Проверяет ключ на удалённом сервере.
    Возвращает True/False или None если сервер недоступен.
    """
    try:
        import urllib.request
        import urllib.parse

        # Хэшируем ключ чтобы не передавать в открытом виде
        key_hash = hashlib.sha256(LICENSE_KEY.encode()).hexdigest()
        url = f"{LICENSE_CHECK_URL}?key={key_hash}"

        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            valid = data.get("valid", False)
            log.info(f"Лицензия проверена: {'активна' if valid else 'ДЕАКТИВИРОВАНА'}")
            return valid

    except Exception as e:
        log.warning(f"Не удалось проверить лицензию (сервер недоступен): {e}")
        return None


def check_license() -> bool:
    """
    Основная функция проверки. Вызывается при старте и по расписанию.
    Логика:
    - Если кэш свежий (< 6ч) и валидный — пропускаем запрос
    - Иначе проверяем удалённо
    - Если сервер недоступен — grace period 24ч от последней успешной проверки
    """
    cache = _load_cache()
    now = datetime.now()

    # Проверяем нужна ли новая проверка
    if cache.get("valid") and cache.get("checked_at"):
        try:
            last_check = datetime.fromisoformat(cache["checked_at"])
            if (now - last_check) < timedelta(hours=CACHE_HOURS):
                return True  # кэш свежий — не беспокоим сервер
        except Exception:
            pass

    # Идём на сервер
    result = _check_remote()

    if result is True:
        _save_cache(True)
        return True

    if result is False:
        # Явно деактивирован
        _save_cache(False)
        log.error("❌ Лицензия деактивирована. Бот останавливается.")
        return False

    # Сервер недоступен — проверяем grace period
    if cache.get("valid") and cache.get("checked_at"):
        try:
            last_check = datetime.fromisoformat(cache["checked_at"])
            if (now - last_check) < timedelta(hours=GRACE_HOURS):
                log.warning(f"Сервер недоступен — работаем в grace period до {(last_check + timedelta(hours=GRACE_HOURS)).strftime('%H:%M %d.%m')}")
                return True
        except Exception:
            pass

    # Grace period истёк или кэша нет
    log.error("❌ Лицензия не подтверждена и grace period истёк.")
    return False
