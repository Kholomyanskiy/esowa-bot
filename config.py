# =============================================================================
#  КОНФИГ — заполни здесь, больше ничего трогать не нужно
# =============================================================================

# --- РЕЖИМ ТЕСТИРОВАНИЯ ---
# True  = SQLite локальная база (тест дома)
# False = реальная eSowa у клиента (Firebird / MSSQL)
TEST_MODE = True   # ← поменяй на False перед установкой у клиента

# --- TELEGRAM ---
TELEGRAM_TOKEN = "YOUR_BOT_TOKEN_HERE"   # получить у @BotFather

# --- ЛИЦЕНЗИЯ ---
LICENSE_KEY = "YOUR_LICENSE_KEY_HERE"
LICENSE_CHECK_URL = "https://your-license-server.com/check"

# --- ТИП БАЗЫ ДАННЫХ ---
# Выбери один: "firebird" или "mssql"
DB_TYPE = "firebird"

# --- ПОДКЛЮЧЕНИЕ К БД (Firebird) ---
FIREBIRD = {
    "host":     "localhost",          # или IP компьютера-сервера
    "port":     3050,
    "database": "C:/eSowa/data/esowa.fdb",   # путь к .fdb файлу
    "user":     "SYSDBA",
    "password": "masterkey",
    "charset":  "WIN1250",
}

# --- ПОДКЛЮЧЕНИЕ К БД (MS SQL Server) ---
# Используется если DB_TYPE = "mssql"
MSSQL = {
    "server":   "localhost\\SQLEXPRESS",
    "database": "eSowa",
    "user":     "sa",
    "password": "YOUR_MSSQL_PASSWORD",
    # Или Windows Auth (оставь user/password пустыми и поставь trusted=True):
    "trusted_connection": False,
}

# --- ПЛАН (выработка в PLN за месяц по умолчанию) ---
# Можно задать индивидуально на механика в data/mechanics.json
DEFAULT_MONTHLY_PLAN = 12000   # PLN

# --- РАСПИСАНИЕ ---
# Автоматическая отправка отчёта каждый день в это время
AUTO_REPORT_TIME = "18:00"     # формат HH:MM

# --- ЗАПРОС МОТИВАЦИИ ---
# Бот спрашивает механика о мотивации раз в неделю
FEEDBACK_DAY = "friday"        # monday/tuesday/.../sunday
FEEDBACK_TIME = "17:00"

# --- ID АДМИНИСТРАТОРА ---
# Telegram chat_id владельца/администратора (узнать: написать боту /myid)
ADMIN_CHAT_ID = 0   # ЗАМЕНИТЬ: напиши боту /myid и вставь число

# --- ПАПКИ ---
DATA_DIR  = "data"
LOGS_DIR  = "logs"
