@echo off
setlocal
cd /d "C:\Users\Admin\Desktop\open cotributions"
if not exist logs mkdir logs
py -m automation.daily_search --send-email >> logs\daily_search.log 2>&1
endlocal
