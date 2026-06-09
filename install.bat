@echo off
chcp 65001 >nul
echo ============================================
echo  eSowa KPI Bot - Установка (offline)
echo ============================================
echo.

REM Проверяем Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [!] Python не найден!
    echo.
    echo Установи Python 3.11 с флешки:
    echo   Папка: \python_installer\python-3.11.9-amd64.exe
    echo   При установке поставь галочку "Add Python to PATH"
    echo.
    pause
    exit /b 1
)

echo [OK] Python найден
python --version
echo.

REM Устанавливаем библиотеки из папки wheels (без интернета)
echo [..] Устанавливаю библиотеки...
pip install --no-index --find-links=wheels -r ..\esowa_bot\requirements.txt

if errorlevel 1 (
    echo.
    echo [!] Ошибка установки библиотек
    pause
    exit /b 1
)

echo.
echo [OK] Все библиотеки установлены!
echo.
echo Следующий шаг:
echo   1. Открой файл: esowa_bot\config.py
echo   2. Заполни TELEGRAM_TOKEN и путь к базе данных
echo   3. Запусти: start_bot.bat
echo.
pause
