@echo off
REM LeapTutor AI - one-click start for Windows
cd /d "%~dp0"
if not exist .venv (
  echo Creating virtual environment...
  python -m venv .venv || (echo Python 3.10+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
if not exist .env copy .env.example .env >nul
echo.
echo  LeapTutor AI is starting...
echo  Demo:     http://localhost:8100/demo
echo  API docs: http://localhost:8100/docs
echo.
start "" http://localhost:8100/demo
python -m uvicorn app.main:app --host 0.0.0.0 --port 8100
