@echo off
REM Launches Activity Logger on Windows. Prefers the project's .venv (has
REM pystray for the system tray icon); falls back to plain pythonw
REM otherwise.
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    ".venv\Scripts\pythonw.exe" -m activity_logger.app
) else (
    pythonw -m activity_logger.app
)
