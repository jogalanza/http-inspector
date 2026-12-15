@echo off
rem Restart http inspector: stops a running instance (if any) and starts a fresh one.
rem Extra switches are passed through, e.g.  restart.bat -NoBrowser
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" -Restart %*
if errorlevel 1 pause
