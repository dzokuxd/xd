@echo off
cd /d "%~dp0"
echo === Instalacja EasyAge Bot ===
set PY=
where python >nul 2>nul && set PY=python
if not defined PY where py >nul 2>nul && set PY=py
if not defined PY (
    echo [BLAD] Nie znaleziono Pythona w PATH.
    echo Zainstaluj Python z python.org i zaznacz "Add python.exe to PATH".
    pause
    exit /b 1
)
echo Uzywam: %PY%
%PY% -m venv venv
call venv\Scripts\activate.bat
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo GOTOWE! Edytuj plik .env (wklej token), potem odpal start.bat
pause