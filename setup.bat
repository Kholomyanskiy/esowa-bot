@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title eSowa KPI Bot - Установка

echo.
echo  ============================================
echo   eSowa KPI Bot — Мастер установки
echo  ============================================
echo.

:: -----------------------------------------------
:: ШАГ 1: Проверка Python
:: -----------------------------------------------
echo [1/5] Проверка Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  [!] Python не найден!
    echo      Установи Python с флешки:
    echo      папка python_installer\ - запусти .exe
    echo      Обязательно поставь галочку "Add Python to PATH"
    echo.
    echo      После установки запусти этот файл снова.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version') do set PYVER=%%v
echo      OK: %PYVER%

:: -----------------------------------------------
:: ШАГ 2: Установка библиотек
:: -----------------------------------------------
echo.
echo [2/5] Установка библиотек (без интернета)...
if not exist "wheels\" (
    echo  [!] Папка wheels\ не найдена.
    echo      Запусти prepare_offline.py дома перед выездом.
    pause
    exit /b 1
)
pip install --no-index --find-links=wheels -r requirements.txt -q
if errorlevel 1 (
    echo  [!] Ошибка установки библиотек. Смотри вывод выше.
    pause
    exit /b 1
)
echo      OK: все библиотеки установлены

:: -----------------------------------------------
:: ШАГ 3: Проверка config.py
:: -----------------------------------------------
echo.
echo [3/5] Проверка конфигурации...
python -c "
import sys
sys.path.insert(0, '.')
try:
    from config import TELEGRAM_TOKEN, DB_TYPE, ADMIN_CHAT_ID
    errors = []
    if 'ВАШ_ТОКЕН' in TELEGRAM_TOKEN:
        errors.append('TELEGRAM_TOKEN не заполнен')
    if ADMIN_CHAT_ID == 123456789:
        errors.append('ADMIN_CHAT_ID не заполнен')
    if errors:
        for e in errors: print('  [!] ' + e)
        sys.exit(1)
    else:
        print('  OK: config.py заполнен')
except Exception as ex:
    print('  [!] Ошибка чтения config.py:', ex)
    sys.exit(1)
"
if errorlevel 1 (
    echo.
    echo  Открой config.py и заполни:
    echo    TELEGRAM_TOKEN  - токен от @BotFather
    echo    ADMIN_CHAT_ID   - твой Telegram ID (узнать: /myid)
    echo    FIREBIRD.database - путь к .fdb файлу eSowa
    echo.
    echo  После заполнения запусти setup.bat снова.
    pause
    exit /b 1
)

:: -----------------------------------------------
:: ШАГ 4: Тест подключения к базе данных
:: -----------------------------------------------
echo.
echo [4/5] Тест подключения к базе данных eSowa...
python -c "
import sys
sys.path.insert(0, '.')
from core.db import test_connection
ok = test_connection()
sys.exit(0 if ok else 1)
"
if errorlevel 1 (
    echo.
    echo  [!] Не удалось подключиться к базе данных.
    echo.
    echo  Что проверить в config.py:
    echo    - DB_TYPE: firebird или mssql?
    echo    - FIREBIRD.database: правильный путь к .fdb файлу?
    echo    - FIREBIRD.password: попробуй "masterkey"
    echo.
    echo  Запусти explore_db.py чтобы найти базу:
    echo    python explore_db.py
    echo.
    pause
    exit /b 1
)
echo      OK: подключение к eSowa успешно

:: -----------------------------------------------
:: ШАГ 5: Регистрация автозапуска
:: -----------------------------------------------
echo.
echo [5/5] Регистрация автозапуска...

:: Проверяем права администратора
net session >nul 2>&1
if errorlevel 1 (
    echo  [!] Нужны права Администратора для автозапуска.
    echo      Закрой это окно, нажми правой кнопкой на setup.bat
    echo      и выбери "Запустить от имени администратора"
    echo.
    echo  Бот установлен, но автозапуск не настроен.
    pause
    exit /b 1
)

set BOT_DIR=%~dp0
set BOT_DIR=%BOT_DIR:~0,-1%
set TASK_NAME=eSowaKPIBot

schtasks /delete /tn "%TASK_NAME%" /f >nul 2>&1
schtasks /create /tn "%TASK_NAME%" /tr "python \"%BOT_DIR%\watchdog.py\"" /sc ONSTART /delay 0001:00 /ru SYSTEM /rl HIGHEST /f >nul

if errorlevel 1 (
    echo  [!] Ошибка регистрации автозапуска.
    pause
    exit /b 1
)
echo      OK: автозапуск зарегистрирован

:: -----------------------------------------------
:: ГОТОВО
:: -----------------------------------------------
echo.
echo  ============================================
echo   Установка завершена успешно!
echo  ============================================
echo.
echo  Следующие шаги:
echo.
echo  1. Запусти бота вручную для теста:
echo       python main.py
echo.
echo  2. Напиши боту в Telegram: /today
echo     Проверь что данные правильные.
echo.
echo  3. Перезагрузи компьютер и убедись
echo     что бот поднялся автоматически.
echo.
echo  4. Готово — можно уезжать!
echo.
pause

:: Предлагаем сразу запустить бот для теста
set /p RUN="Запустить бот прямо сейчас для теста? (y/n): "
if /i "%RUN%"=="y" (
    echo.
    echo Запускаю бот... (Ctrl+C чтобы остановить)
    echo.
    python main.py
)
