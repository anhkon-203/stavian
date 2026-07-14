@echo off
setlocal ENABLEDELAYEDEXPANSION

echo ========================================
echo   STAVIAN LAUNCHER
echo ========================================

:: ---------- kill stale processes ----------
echo [1/5] Cleaning up old services ...
call :kill_port 5173
call :kill_port 8000

:: ---------- start backend ----------
echo [2/5] Starting backend ...
start "Stavian Backend" cmd /k "cd /d "%~dp0backend" && .venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

:: ---------- start frontend ----------
echo [3/5] Starting frontend ...
start "Stavian Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

:: ---------- wait for frontend ----------
echo [4/5] Waiting for frontend port 5173 ...
:wait_frontend
timeout /t 2 >nul
netstat -ano | findstr :5173 >nul 2>&1
if errorlevel 1 goto wait_frontend

:: ---------- start cloudflare tunnel ----------
echo [5/5] Starting Cloudflare Tunnel ...
set CF_LOG=%TEMP%\cloudflared_stavian.log
start "Cloudflare Tunnel" cmd /c ""%~dp0backend\cloudflared.exe" tunnel --url http://localhost:5173 > "%CF_LOG%" 2>&1"

:: ---------- get tunnel URL ----------
echo.
echo Waiting for tunnel URL ...
set CF_URL=
set /a retry=0
:wait_tunnel
timeout /t 2 >nul
set /a retry+=1
if !retry! GTR 30 (
    echo.
    echo Tunnel did not report URL within 60 seconds.
    echo Check log: %CF_LOG%
    pause
    exit /b 1
)
if exist "%CF_LOG%" (
    for /f "delims=" %%i in ('findstr /i "trycloudflare.com" "%CF_LOG%" ^| findstr /i "https://"') do (
        set line=%%i
        set CF_URL=!line: =!
        set CF_URL=!CF_URL:|=!
        for /f "tokens=1 delims= " %%a in ("!CF_URL!") do set CF_URL=%%a
    )
)
if not defined CF_URL goto wait_tunnel

echo.
echo ========================================
echo   APP READY
echo ========================================
echo Local   : http://localhost:5173
echo Cloud   : !CF_URL!
echo ========================================
echo.
echo Press any key to stop all services ...
pause >nul

:: ---------- cleanup ----------
echo.
echo Stopping services ...
call :kill_port 5173
call :kill_port 8000
taskkill /FI "WINDOWTITLE eq Cloudflare Tunnel*" /F >nul 2>&1
echo Done.
pause
exit /b 0

:: ---------- helpers ----------
:kill_port
setlocal
set PORT=%~1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :%PORT% ^| findstr LISTENING') do (
    echo   Stopping PID %%a on port %PORT% ...
    taskkill /PID %%a /F >nul 2>&1
)
endlocal
exit /b 0
