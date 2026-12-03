@echo off
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
    echo [BLAD] Brak venv! Najpierw odpal install.bat
    pause
    exit /b 1
)
call venv\Scripts\activate.bat
python bot.py
pause