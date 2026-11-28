@echo off
cd /d "%~dp0.."
python scripts\pc-cast.py %*
if errorlevel 1 pause
