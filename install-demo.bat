@echo off
setlocal
cd /d "%~dp0"

echo.
echo [1/2] Installing frontend dependencies...
call npm install
if errorlevel 1 goto :error

echo.
echo [2/2] Installing backend dependencies...
python -m pip install -e backend
if errorlevel 1 goto :error

echo.
echo Installation completed successfully.
echo You can now run start-demo.bat
pause
exit /b 0

:error
echo.
echo Installation failed. Please check whether Node.js and Python are installed.
pause
exit /b 1
