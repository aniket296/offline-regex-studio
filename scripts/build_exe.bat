@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0\.."

echo ============================================================
echo   Building OfflineRegexStudio.exe (PyInstaller Standalone)
echo ============================================================

if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] .venv not found. Create it and install requirements first.
    exit /b 1
)

call ".venv\Scripts\activate.bat"

echo [1/3] Running automated pytest unit test suite...
pytest -q
if errorlevel 1 (
    echo [ERROR] Unit tests failed. Aborting build.
    exit /b 1
)

echo [2/3] Generating multi-resolution Windows icon...
python scripts\generate_icon.py
if errorlevel 1 (
    echo [ERROR] Icon generation failed.
    exit /b 1
)

echo [3/3] Packaging standalone Windows executable via PyInstaller...
pyinstaller --clean --noconfirm build_windows.spec
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

if not exist "dist\OfflineRegexStudio.exe" (
    echo [ERROR] Expected output dist\OfflineRegexStudio.exe was not created.
    exit /b 1
)

echo.
echo [SUCCESS] Standalone executable built: dist\OfflineRegexStudio.exe
endlocal
exit /b 0
