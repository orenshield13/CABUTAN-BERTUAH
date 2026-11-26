@echo off
title Pelayan Mod VIP - Cabutan Bertuah Pro
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
    python server.py
    goto :end
)

if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" server.py
    goto :end
)

echo [RALAT] Python tidak ditemui pada komputer ini.
echo Sila gunakan fail "Buka_Lucky_Draw.bat" untuk mod biasa tanpa telefon VIP.
pause

:end
