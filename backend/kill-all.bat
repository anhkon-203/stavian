@echo off
echo ========================================
echo   KILL ALL PYTHON BACKEND PROCESSES
echo ========================================
echo.

echo Killing all Python processes on port 8000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
    taskkill /F /PID %%a 2>nul
)

echo.
echo Killing all python.exe processes...
taskkill /F /IM python.exe 2>nul

echo.
echo ========================================
echo   DONE! Press any key to exit...
echo ========================================
pause >nul
