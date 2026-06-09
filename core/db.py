"""
core/db.py — переключатель между тестовым и реальным коннектором.
TEST_MODE=True  → SQLite (тест дома)
TEST_MODE=False → Firebird / MSSQL (у клиента)
"""

import logging
from config import TEST_MODE

log = logging.getLogger(__name__)

if TEST_MODE:
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
    from test_setup.db_sqlite import (
        get_connection,
        get_mechanic_stats_today,
        get_mechanic_stats_month,
        test_connection,
        get_all_mechanics_from_db,
    )
    log.warning("⚠️  ТЕСТОВЫЙ РЕЖИМ (SQLite). Поменяй TEST_MODE=False перед установкой у клиента!")
else:
    from core.db_real import (
        get_connection,
        get_mechanic_stats_today,
        get_mechanic_stats_month,
        test_connection,
        get_all_mechanics_from_db,
    )
