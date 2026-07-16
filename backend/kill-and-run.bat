@echo off
echo Killing all Python processes on port 8000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
    taskkill /F /PID %%a >nul 2>&1
)
echo Done. Now starting backend...
cd /d "%~dp0"
start cmd /k "python run.py"
