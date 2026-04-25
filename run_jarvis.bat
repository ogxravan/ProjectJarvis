@echo off
title Jarvis Premium AI Assistant
setlocal

cd /d "%~dp0"

:: Activate virtual environment
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
) else (
    echo Virtual environment not found. Creating...
    python -m venv venv
    call venv\Scripts\activate.bat
    pip install -r requirements.txt
)

:: Header
echo.
echo ========================================
echo    JARVIS PREMIUM AI ASSISTANT
echo    Say "Jarvis" to wake up
echo ========================================
echo.

:: Start Jarvis
python jarvis_premium.py

:: Keep window open on error
if errorlevel 1 (
    echo.
    echo Jarvis exited with error
    pause
)

endlocal
