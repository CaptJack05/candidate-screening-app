@echo off
REM ══════════════════════════════════════════════════════════════════
REM  Visl AI Labs — AI Candidate Screening Platform
REM  Windows Dev Startup Script
REM  Usage: Double-click or run from the project root directory.
REM ══════════════════════════════════════════════════════════════════

echo.
echo  ██╗   ██╗██╗███████╗██╗      █████╗ ██╗    ██╗
echo  ██║   ██║██║██╔════╝██║     ██╔══██╗██║    ██║
echo  ██║   ██║██║███████╗██║     ███████║██║    ██║
echo  ╚██╗ ██╔╝██║╚════██║██║     ██╔══██║██║    ██║
echo   ╚████╔╝ ██║███████║███████╗██║  ██║███████╗██║
echo    ╚═══╝  ╚═╝╚══════╝╚══════╝╚═╝  ╚═╝╚══════╝╚═╝
echo.
echo  AI Candidate Screening Platform — Local Dev Server
echo ══════════════════════════════════════════════════════
echo.

REM ── Step 1: Check Python ─────────────────────────────────────
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not on PATH.
    echo         Install Python 3.10+ from https://python.org
    pause
    exit /b 1
)
echo [OK] Python found.

REM ── Step 2: Navigate to backend ──────────────────────────────
cd /d "%~dp0src\backend"

REM ── Step 3: Create/activate virtual environment ──────────────
IF NOT EXIST ".venv" (
    echo [INFO] Creating virtual environment...
    python -m venv .venv
)
echo [INFO] Activating virtual environment...
call .venv\Scripts\activate.bat

REM ── Step 4: Install dependencies ─────────────────────────────
echo [INFO] Installing/updating dependencies from requirements.txt...
pip install -r requirements.txt --quiet
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Dependency installation failed. Check requirements.txt and your internet connection.
    pause
    exit /b 1
)
echo [OK] Dependencies installed.

REM ── Step 5: Copy .env if not present ─────────────────────────
IF NOT EXIST ".env" (
    IF EXIST ".env.example" (
        echo [INFO] No .env found — copying from .env.example...
        copy ".env.example" ".env" >nul
        echo [WARN] Please edit src\backend\.env and set your API keys before running the pipeline.
    )
)

REM ── Step 6: Launch Uvicorn ────────────────────────────────────
echo.
echo [START] Launching Uvicorn server...
echo         Dashboard → http://localhost:8000
echo         API Docs  → http://localhost:8000/docs
echo         Press Ctrl+C to stop.
echo.
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

pause
