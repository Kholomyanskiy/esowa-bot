@echo off
chcp 65001 >nul
:: Запускать от имени Администратора!
:: Регистрирует eSowa KPI Bot в Планировщике задач Windows
:: Бот будет запускаться автоматически при старте компьютера,
:: даже если никто не вошёл в систему.

echo ============================================
echo  eSowa KPI Bot - Регистрация автозапуска
echo ============================================
echo.
echo [!] Убедись что запускаешь от имени Администратора
echo.

:: Путь к боту — берём папку где лежит этот .bat файл
set BOT_DIR=%~dp0
set BOT_DIR=%BOT_DIR:~0,-1%
set PYTHON_PATH=python
set TASK_NAME=eSowaKPIBot

:: Удаляем старую задачу если была
schtasks /delete /tn "%TASK_NAME%" /f >nul 2>&1

:: Создаём новую задачу
schtasks /create ^
  /tn "%TASK_NAME%" ^
  /tr "%PYTHON_PATH% \"%BOT_DIR%\watchdog.py\"" ^
  /sc ONSTART ^
  /delay 0001:00 ^
  /ru SYSTEM ^
  /rl HIGHEST ^
  /f

if errorlevel 1 (
    echo.
    echo [!] Ошибка регистрации. Запусти от имени Администратора.
    pause
    exit /b 1
)

echo.
echo [OK] Автозапуск зарегистрирован!
echo      Задача: %TASK_NAME%
echo      Бот будет стартовать через 1 минуту после включения компьютера.
echo.
echo Проверить: Пуск - Планировщик задач - %TASK_NAME%
echo Удалить:   schtasks /delete /tn "%TASK_NAME%" /f
echo.
pause
