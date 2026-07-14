@echo off
title Stavian Price Predictor Launcher

echo ==========================================================
echo Killing existing processes on port 8000 and 5173...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5173 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
echo Done. Waiting for ports to clear...
timeout /t 2 /nobreak >nul

echo ==========================================================
echo Starting Backend API Server (FastAPI on Port 8000)...
start "Stavian Backend (FastAPI)" cmd /k "cd /d "%~dp0backend" && .venv\Scripts\python.exe run.py"

echo Starting Frontend Dev Server (Vite on Port 5173)...
start "Stavian Frontend (Vite)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo ==========================================================
echo [SUCCESS] Both servers are launching!
echo - Backend API: http://localhost:8000
echo - Frontend UI: http://localhost:5173
echo ==========================================================
pause
