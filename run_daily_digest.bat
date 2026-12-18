@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist logs mkdir logs
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m automation.daily_search --send-email >> logs\daily_search.log 2>&1
) else (
    py -m automation.daily_search --send-email >> logs\daily_search.log 2>&1
)
exit /b %errorlevel%
