@echo off
setlocal
cd /d "%~dp0"

echo Starting Auto Sales Agent...

start "Auto Sales Agent Backend" cmd /k "cd /d ""%~dp0backend"" && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
start "Auto Sales Agent Frontend" cmd /k "cd /d ""%~dp0"" && npx next dev --hostname 127.0.0.1 --port 3000"

timeout /t 5 /nobreak >nul
start "" "http://127.0.0.1:3000"

echo.
echo The backend and frontend are starting in separate windows.
echo Your browser should open automatically in a few seconds.
echo If this is the first time on a new machine, run install-demo.bat first.
pause
