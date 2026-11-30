@echo off
REM One-time setup: installs the Python packages Armor Fitter needs.
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
python -m pip install -r requirements.txt
echo.
echo Setup finished. Double-click "Run Armor Fitter.bat" to start the app.
pause
