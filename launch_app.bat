@echo off
rem Launch the Thread Scheduler GUI from this folder
cd /d "%~dp0"
rem Activate venv if present (optional)
if exist "venv\Scripts\activate.bat" (
  call "venv\Scripts\activate.bat"
)
python thread_scheduler_app.py
rem Pause so the cmd window stays open after the app exits (errors will be visible)
pause
