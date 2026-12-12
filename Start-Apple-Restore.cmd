@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -STA -File "%~dp0Start-Apple-Restore.ps1"
echo.
pause
