@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo ============================================================
echo   Offline Regular Expression Testing Studio - Local Launcher
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Virtual environment not found. Creating .venv...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create Python virtual environment. Ensure Python 3.11+ is on PATH.
        pause
        exit /b 1
    )
    echo [2/3] Installing dependencies from requirements.txt...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
)

if not exist "assets\app_icon.ico" (
    echo [INFO] Generating application icon...
    ".venv\Scripts\python.exe" scripts\generate_icon.py
)

echo [3/3] Launching Offline Regular Expression Testing Studio...
".venv\Scripts\python.exe" -m src.main
endlocal
