@echo off
rem run_report.bat - Weekly Report Bot launcher
rem Called by Task Scheduler (no log redirect - logging handled by main.py setup_logging)

cd /d "%~dp0"

rem Use absolute venv python path (CLAUDE.md Critical Rules)
"%~dp0.venv\Scripts\python.exe" main.py

rem Propagate Python exit code so Task Scheduler can detect failures
exit /b %ERRORLEVEL%
