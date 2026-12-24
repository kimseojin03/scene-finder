@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist settings.txt copy settings.example.txt settings.txt >nul
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% --version >nul 2>nul || (echo Python 3.10 or newer is required: https://www.python.org/downloads/ & pause & exit /b 1)
if not exist .venv\ok (
  echo First run: installing. Please wait...
  %PY% -m venv .venv || (pause & exit /b 1)
  .venv\Scripts\python -m pip install -q -r requirements.txt || (echo Install failed. Check the internet connection. & pause & exit /b 1)
  echo ok> .venv\ok
)
.venv\Scripts\python server.py
pause
