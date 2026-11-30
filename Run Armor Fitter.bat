@echo off
REM Starts the Armor Fitter app.
cd /d "%~dp0"
python app.py
if errorlevel 1 pause
