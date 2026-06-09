"""
core/mechanics.py — управление механиками
Хранит привязку: Telegram chat_id ↔ запись в базе eSowa
"""

import json
import os
import logging
from config import DATA_DIR

log = logging.getLogger(__name__)

MECHANICS_FILE = os.path.join(DATA_DIR, "mechanics.json")


def _load() -> dict:
    """Загружает данные из файла. Если файла нет — возвращает пустую структуру."""
    if not os.path.exists(MECHANICS_FILE):
        return {"mechanics": {}, "pending_tokens": {}}
    with open(MECHANICS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(MECHANICS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
#  ТОКЕНЫ ДЛЯ ПРИВЯЗКИ (одноразовые ссылки)
# ---------------------------------------------------------------------------

def create_token(token: str, mechanic_db_id: int, name: str, monthly_plan: float = None):
    """
    Администратор вызывает эту функцию — создаёт одноразовый токен для механика.
    Механик получит ссылку: t.me/botname?start=TOKEN
    """
    from config import DEFAULT_MONTHLY_PLAN
    data = _load()
    data["pending_tokens"][token] = {
        "mechanic_db_id": mechanic_db_id,
        "name":           name,
        "monthly_plan":   monthly_plan or DEFAULT_MONTHLY_PLAN,
    }
    _save(data)
    log.info(f"Создан токен для механика '{name}' (db_id={mechanic_db_id})")


def activate_token(token: str, chat_id: int) -> dict | None:
    """
    Механик переходит по ссылке → токен сгорает → chat_id привязывается.
    Возвращает данные механика или None если токен неверный/уже использован.
    """
    data = _load()
    if token not in data["pending_tokens"]:
        log.warning(f"Попытка активации несуществующего токена: {token}")
        return None

    mechanic_info = data["pending_tokens"].pop(token)
    mechanic_info["chat_id"] = chat_id
    mechanic_info["active"] = True

    # Сохраняем по chat_id как ключу
    data["mechanics"][str(chat_id)] = mechanic_info
    _save(data)
    log.info(f"Механик '{mechanic_info['name']}' привязан к chat_id={chat_id}")
    return mechanic_info


# ---------------------------------------------------------------------------
#  ПОЛУЧЕНИЕ ДАННЫХ
# ---------------------------------------------------------------------------

def get_mechanic(chat_id: int) -> dict | None:
    """Возвращает данные механика по его Telegram chat_id или None."""
    data = _load()
    return data["mechanics"].get(str(chat_id))


def get_all_mechanics() -> list[dict]:
    """Возвращает список всех зарегистрированных механиков."""
    data = _load()
    result = []
    for chat_id, info in data["mechanics"].items():
        if info.get("active"):
            result.append({**info, "chat_id": int(chat_id)})
    return result


def is_admin(chat_id: int) -> bool:
    from config import ADMIN_CHAT_ID
    return chat_id == ADMIN_CHAT_ID


def mechanic_exists(chat_id: int) -> bool:
    return get_mechanic(chat_id) is not None


# ---------------------------------------------------------------------------
#  PIN-КОДЫ (для самостоятельной регистрации механиков)
# ---------------------------------------------------------------------------

def create_pin(mechanic_db_id: int) -> str:
    """Администратор создаёт PIN для механика. Возвращает 4-значный код."""
    import random
    pin = str(random.randint(1000, 9999))
    data = _load()
    if "pins" not in data:
        data["pins"] = {}
    data["pins"][str(mechanic_db_id)] = pin
    _save(data)
    log.info(f"PIN создан для db_id={mechanic_db_id}")
    return pin


def get_pin(mechanic_db_id: int) -> str | None:
    """Возвращает PIN механика или None если не установлен."""
    data = _load()
    return data.get("pins", {}).get(str(mechanic_db_id))


def register_mechanic(chat_id: int, mechanic_db_id: int, name: str):
    """Регистрирует механика после успешного ввода PIN."""
    from config import DEFAULT_MONTHLY_PLAN
    data = _load()
    data["mechanics"][str(chat_id)] = {
        "chat_id":        chat_id,
        "mechanic_db_id": mechanic_db_id,
        "name":           name,
        "monthly_plan":   DEFAULT_MONTHLY_PLAN,
        "active":         True,
    }
    _save(data)
    log.info(f"Механик '{name}' зарегистрирован (chat_id={chat_id})")


def check_pin_attempts(mechanic_db_id: int) -> tuple:
    """
    Проверяет лимит попыток PIN.
    Возвращает (можно_пробовать: bool, осталось_попыток: int).
    """
    import time
    MAX_ATTEMPTS = 5
    LOCKOUT_SECONDS = 300  # 5 минут

    data = _load()
    attempts = data.get("pin_attempts", {}).get(str(mechanic_db_id), {})
    count = attempts.get("count", 0)
    last_fail = attempts.get("last_fail", 0)

    if count >= MAX_ATTEMPTS and (time.time() - last_fail) > LOCKOUT_SECONDS:
        data.setdefault("pin_attempts", {})[str(mechanic_db_id)] = {"count": 0, "last_fail": 0}
        _save(data)
        return True, MAX_ATTEMPTS

    if count >= MAX_ATTEMPTS:
        return False, 0

    return True, MAX_ATTEMPTS - count


def record_pin_fail(mechanic_db_id: int):
    """Записывает неудачную попытку ввода PIN."""
    import time
    data = _load()
    attempts = data.setdefault("pin_attempts", {}).setdefault(str(mechanic_db_id), {"count": 0})
    attempts["count"] = attempts.get("count", 0) + 1
    attempts["last_fail"] = time.time()
    _save(data)
    log.warning(f"Неверный PIN db_id={mechanic_db_id}, попыток: {attempts['count']}")


def reset_pin_attempts(mechanic_db_id: int):
    """Сбрасывает счётчик после успешного входа."""
    data = _load()
    data.setdefault("pin_attempts", {}).pop(str(mechanic_db_id), None)
    _save(data)


def fix_double_registration(chat_id: int, mechanic_db_id: int):
    """Удаляет старые привязки того же db_id перед новой регистрацией."""
    data = _load()
    old = [cid for cid, m in data["mechanics"].items()
           if m.get("mechanic_db_id") == mechanic_db_id and cid != str(chat_id)]
    for old_cid in old:
        log.warning(f"Удаляю старую привязку chat_id={old_cid} для db_id={mechanic_db_id}")
        del data["mechanics"][old_cid]
    if old:
        _save(data)


def unregister_mechanic(mechanic_db_id: int):
    """
    Удаляет привязку механика (для перерегистрации).
    После этого механик снова появится в списке и сможет привязаться заново.
    """
    data = _load()
    old_chats = [
        cid for cid, m in data["mechanics"].items()
        if m.get("mechanic_db_id") == mechanic_db_id
    ]
    for cid in old_chats:
        del data["mechanics"][cid]
        log.info(f"Привязка удалена: db_id={mechanic_db_id}, chat_id={cid}")
    if old_chats:
        _save(data)
    reset_pin_attempts(mechanic_db_id)


def set_mechanic_plan(mechanic_db_id: int, new_plan: int):
    """Устанавливает месячный план для механика."""
    data = _load()
    for cid, m in data["mechanics"].items():
        if m.get("mechanic_db_id") == mechanic_db_id:
            m["monthly_plan"] = new_plan
            _save(data)
            log.info(f"План механика db_id={mechanic_db_id} установлен: {new_plan} PLN")
            return
    log.warning(f"set_mechanic_plan: механик db_id={mechanic_db_id} не найден")


def get_lang(chat_id: int) -> str:
    """Возвращает язык пользователя (ru/pl/uk)."""
    data = _load()
    m = data["mechanics"].get(str(chat_id))
    if m:
        return m.get("lang", "ru")
    return data.get("lang_temp", {}).get(str(chat_id), "ru")


def set_lang(chat_id: int, lang: str):
    """Сохраняет язык — до регистрации в temp, после в профиле."""
    data = _load()
    # Если механик уже зарегистрирован
    if str(chat_id) in data["mechanics"]:
        data["mechanics"][str(chat_id)]["lang"] = lang
    else:
        # Временно до регистрации
        if "lang_temp" not in data:
            data["lang_temp"] = {}
        data["lang_temp"][str(chat_id)] = lang
    _save(data)


def set_admin_lang(chat_id: int, lang: str):
    """Язык для администратора (хранится отдельно)."""
    data = _load()
    if "admin_langs" not in data:
        data["admin_langs"] = {}
    data["admin_langs"][str(chat_id)] = lang
    _save(data)


def get_admin_lang(chat_id: int) -> str:
    """Язык администратора."""
    data = _load()
    return data.get("admin_langs", {}).get(str(chat_id), None)
