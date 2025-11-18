@echo off
title Run Interactive Dashboard
echo.
echo ======================================================
echo        Starting Interactive Dashboard
echo ======================================================
echo.

REM --- Step 1: Check Python installation ---
python --version >nul 2>&1
IF ERRORLEVEL 1 (
    echo [ERROR] Python not found. Please install Python and add it to PATH.
    pause
    exit /b
)

REM --- Step 2: Install required packages globally ---
echo Installing required Python packages...
pip install --quiet pandas openpyxl lxml streamlit plotly
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Failed to install Python packages.
    pause
    exit /b
)

REM --- Step 3: Launch Interactive Dashboard ---
echo.
echo ======================================================
echo       Launching Streamlit Dashboard
echo ======================================================
start cmd /k "streamlit run interactive_test_report_dashboard.py"

echo.
echo Dashboard started in a new window.
echo ======================================================
pause
